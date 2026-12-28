"""Consistent pseudonymization of patient identifiers.

IMPORTANT: Pseudonymization is NOT anonymization. Re-identification risk remains
if the secret key or linkage materials are compromised.
"""

from __future__ import annotations

import gc
import hashlib
import hmac
from pathlib import Path

import duckdb
import polars as pl

from app.config import get_settings


def pseudonymize_value(value: str, key: str | None = None) -> str:
    secret = (key or get_settings().pseudonymization_key).encode("utf-8")
    digest = hmac.new(secret, str(value).encode("utf-8"), hashlib.sha256).hexdigest()
    return f"PSEUDO_{digest[:16]}"


def pseudonymize_dataframe(
    df: pl.DataFrame,
    columns: list[str],
    key: str | None = None,
    cache: dict[str, str] | None = None,
) -> pl.DataFrame:
    """Pseudonymize ID columns via unique-value join (efficient on large tables)."""
    out = df
    for col in columns:
        if col not in out.columns:
            continue
        series = out.get_column(col).cast(pl.Utf8)
        uniques = [u for u in series.unique().to_list() if u is not None and str(u).strip() != ""]
        if not uniques:
            continue
        if cache is not None:
            for u in uniques:
                su = str(u)
                if su not in cache:
                    cache[su] = pseudonymize_value(su, key)
            pseudo_vals = [cache[str(u)] for u in uniques]
        else:
            pseudo_vals = [pseudonymize_value(str(u), key) for u in uniques]
        mapping = pl.DataFrame({"_orig": uniques, "_pseudo": pseudo_vals})
        out = (
            out.with_columns(pl.col(col).cast(pl.Utf8).alias("_orig"))
            .join(mapping, on="_orig", how="left")
            .with_columns(pl.col("_pseudo").alias(col))
            .drop(["_orig", "_pseudo"])
        )
    return out


def pseudonymize_file(
    source: Path,
    destination: Path,
    dataset_type: str,
    key: str | None = None,
) -> Path:
    """Stream-pseudonymize CSV directly to ZSTD Parquet via DuckDB (low RAM)."""
    id_cols = {
        "patients": ["Id"],
        "conditions": ["PATIENT"],
        "medications": ["PATIENT"],
        "observations": ["PATIENT"],
    }.get(dataset_type, [])
    pii_cols = {"SSN", "DRIVERS", "PASSPORT", "FIRST", "LAST", "MAIDEN", "ADDRESS"}

    destination.parent.mkdir(parents=True, exist_ok=True)

    if destination.suffix.lower() == ".parquet":
        escaped_src = str(source.resolve()).replace("\\", "/").replace("'", "''")
        escaped_dst = str(destination.resolve()).replace("\\", "/").replace("'", "''")

        con = duckdb.connect()
        try:
            con.execute("SET memory_limit='128MB'; SET threads=1; SET preserve_insertion_order=false;")
            con.execute(
                f"CREATE TEMP VIEW src AS SELECT * FROM read_csv_auto('{escaped_src}', "
                "all_varchar=true, ignore_errors=true, sample_size=2000);"
            )
            cols = [row[0] for row in con.execute("SELECT * FROM src LIMIT 0").description]
            if not cols:
                pl.DataFrame().write_parquet(destination)
                return destination

            keep_cols = [c for c in cols if c not in pii_cols]
            active_id_col = next((c for c in id_cols if c in keep_cols), None)

            if active_id_col:
                # Build compact unique-ID pseudonym map (only ~3.5k rows for Coherent)
                rows = con.execute(
                    f'SELECT DISTINCT "{active_id_col}" FROM src '
                    f'WHERE "{active_id_col}" IS NOT NULL AND trim("{active_id_col}") != \'\''
                ).fetchall()
                con.execute("CREATE TEMP TABLE id_map (orig VARCHAR, pseudo VARCHAR);")
                if rows:
                    pairs = [(r[0], pseudonymize_value(str(r[0]), key)) for r in rows]
                    con.executemany("INSERT INTO id_map VALUES (?, ?)", pairs)
                    del pairs
                del rows

                select_exprs = [
                    f'id_map.pseudo AS "{c}"' if c == active_id_col else f'src."{c}"'
                    for c in keep_cols
                ]
                con.execute(
                    f"""
                    COPY (
                        SELECT {', '.join(select_exprs)}
                        FROM src
                        LEFT JOIN id_map ON src."{active_id_col}" = id_map.orig
                    ) TO '{escaped_dst}' (FORMAT PARQUET, COMPRESSION ZSTD);
                    """
                )
            else:
                select_exprs = [f'src."{c}"' for c in keep_cols]
                con.execute(
                    f"""
                    COPY (
                        SELECT {', '.join(select_exprs)} FROM src
                    ) TO '{escaped_dst}' (FORMAT PARQUET, COMPRESSION ZSTD);
                    """
                )
        finally:
            con.close()
        gc.collect()
        return destination

    df = pl.read_csv(source, infer_schema_length=0, ignore_errors=True, low_memory=True)
    drop_cols = [c for c in df.columns if c in pii_cols]
    if drop_cols:
        df = df.drop(drop_cols)
    df = pseudonymize_dataframe(df, id_cols, key)
    df.write_csv(destination)
    return destination
