import { useState } from 'react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
} from 'recharts'
import { PageHeader } from '@/components/PageHeader'
import { DemoBanner } from '@/components/DemoBanner'
import { ErrorState } from '@/components/ErrorState'
import { EmptyState } from '@/components/EmptyState'
import {
  Badge,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  SkeletonCard,
  SkeletonTable,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui'
import { useQualityReport, useQualityReports } from '@/hooks/useQuality'
import { formatDate, formatNumber } from '@/lib/utils'

function summaryNumber(summary: Record<string, unknown> | null | undefined, key: string): number {
  if (!summary) return 0
  const v = summary[key]
  return typeof v === 'number' ? v : 0
}

export function QualityPage() {
  const { data, isLoading, isError, error, refetch } = useQualityReports()
  const [selectedId, setSelectedId] = useState<string | null>(null)
  const detail = useQualityReport(selectedId)

  const hasDemo = data?.some((r) => r.is_demo_data)

  if (isLoading) {
    return (
      <div>
        <PageHeader title="Data Quality Center" description="Validation findings across loaded datasets" />
        <div className="grid gap-4 lg:grid-cols-3">
          {Array.from({ length: 3 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
        <Card className="mt-6">
          <SkeletonTable />
        </Card>
      </div>
    )
  }

  if (isError) {
    return (
      <div>
        <PageHeader title="Data Quality Center" />
        <ErrorState error={error} onRetry={() => void refetch()} />
      </div>
    )
  }

  const totals = (data ?? []).reduce(
    (acc, r) => {
      acc.warnings += summaryNumber(r.summary, 'warning_count')
      acc.errors += summaryNumber(r.summary, 'error_count')
      acc.rows += summaryNumber(r.summary, 'row_count')
      return acc
    },
    { warnings: 0, errors: 0, rows: 0 },
  )

  const chartData = (data ?? []).map((r) => ({
    name: r.dataset_type || r.filename || r.id.slice(0, 6),
    warnings: summaryNumber(r.summary, 'warning_count'),
    errors: summaryNumber(r.summary, 'error_count'),
  }))

  return (
    <div>
      <PageHeader
        title="Data Quality Center"
        description="Missing values, duplicates, invalid dates, references, and unit issues"
      />

      {hasDemo && <DemoBanner />}

      {!data?.length ? (
        <EmptyState
          title="No quality reports"
          description="Run the processing pipeline on uploaded or demo datasets to generate quality reports."
        />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Card>
              <CardContent className="py-5">
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Reports</p>
                <p className="mt-1 text-2xl font-semibold text-navy">{formatNumber(data.length)}</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="py-5">
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Warnings</p>
                <p className="mt-1 text-2xl font-semibold text-amber-600">{formatNumber(totals.warnings)}</p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="py-5">
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">Errors</p>
                <p className="mt-1 text-2xl font-semibold text-red-600">{formatNumber(totals.errors)}</p>
              </CardContent>
            </Card>
          </div>

          <Card className="mt-6">
            <CardHeader>
              <CardTitle>Issues by dataset</CardTitle>
            </CardHeader>
            <CardContent>
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={chartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                    <YAxis tick={{ fontSize: 12 }} />
                    <Tooltip
                      contentStyle={{
                        borderRadius: 8,
                        border: '1px solid #e2e8f0',
                        fontSize: 12,
                      }}
                    />
                    <Bar dataKey="warnings" fill="#D97706" radius={[4, 4, 0, 0]} />
                    <Bar dataKey="errors" fill="#DC2626" radius={[4, 4, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </CardContent>
          </Card>

          <Card className="mt-6">
            <CardHeader>
              <CardTitle>Quality reports</CardTitle>
            </CardHeader>
            <CardContent className="p-0">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Dataset</TableHead>
                    <TableHead>Type</TableHead>
                    <TableHead>Warnings</TableHead>
                    <TableHead>Errors</TableHead>
                    <TableHead>Created</TableHead>
                    <TableHead>Flags</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.map((r) => (
                    <TableRow
                      key={r.id}
                      className="cursor-pointer"
                      onClick={() => setSelectedId(selectedId === r.id ? null : r.id)}
                    >
                      <TableCell className="font-medium text-navy">
                        {r.filename ?? r.dataset_id.slice(0, 8)}
                      </TableCell>
                      <TableCell>{r.dataset_type ?? '—'}</TableCell>
                      <TableCell>{summaryNumber(r.summary, 'warning_count')}</TableCell>
                      <TableCell>{summaryNumber(r.summary, 'error_count')}</TableCell>
                      <TableCell>{formatDate(r.created_at)}</TableCell>
                      <TableCell>
                        <div className="flex flex-wrap items-center gap-1.5">
                          <Badge variant={r.is_demo_data ? 'demo' : 'info'}>
                            {r.is_demo_data ? 'Demo' : 'Official'}
                          </Badge>
                          {summaryNumber(r.summary, 'error_count') > 0 ? (
                            <Badge variant="danger">Errors</Badge>
                          ) : summaryNumber(r.summary, 'warning_count') > 0 ? (
                            <Badge variant="warning">Warning</Badge>
                          ) : (
                            <Badge variant="success">Passed</Badge>
                          )}
                        </div>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </CardContent>
          </Card>

          {selectedId && (
            <Card className="mt-4">
              <CardHeader>
                <CardTitle>Report detail</CardTitle>
              </CardHeader>
              <CardContent>
                {detail.isLoading && <SkeletonTable rows={3} />}
                {detail.isError && <ErrorState error={detail.error} />}
                {detail.data && (
                  <div className="grid gap-4 md:grid-cols-2">
                    {(
                      [
                        ['Summary', detail.data.summary],
                        ['Missing values', detail.data.missing_values],
                        ['Duplicates', detail.data.duplicates],
                        ['Invalid dates', detail.data.invalid_dates],
                        ['Invalid references', detail.data.invalid_references],
                        ['Unit issues', detail.data.unit_issues],
                      ] as const
                    ).map(([label, payload]) => (
                      <div key={label}>
                        <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          {label}
                        </p>
                        <pre className="max-h-48 overflow-auto rounded-md bg-slate-50 p-3 text-xs text-slate-700">
                          {JSON.stringify(payload ?? {}, null, 2)}
                        </pre>
                      </div>
                    ))}
                  </div>
                )}
              </CardContent>
            </Card>
          )}
        </>
      )}
    </div>
  )
}
