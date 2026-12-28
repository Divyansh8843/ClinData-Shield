import axios from 'axios'
import type {
  AIAskRequest,
  AIAskResponse,
  AuditEvent,
  ClinicalCriteria,
  ClinicalQueryResponse,
  ClinicalResult,
  DashboardSummary,
  Dataset,
  DatasetProfile,
  PipelineRun,
  PrivacyStatus,
  QualityReportDetail,
  QualityReportSummary,
  ReportCreateResponse,
  ReportItem,
  ResearchQuestion,
} from '@/types'

const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000'

export const apiClient = axios.create({
  baseURL: API_BASE,
  headers: { 'Content-Type': 'application/json' },
})

export const api = {
  // Dashboard
  getDashboardSummary: () =>
    apiClient.get<DashboardSummary>('/api/dashboard/summary').then((r) => r.data),

  // Datasets
  listDatasets: () => apiClient.get<Dataset[]>('/api/datasets').then((r) => r.data),

  getDataset: (id: string) =>
    apiClient.get<Dataset>(`/api/datasets/${id}`).then((r) => r.data),

  getDatasetProfile: (id: string) =>
    apiClient.get<DatasetProfile>(`/api/datasets/${id}/profile`).then((r) => r.data),

  uploadDatasets: (files: File[]) => {
    const form = new FormData()
    files.forEach((f) => form.append('files', f))
    return apiClient
      .post<Dataset[]>('/api/datasets/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      })
      .then((r) => r.data)
  },

  loadDemoDatasets: () =>
    apiClient.post<Dataset[]>('/api/datasets/load-demo').then((r) => r.data),

  loadCoherentDatasets: () =>
    apiClient.post<Dataset[]>('/api/datasets/load-coherent').then((r) => r.data),

  clearDatasets: (mode: 'all' | 'demo' | 'official' = 'all') =>
    apiClient
      .post<{ removed: number; mode: string }>(`/api/datasets/clear?mode=${mode}`)
      .then((r) => r.data),

  // Pipeline
  runPipeline: (datasetIds?: string[]) =>
    apiClient
      .post<PipelineRun>('/api/pipeline/run', datasetIds ? { dataset_ids: datasetIds } : {})
      .then((r) => r.data),

  getPipelineStatus: (runId: string) =>
    apiClient.get<PipelineRun>(`/api/pipeline/${runId}/status`).then((r) => r.data),

  listPipelineRuns: () =>
    apiClient.get<PipelineRun[]>('/api/pipeline').then((r) => r.data),

  // Quality
  listQuality: () =>
    apiClient.get<QualityReportSummary[]>('/api/quality').then((r) => r.data),

  getQuality: (id: string) =>
    apiClient.get<QualityReportDetail>(`/api/quality/${id}`).then((r) => r.data),

  // Clinical
  getResearchQuestion: () =>
    apiClient.get<ResearchQuestion>('/api/clinical/question').then((r) => r.data),

  runClinicalQuery: (criteria?: ClinicalCriteria, source = 'manual') =>
    apiClient
      .post<ClinicalQueryResponse>('/api/clinical/query', { criteria, source })
      .then((r) => r.data),

  listClinicalResults: () =>
    apiClient.get<ClinicalResult[]>('/api/clinical/results').then((r) => r.data),

  getClinicalResult: (id: string) =>
    apiClient.get<ClinicalResult>(`/api/clinical/results/${id}`).then((r) => r.data),

  // AI
  askAI: (body: AIAskRequest) =>
    apiClient.post<AIAskResponse>('/api/ai/ask', body).then((r) => r.data),

  explainAI: (body: Partial<AIAskRequest>) =>
    apiClient.post<AIAskResponse>('/api/ai/explain', body).then((r) => r.data),

  // Audit
  listAudit: (limit = 100) =>
    apiClient.get<AuditEvent[]>('/api/audit', { params: { limit } }).then((r) => r.data),

  getPrivacyStatus: () =>
    apiClient.get<PrivacyStatus>('/api/audit/privacy-status').then((r) => r.data),

  // Reports
  listReports: () => apiClient.get<ReportItem[]>('/api/reports').then((r) => r.data),

  createReport: (resultId?: string, reportType = 'clinical') =>
    apiClient
      .post<ReportCreateResponse>('/api/reports', {
        result_id: resultId ?? null,
        report_type: reportType,
      })
      .then((r) => r.data),

  getReport: (id: string) =>
    apiClient.get<ReportItem>(`/api/reports/${id}`).then((r) => r.data),

  downloadReportUrl: (id: string, format: 'pdf' | 'csv' = 'pdf') =>
    `${API_BASE}/api/reports/${id}/download?format=${format}`,
}

export { API_BASE }
