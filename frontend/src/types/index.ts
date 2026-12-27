export interface Dataset {
  id: string
  filename: string
  dataset_type: string
  status: string
  record_count: number
  file_size_bytes: number
  fingerprint?: string | null
  schema_info?: Record<string, unknown> | null
  schema_json?: Record<string, unknown> | null
  is_demo_data: boolean
  created_at: string
  updated_at: string
}

export interface DatasetProfile {
  dataset_id: string
  profile: Record<string, unknown>
  is_demo_data: boolean
}

export interface DatasetDistribution {
  dataset_type: string
  record_count: number
}

export interface RecentResearchRun {
  id: string
  cohort_count: number
  is_demo_data: boolean
  created_at: string
  duration_ms?: number | null
}

export interface DashboardSummary {
  total_datasets: number
  total_records_processed: number
  validation_status: string
  quality_report_count: number
  quality_issue_count: number
  latest_cohort_count: number | null
  latest_result_is_demo: boolean | null
  latest_processing_status: string | null
  reports_count: number
  audit_events: number
  dataset_distribution: DatasetDistribution[]
  recent_research_runs: RecentResearchRun[]
  datasets: Array<{
    id: string
    filename: string
    dataset_type: string
    status: string
    record_count: number
    is_demo_data: boolean
  }>
}

export interface QualityReportSummary {
  id: string
  dataset_id: string
  dataset_type?: string | null
  filename?: string | null
  summary?: Record<string, unknown> | null
  duplicates?: Record<string, unknown> | null
  invalid_dates?: Record<string, unknown> | null
  invalid_references?: Record<string, unknown> | null
  unit_issues?: Record<string, unknown> | null
  is_demo_data: boolean
  created_at: string
}

export interface QualityReportDetail extends QualityReportSummary {
  missing_values?: Record<string, unknown> | null
  column_profile?: Record<string, unknown> | null
}

export interface FunnelStep {
  step?: string
  stage?: string
  label?: string
  count: number
  [key: string]: unknown
}

export interface ExclusionItem {
  reason: string
  label?: string
  count: number
  [key: string]: unknown
}

export interface ClinicalCriteria {
  diagnosis_code?: string
  medication?: string
  minimum_age?: number
  observation_code?: string
  threshold?: number
  comparison_operator?: '>'
  date_rule?: 'strictly_later_calendar_date'
  counting_method?: 'distinct_patient'
}

export interface ClinicalResult {
  id: string
  run_id: string
  cohort_count: number
  total_patients_evaluated: number
  funnel?: FunnelStep[] | null
  exclusions?: ExclusionItem[] | null
  warnings?: Array<Record<string, unknown>> | null
  dataset_fingerprints?: Record<string, unknown> | null
  execution_duration_ms?: number | null
  is_demo_data: boolean
  result_payload?: Record<string, unknown> | null
  created_at: string
}

export interface ClinicalQueryResponse {
  query_id: string
  result: ClinicalResult
  query_version: string
  approved: boolean
  message?: string | null
}

export interface ResearchQuestion {
  query_version: string
  question: string
  rules: string[]
}

export interface ExtractedCriteria {
  diagnosis_code: string
  medication: string
  minimum_age: number
  observation_code: string
  threshold: number
  comparison_operator: '>'
  date_rule: 'strictly_later_calendar_date'
  counting_method: 'distinct_patient'
  supported: boolean
  unsupported_reason?: string | null
}

export interface AIAskRequest {
  question: string
  mode?: 'research' | 'quality' | 'dictionary' | 'explain'
  quality_report_id?: string | null
  result_id?: string | null
}

export interface AIAskResponse {
  answer: string
  criteria?: ExtractedCriteria | null
  approved: boolean
  executed: boolean
  result?: Record<string, unknown> | null
  llm_available: boolean
  used_fallback: boolean
  is_demo_data: boolean
}

export interface AuditEvent {
  id: string
  event_type: string
  actor?: string | null
  resource_type?: string | null
  resource_id?: string | null
  details?: Record<string, unknown> | null
  created_at: string
}

export interface PrivacyStatus {
  pseudonymization: string
  note: string
  datasets_total: number
  datasets_processed: number
  processing_runs: number
  clinical_query_results: number
  raw_identifiers_logged: boolean
  patient_level_reports: boolean
}

export interface ReportItem {
  id: string
  report_type: string
  title: string
  status: string
  is_demo_data: boolean
  created_at: string
  has_pdf: boolean
  has_csv: boolean
}

export interface ReportCreateResponse {
  id: string
  status: string
  is_demo_data: boolean
  csv_path?: string | null
  pdf_path?: string | null
}

export interface PipelineRun {
  id: string
  status: string
  stage?: string | null
  progress_pct?: number | null
  message?: string | null
  error?: string | null
  is_demo_data: boolean
  duration_ms?: number | null
  started_at?: string | null
  completed_at?: string | null
  created_at?: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  response?: AIAskResponse
  timestamp: Date
}
