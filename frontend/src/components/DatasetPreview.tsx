import { useMemo, useState } from 'react'
import {
  AlertTriangle,
  Check,
  CheckCircle2,
  Code2,
  Columns3,
  Copy,
  Database,
  LayoutGrid,
  Table2,
  X,
  XCircle,
} from 'lucide-react'
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Progress,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui'
import { cn, formatNumber } from '@/lib/utils'

interface MissingValueInfo {
  null_count?: number
  empty_count?: number
  missing_pct?: number
  note?: string
  sample_rows?: number
}

interface ColumnProfileItem {
  name: string
  dtype: string
  null_count?: number
  approx_unique?: number
}

interface DatasetPreviewProps {
  datasetId: string
  filename?: string
  isDemoData?: boolean
  profile: Record<string, unknown>
  onClose?: () => void
}

type PreviewTab = 'overview' | 'columns' | 'sample' | 'json'

function asRecord(value: unknown): Record<string, unknown> {
  return value && typeof value === 'object' && !Array.isArray(value)
    ? (value as Record<string, unknown>)
    : {}
}

function asNumber(value: unknown, fallback = 0): number {
  return typeof value === 'number' && Number.isFinite(value) ? value : fallback
}

export function DatasetPreview({
  datasetId,
  filename,
  isDemoData,
  profile,
  onClose,
}: DatasetPreviewProps) {
  const [tab, setTab] = useState<PreviewTab>('overview')
  const [copied, setCopied] = useState(false)

  const datasetType = typeof profile.dataset_type === 'string' ? profile.dataset_type : 'dataset'
  const recordCount = asNumber(profile.record_count)
  const summary = asRecord(profile.summary)
  const status = typeof summary.status === 'string' ? summary.status : 'passed'
  const errorCount = asNumber(summary.error_count)
  const warningCount = asNumber(summary.warning_count)

  const missingValues = asRecord(profile.missing_values) as Record<string, MissingValueInfo>
  const duplicates = asRecord(profile.duplicates)
  const duplicateRows = asNumber(duplicates.exact_duplicate_rows)
  const duplicateScope = typeof duplicates.scope === 'string' ? duplicates.scope : 'full'

  const invalidDates = asRecord(profile.invalid_dates)
  const invalidDateEntries = Object.entries(invalidDates).map(([col, info]) => ({
    col,
    count: asNumber(asRecord(info).invalid_count),
  }))
  const totalInvalidDates = invalidDateEntries.reduce((acc, item) => acc + item.count, 0)

  const invalidRefs = asRecord(profile.invalid_references)
  const brokenRefs = asNumber(invalidRefs.broken_patient_refs)

  const unitIssues = asRecord(profile.unit_issues)
  const badUnits = asNumber(unitIssues.incompatible_hba1c_units)

  const columnProfile = useMemo<ColumnProfileItem[]>(() => {
    if (Array.isArray(profile.column_profile)) {
      return profile.column_profile.filter(
        (c): c is ColumnProfileItem => Boolean(c && typeof c === 'object' && 'name' in c),
      )
    }
    return Object.keys(missingValues).map((name) => ({
      name,
      dtype: 'unknown',
      null_count: missingValues[name]?.null_count ?? 0,
      approx_unique: 0,
    }))
  }, [profile.column_profile, missingValues])

  const columnCount = asNumber(profile.column_count, columnProfile.length)

  const previewRows = useMemo<Array<Record<string, unknown>>>(() => {
    if (!Array.isArray(profile.preview)) return []
    return profile.preview.filter(
      (r): r is Record<string, unknown> => Boolean(r && typeof r === 'object' && !Array.isArray(r)),
    )
  }, [profile.preview])

  const previewCols = useMemo(() => {
    if (previewRows.length === 0) return []
    return Object.keys(previewRows[0])
  }, [previewRows])

  const missingHighlights = useMemo(() => {
    return Object.entries(missingValues)
      .map(([col, info]) => ({
        col,
        pct: asNumber(info?.missing_pct),
        nullCount: asNumber(info?.null_count),
        emptyCount: asNumber(info?.empty_count),
        note: info?.note ?? 'exact',
      }))
      .sort((a, b) => b.pct - a.pct)
  }, [missingValues])

  const completeColsCount = missingHighlights.filter((m) => m.pct === 0).length
  const avgCompleteness = missingHighlights.length
    ? Math.max(
        0,
        Math.round(
          (missingHighlights.reduce((acc, m) => acc + (100 - m.pct), 0) /
            missingHighlights.length) *
            10,
        ) / 10,
      )
    : 100

  const handleCopyJson = async () => {
    try {
      await navigator.clipboard.writeText(JSON.stringify(profile, null, 2))
      setCopied(true)
      setTimeout(() => setCopied(false), 1800)
    } catch {
      // Clipboard unavailable
    }
  }

  const tabs: Array<{ id: PreviewTab; label: string; icon: typeof LayoutGrid; count?: number }> = [
    { id: 'overview', label: 'Overview', icon: LayoutGrid },
    { id: 'columns', label: 'Columns & Missingness', icon: Columns3, count: columnCount },
    { id: 'sample', label: 'Sample Rows', icon: Table2, count: previewRows.length },
    { id: 'json', label: 'Raw JSON', icon: Code2 },
  ]

  const statusBadgeVariant =
    status === 'passed' ? 'success' : status === 'warning' ? 'warning' : 'danger'

  return (
    <Card className="mt-4 overflow-hidden border-slate-200 shadow-sm">
      <CardHeader className="border-b border-slate-100 bg-slate-50/70 px-4 py-3 sm:px-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-teal-100 text-teal-700">
              <Database className="h-4 w-4" />
            </div>
            <div className="min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <CardTitle className="truncate text-base">
                  {filename ? filename : `Dataset preview · ${datasetId.slice(0, 8)}…`}
                </CardTitle>
                <Badge variant="info" className="capitalize">
                  {datasetType}
                </Badge>
                <Badge variant={statusBadgeVariant} className="capitalize">
                  {status === 'passed' && <CheckCircle2 className="mr-1 h-3 w-3" />}
                  {status === 'warning' && <AlertTriangle className="mr-1 h-3 w-3" />}
                  {status === 'failed' && <XCircle className="mr-1 h-3 w-3" />}
                  {status}
                </Badge>
                {isDemoData && <Badge variant="demo">Demo</Badge>}
              </div>
              <p className="mt-0.5 text-xs text-slate-500">
                ID: <span className="font-mono">{datasetId.slice(0, 8)}</span> ·{' '}
                {formatNumber(recordCount)} rows · {formatNumber(columnCount)} columns ·{' '}
                {avgCompleteness}% avg completeness
              </p>
            </div>
          </div>

          {onClose && (
            <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close preview">
              <X className="h-4 w-4" />
              Close
            </Button>
          )}
        </div>

        {/* Tab strip */}
        <div className="mt-3 flex gap-1.5 overflow-x-auto pb-0.5">
          {tabs.map((t) => {
            const Icon = t.icon
            const active = tab === t.id
            return (
              <button
                key={t.id}
                type="button"
                onClick={() => setTab(t.id)}
                className={cn(
                  'inline-flex shrink-0 items-center gap-1.5 rounded-md px-3 py-1.5 text-xs font-medium transition',
                  active
                    ? 'bg-navy text-white shadow-sm'
                    : 'bg-white text-slate-600 ring-1 ring-inset ring-slate-200 hover:bg-slate-50 hover:text-navy',
                )}
              >
                <Icon className="h-3.5 w-3.5" />
                {t.label}
                {typeof t.count === 'number' && (
                  <span
                    className={cn(
                      'rounded-full px-1.5 py-0.5 text-[10px] leading-none',
                      active ? 'bg-white/20 text-white' : 'bg-slate-100 text-slate-600',
                    )}
                  >
                    {t.count}
                  </span>
                )}
              </button>
            )
          })}
        </div>
      </CardHeader>

      <CardContent className="p-4 sm:p-5">
        {/* KPI summary strip */}
        <div className="mb-5 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          <div className="rounded-lg border border-slate-200 bg-white p-3">
            <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
              Records
            </p>
            <p className="mt-1 text-lg font-semibold text-navy">{formatNumber(recordCount)}</p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-white p-3">
            <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
              Columns
            </p>
            <p className="mt-1 text-lg font-semibold text-navy">{formatNumber(columnCount)}</p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-white p-3">
            <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
              Duplicates
            </p>
            <p
              className={cn(
                'mt-1 text-lg font-semibold',
                duplicateRows > 0 ? 'text-amber-600' : 'text-emerald-600',
              )}
            >
              {formatNumber(duplicateRows)}
            </p>
            <p className="text-[10px] text-slate-400">scope: {duplicateScope}</p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-white p-3">
            <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
              Invalid Dates
            </p>
            <p
              className={cn(
                'mt-1 text-lg font-semibold',
                totalInvalidDates > 0 ? 'text-red-600' : 'text-emerald-600',
              )}
            >
              {formatNumber(totalInvalidDates)}
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-white p-3">
            <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
              Broken Refs
            </p>
            <p
              className={cn(
                'mt-1 text-lg font-semibold',
                brokenRefs > 0 ? 'text-red-600' : 'text-emerald-600',
              )}
            >
              {formatNumber(brokenRefs)}
            </p>
          </div>
          <div className="rounded-lg border border-slate-200 bg-white p-3">
            <p className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
              {datasetType === 'observations' ? 'Unit Issues' : 'Completeness'}
            </p>
            {datasetType === 'observations' ? (
              <p
                className={cn(
                  'mt-1 text-lg font-semibold',
                  badUnits > 0 ? 'text-amber-600' : 'text-emerald-600',
                )}
              >
                {formatNumber(badUnits)}
              </p>
            ) : (
              <p className="mt-1 text-lg font-semibold text-teal-700">{avgCompleteness}%</p>
            )}
          </div>
        </div>

        {/* OVERVIEW TAB */}
        {tab === 'overview' && (
          <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
            <div className="rounded-lg border border-slate-200 bg-slate-50/50 p-4">
              <div className="mb-3 flex items-center justify-between">
                <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Validation Checks
                </h4>
                <span className="text-xs text-slate-500">
                  {errorCount} errors · {warningCount} warnings
                </span>
              </div>
              <div className="space-y-2.5">
                <div className="flex items-center justify-between rounded-md bg-white px-3 py-2 text-xs ring-1 ring-slate-200">
                  <span className="text-slate-700">Exact duplicate rows</span>
                  <Badge variant={duplicateRows > 0 ? 'warning' : 'success'}>
                    {formatNumber(duplicateRows)}
                  </Badge>
                </div>
                <div className="flex items-center justify-between rounded-md bg-white px-3 py-2 text-xs ring-1 ring-slate-200">
                  <span className="text-slate-700">Broken patient references</span>
                  <Badge variant={brokenRefs > 0 ? 'danger' : 'success'}>
                    {formatNumber(brokenRefs)}
                  </Badge>
                </div>
                {invalidDateEntries.map((item) => (
                  <div
                    key={item.col}
                    className="flex items-center justify-between rounded-md bg-white px-3 py-2 text-xs ring-1 ring-slate-200"
                  >
                    <span className="text-slate-700">
                      Invalid dates · <code className="font-mono text-navy">{item.col}</code>
                    </span>
                    <Badge variant={item.count > 0 ? 'danger' : 'success'}>
                      {formatNumber(item.count)}
                    </Badge>
                  </div>
                ))}
                {datasetType === 'observations' && (
                  <div className="flex items-center justify-between rounded-md bg-white px-3 py-2 text-xs ring-1 ring-slate-200">
                    <span className="text-slate-700">Incompatible HbA1c units</span>
                    <Badge variant={badUnits > 0 ? 'warning' : 'success'}>
                      {formatNumber(badUnits)}
                    </Badge>
                  </div>
                )}
              </div>
            </div>

            <div className="rounded-lg border border-slate-200 bg-slate-50/50 p-4">
              <div className="mb-3 flex items-center justify-between">
                <h4 className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Column Completeness Snapshot
                </h4>
                <span className="text-xs text-slate-500">
                  {completeColsCount}/{missingHighlights.length} fully populated
                </span>
              </div>
              <div className="space-y-2.5">
                {missingHighlights.slice(0, 6).map((m) => (
                  <div key={m.col} className="space-y-1">
                    <div className="flex items-center justify-between text-xs">
                      <span className="truncate font-mono font-medium text-navy">{m.col}</span>
                      <span
                        className={cn(
                          'shrink-0 font-medium',
                          m.pct === 0
                            ? 'text-emerald-600'
                            : m.pct < 20
                              ? 'text-amber-600'
                              : 'text-red-600',
                        )}
                      >
                        {m.pct}% missing
                      </span>
                    </div>
                    <Progress value={Math.max(0, 100 - m.pct)} />
                  </div>
                ))}
                {missingHighlights.length > 6 && (
                  <button
                    type="button"
                    onClick={() => setTab('columns')}
                    className="pt-1 text-xs font-medium text-teal-700 hover:text-teal-800 hover:underline"
                  >
                    View all {missingHighlights.length} columns →
                  </button>
                )}
              </div>
            </div>
          </div>
        )}

        {/* COLUMNS & MISSINGNESS TAB */}
        {tab === 'columns' && (
          <div className="overflow-x-auto rounded-lg border border-slate-200">
            <Table>
              <TableHeader>
                <TableRow className="bg-slate-50">
                  <TableHead>Column</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead className="text-right">Nulls</TableHead>
                  <TableHead className="text-right">Empty</TableHead>
                  <TableHead className="min-w-[160px]">Missingness</TableHead>
                  <TableHead className="text-right">Unique</TableHead>
                  <TableHead>Scope</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {columnProfile.map((col) => {
                  const mv = missingValues[col.name] ?? {}
                  const pct = asNumber(mv.missing_pct)
                  const nulls = asNumber(mv.null_count, col.null_count ?? 0)
                  const empties = asNumber(mv.empty_count)
                  const note = mv.note ?? 'exact'
                  return (
                    <TableRow key={col.name}>
                      <TableCell className="font-mono text-xs font-semibold text-navy">
                        {col.name}
                      </TableCell>
                      <TableCell>
                        <Badge variant="default" className="font-mono text-[10px]">
                          {col.dtype}
                        </Badge>
                      </TableCell>
                      <TableCell className="text-right text-xs">{formatNumber(nulls)}</TableCell>
                      <TableCell className="text-right text-xs">{formatNumber(empties)}</TableCell>
                      <TableCell>
                        <div className="flex items-center gap-2">
                          <div className="w-24">
                            <Progress value={Math.max(0, 100 - pct)} />
                          </div>
                          <span
                            className={cn(
                              'w-12 text-right text-xs font-medium',
                              pct === 0
                                ? 'text-emerald-600'
                                : pct < 20
                                  ? 'text-amber-600'
                                  : 'text-red-600',
                            )}
                          >
                            {pct}%
                          </span>
                        </div>
                      </TableCell>
                      <TableCell className="text-right text-xs">
                        {formatNumber(col.approx_unique ?? 0)}
                      </TableCell>
                      <TableCell className="text-[11px] text-slate-500">
                        {note === 'exact' ? 'Exact' : 'Sample'}
                      </TableCell>
                    </TableRow>
                  )
                })}
              </TableBody>
            </Table>
          </div>
        )}

        {/* SAMPLE ROWS TAB */}
        {tab === 'sample' && (
          <div>
            {previewRows.length === 0 ? (
              <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50 px-4 py-8 text-center text-sm text-slate-500">
                Sample row preview is not available for this dataset profile yet. Re-upload or
                re-run the pipeline to populate sample rows.
              </div>
            ) : (
              <div className="max-h-96 overflow-auto rounded-lg border border-slate-200">
                <Table>
                  <TableHeader className="sticky top-0 z-10 bg-slate-50">
                    <TableRow>
                      <TableHead className="w-10 text-center text-[11px]">#</TableHead>
                      {previewCols.map((col) => (
                        <TableHead
                          key={col}
                          className="whitespace-nowrap font-mono text-[11px] font-semibold text-navy"
                        >
                          {col}
                        </TableHead>
                      ))}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {previewRows.map((row, idx) => (
                      <TableRow key={idx}>
                        <TableCell className="text-center text-[11px] text-slate-400">
                          {idx + 1}
                        </TableCell>
                        {previewCols.map((col) => {
                          const val = row[col]
                          const isEmpty = val === null || val === undefined || val === ''
                          return (
                            <TableCell
                              key={col}
                              className="max-w-[220px] truncate whitespace-nowrap text-xs text-slate-700"
                              title={isEmpty ? '' : String(val)}
                            >
                              {isEmpty ? (
                                <span className="italic text-slate-300">—</span>
                              ) : (
                                String(val)
                              )}
                            </TableCell>
                          )
                        })}
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            )}
          </div>
        )}

        {/* RAW JSON TAB */}
        {tab === 'json' && (
          <div className="relative">
            <Button
              size="sm"
              variant="outline"
              className="absolute right-3 top-3 z-10 bg-white"
              onClick={() => void handleCopyJson()}
            >
              {copied ? <Check className="h-3.5 w-3.5 text-emerald-600" /> : <Copy className="h-3.5 w-3.5" />}
              {copied ? 'Copied' : 'Copy'}
            </Button>
            <pre className="max-h-96 overflow-auto rounded-lg border border-slate-200 bg-slate-950 p-4 font-mono text-xs leading-relaxed text-slate-100">
              {JSON.stringify(profile, null, 2)}
            </pre>
          </div>
        )}
      </CardContent>
    </Card>
  )
}
