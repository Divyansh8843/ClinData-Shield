"""Clinical constants for the approved metformin / HbA1c research query."""

QUERY_VERSION = "metformin_hba1c_v1"
QUERY_NAME = "Adult T2D metformin starters with elevated HbA1c"
QUERY_DESCRIPTION = (
    "How many patients aged 18 or over when they started metformin, with type 2 diabetes, "
    "had at least one HbA1c above 5.7% after their first metformin date?"
)

T2D_SNOMED = "44054006"
HBA1C_LOINC = "4548-4"
MINIMUM_AGE = 18
HBA1C_THRESHOLD_PERCENT = 5.7
COMPARISON_OPERATOR = ">"
DATE_RULE = "strictly_later_calendar_date"
COUNTING_METHOD = "distinct_patient"

# Primary metformin detection is description match; codes are secondary signals.
METFORMIN_RXNORM_CODES = {
    "860975",
    "860990",
    "861004",
    "861007",
    "861010",
    "860999",
    "316255",
}

SUPPORTED_HBA1C_UNITS = {
    "%",
    "percent",
    "pct",
    "mmol/mol",
    "mmol/mol hb",
}

# IFCC mmol/mol -> NGSP %
# NGSP% = (0.09148 * IFCC) + 2.152
IFCC_TO_NGSP_SLOPE = 0.09148
IFCC_TO_NGSP_INTERCEPT = 2.152
