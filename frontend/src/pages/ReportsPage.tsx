import { useState } from 'react'
import { Download, FilePlus2 } from 'lucide-react'
import { PageHeader } from '@/components/PageHeader'
import { DemoBanner } from '@/components/DemoBanner'
import { ErrorState } from '@/components/ErrorState'
import { EmptyState } from '@/components/EmptyState'
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  SkeletonTable,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui'
import { useCreateReport, useReports } from '@/hooks/useReports'
import { api } from '@/services/api'
import { formatDate, getErrorMessage } from '@/lib/utils'

export function ReportsPage() {
  const { data, isLoading, isError, error, refetch } = useReports()
  const createReport = useCreateReport()
  const [actionError, setActionError] = useState<string | null>(null)

  const hasDemo = data?.some((r) => r.is_demo_data)

  const handleCreate = async () => {
    setActionError(null)
    try {
      await createReport.mutateAsync(undefined)
    } catch (e) {
      setActionError(getErrorMessage(e))
    }
  }

  return (
    <div>
      <PageHeader
        title="Reports"
        description="Generate branded PDF and structured CSV from verified Clinical Engine results — aggregates only, never patient-level data"
        actions={
          <Button onClick={() => void handleCreate()} loading={createReport.isPending}>
            <FilePlus2 className="h-4 w-4" />
            Generate Report
          </Button>
        }
      />

      {hasDemo && <DemoBanner />}

      {actionError && (
        <div className="mb-4 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {actionError}
        </div>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Generated reports</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {isLoading && <SkeletonTable rows={4} />}
          {isError && (
            <div className="p-4">
              <ErrorState error={error} onRetry={() => void refetch()} />
            </div>
          )}
          {!isLoading && !isError && (!data || data.length === 0) && (
            <div className="p-4">
              <EmptyState
                title="No reports yet"
                description="Run a clinical query first, then generate a report from the latest verified result."
                action={
                  <Button size="sm" onClick={() => void handleCreate()} loading={createReport.isPending}>
                    Generate Report
                  </Button>
                }
              />
            </div>
          )}
          {data && data.length > 0 && (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Title</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Created</TableHead>
                  <TableHead>Flags</TableHead>
                  <TableHead>Download</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {data.map((report) => (
                  <TableRow key={report.id}>
                    <TableCell className="font-medium text-navy">{report.title}</TableCell>
                    <TableCell>{report.report_type}</TableCell>
                    <TableCell>
                      <Badge variant={report.status === 'ready' ? 'success' : 'default'}>
                        {report.status}
                      </Badge>
                    </TableCell>
                    <TableCell>{formatDate(report.created_at)}</TableCell>
                    <TableCell>
                      {report.is_demo_data && <Badge variant="demo">Demo</Badge>}
                    </TableCell>
                    <TableCell>
                      <div className="flex gap-2">
                        {report.has_pdf && (
                          <a
                            href={api.downloadReportUrl(report.id, 'pdf')}
                            target="_blank"
                            rel="noreferrer"
                          >
                            <Button variant="outline" size="sm">
                              <Download className="h-3.5 w-3.5" />
                              PDF
                            </Button>
                          </a>
                        )}
                        {report.has_csv && (
                          <a
                            href={api.downloadReportUrl(report.id, 'csv')}
                            target="_blank"
                            rel="noreferrer"
                          >
                            <Button variant="outline" size="sm">
                              <Download className="h-3.5 w-3.5" />
                              CSV
                            </Button>
                          </a>
                        )}
                        {!report.has_pdf && !report.has_csv && (
                          <span className="text-xs text-slate-400">Unavailable</span>
                        )}
                      </div>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
