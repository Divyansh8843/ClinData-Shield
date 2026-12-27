import {
  Database,
  FileCheck,
  FlaskConical,
  FileText,
  ScrollText,
  Activity,
} from 'lucide-react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts'
import { PageHeader } from '@/components/PageHeader'
import { MetricCard } from '@/components/MetricCard'
import { DemoBanner } from '@/components/DemoBanner'
import { ErrorState } from '@/components/ErrorState'
import { EmptyState } from '@/components/EmptyState'
import { Badge, Card, CardContent, CardHeader, CardTitle, SkeletonCard } from '@/components/ui'
import { useDashboardSummary } from '@/hooks/useDashboard'
import { formatDate, formatNumber } from '@/lib/utils'

const CHART_COLORS = ['#0D9488', '#06B6D4', '#0B1F3A', '#2DD4BF', '#0891B2']

export function OverviewPage() {
  const { data, isLoading, isError, error, refetch } = useDashboardSummary()

  const showDemo =
    data?.latest_result_is_demo === true ||
    data?.datasets?.some((d) => d.is_demo_data) === true ||
    data?.recent_research_runs?.some((r) => r.is_demo_data) === true

  if (isLoading) {
    return (
      <div>
        <PageHeader title="Overview" description="Platform health and research activity" />
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {Array.from({ length: 6 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      </div>
    )
  }

  if (isError) {
    return (
      <div>
        <PageHeader title="Overview" />
        <ErrorState error={error} onRetry={() => void refetch()} />
      </div>
    )
  }

  if (!data) {
    return (
      <div>
        <PageHeader title="Overview" />
        <EmptyState title="No dashboard data" description="Load datasets to populate the overview." />
      </div>
    )
  }

  return (
    <div>
      <PageHeader
        title="Overview"
        description="Secure clinical data processing and verified research analytics"
      />

      {showDemo && <DemoBanner />}

      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        <MetricCard
          label="Datasets"
          value={data.total_datasets}
          icon={Database}
          hint={`${formatNumber(data.total_records_processed)} total records`}
          accent="teal"
        />
        <MetricCard
          label="Quality Reports"
          value={data.quality_report_count}
          icon={FileCheck}
          hint={`${formatNumber(data.quality_issue_count)} issues flagged`}
          accent="cyan"
        />
        <MetricCard
          label="Latest Cohort"
          value={data.latest_cohort_count}
          icon={FlaskConical}
          hint={data.latest_processing_status ? `Pipeline: ${data.latest_processing_status}` : undefined}
          accent="navy"
        />
        <MetricCard label="Reports" value={data.reports_count} icon={FileText} accent="teal" />
        <MetricCard label="Audit Events" value={data.audit_events} icon={ScrollText} accent="cyan" />
        <MetricCard
          label="Validation"
          value={data.validation_status}
          icon={Activity}
          accent="navy"
        />
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Dataset distribution</CardTitle>
          </CardHeader>
          <CardContent>
            {data.dataset_distribution.length === 0 ? (
              <EmptyState
                title="No datasets yet"
                description="Upload CSV files or load demo data to see distribution."
                className="border-0 bg-transparent py-8"
              />
            ) : (
              <div className="h-64">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data.dataset_distribution}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="dataset_type" tick={{ fontSize: 12 }} />
                    <YAxis tick={{ fontSize: 12 }} />
                    <Tooltip
                      contentStyle={{
                        borderRadius: 8,
                        border: '1px solid #e2e8f0',
                        fontSize: 12,
                      }}
                    />
                    <Bar dataKey="record_count" radius={[4, 4, 0, 0]}>
                      {data.dataset_distribution.map((_, i) => (
                        <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent research runs</CardTitle>
          </CardHeader>
          <CardContent>
            {data.recent_research_runs.length === 0 ? (
              <EmptyState
                title="No research runs"
                description="Execute the approved clinical query to see results here."
                className="border-0 bg-transparent py-8"
              />
            ) : (
              <ul className="divide-y divide-slate-100">
                {data.recent_research_runs.map((run) => (
                  <li key={run.id} className="flex items-center justify-between py-3">
                    <div>
                      <p className="text-sm font-medium text-navy">
                        Cohort: {formatNumber(run.cohort_count)}
                      </p>
                      <p className="text-xs text-slate-500">{formatDate(run.created_at)}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      {run.duration_ms != null && (
                        <span className="text-xs text-slate-400">{run.duration_ms} ms</span>
                      )}
                      {run.is_demo_data && <Badge variant="demo">Demo</Badge>}
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </CardContent>
        </Card>
      </div>

      {data.datasets.length > 0 && (
        <Card className="mt-6">
          <CardHeader>
            <CardTitle>Loaded datasets</CardTitle>
          </CardHeader>
          <CardContent className="overflow-x-auto">
            <table className="w-full text-sm">
              <thead>
                <tr className="border-b border-slate-100 text-left text-xs uppercase tracking-wide text-slate-500">
                  <th className="pb-2 pr-4 font-semibold">File</th>
                  <th className="pb-2 pr-4 font-semibold">Type</th>
                  <th className="pb-2 pr-4 font-semibold">Status</th>
                  <th className="pb-2 pr-4 font-semibold">Records</th>
                  <th className="pb-2 font-semibold">Flags</th>
                </tr>
              </thead>
              <tbody>
                {data.datasets.map((ds) => (
                  <tr key={ds.id} className="border-b border-slate-50">
                    <td className="py-2.5 pr-4 text-navy">{ds.filename}</td>
                    <td className="py-2.5 pr-4">{ds.dataset_type}</td>
                    <td className="py-2.5 pr-4">
                      <Badge variant={ds.status === 'processed' ? 'success' : 'default'}>
                        {ds.status}
                      </Badge>
                    </td>
                    <td className="py-2.5 pr-4">{formatNumber(ds.record_count)}</td>
                    <td className="py-2.5">
                      {ds.is_demo_data && <Badge variant="demo">Demo</Badge>}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
