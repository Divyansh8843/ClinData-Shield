import { Shield, EyeOff, Database, Activity } from 'lucide-react'
import { PageHeader } from '@/components/PageHeader'
import { ErrorState } from '@/components/ErrorState'
import { EmptyState } from '@/components/EmptyState'
import { MetricCard } from '@/components/MetricCard'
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
import { useAuditEvents, usePrivacyStatus } from '@/hooks/useAudit'
import { formatDate } from '@/lib/utils'

export function PrivacyPage() {
  const privacy = usePrivacyStatus()
  const audit = useAuditEvents()

  return (
    <div>
      <PageHeader
        title="Privacy and Audit"
        description="Pseudonymization status and immutable processing audit trail"
      />

      {privacy.isLoading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {Array.from({ length: 4 }).map((_, i) => (
            <SkeletonCard key={i} />
          ))}
        </div>
      ) : privacy.isError ? (
        <ErrorState error={privacy.error} onRetry={() => void privacy.refetch()} />
      ) : privacy.data ? (
        <>
          <div className="mb-4 rounded-md border border-cyan-200 bg-cyan-50 px-4 py-3 text-sm text-cyan-900">
            <p className="font-semibold">Privacy posture</p>
            <p className="mt-1">{privacy.data.pseudonymization}</p>
            <p className="mt-1 text-cyan-800/80">{privacy.data.note}</p>
          </div>

          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            <MetricCard
              label="Datasets"
              value={`${privacy.data.datasets_processed}/${privacy.data.datasets_total}`}
              icon={Database}
              hint="Processed / total"
              accent="teal"
            />
            <MetricCard
              label="Processing runs"
              value={privacy.data.processing_runs}
              icon={Activity}
              accent="cyan"
            />
            <MetricCard
              label="Clinical results"
              value={privacy.data.clinical_query_results}
              icon={Shield}
              accent="navy"
            />
            <MetricCard
              label="Raw IDs logged"
              value={privacy.data.raw_identifiers_logged ? 'Yes' : 'No'}
              icon={EyeOff}
              hint={
                privacy.data.patient_level_reports
                  ? 'Patient-level reports enabled'
                  : 'No patient-level reports'
              }
              accent="teal"
            />
          </div>
        </>
      ) : null}

      <Card className="mt-6">
        <CardHeader>
          <CardTitle>Audit log</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {audit.isLoading && <SkeletonTable rows={6} />}
          {audit.isError && (
            <div className="p-4">
              <ErrorState error={audit.error} onRetry={() => void audit.refetch()} />
            </div>
          )}
          {!audit.isLoading && !audit.isError && (!audit.data || audit.data.length === 0) && (
            <div className="p-4">
              <EmptyState
                title="No audit events"
                description="Upload, process, query, and report actions will appear here."
              />
            </div>
          )}
          {audit.data && audit.data.length > 0 && (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Event</TableHead>
                  <TableHead>Actor</TableHead>
                  <TableHead>Resource</TableHead>
                  <TableHead>Details</TableHead>
                  <TableHead>Time</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {audit.data.map((ev) => (
                  <TableRow key={ev.id}>
                    <TableCell>
                      <Badge variant="info">{ev.event_type}</Badge>
                    </TableCell>
                    <TableCell>{ev.actor ?? 'system'}</TableCell>
                    <TableCell className="text-xs">
                      {ev.resource_type ?? '—'}
                      {ev.resource_id ? ` · ${ev.resource_id.slice(0, 8)}` : ''}
                    </TableCell>
                    <TableCell className="max-w-xs truncate text-xs text-slate-500">
                      {ev.details ? JSON.stringify(ev.details) : '—'}
                    </TableCell>
                    <TableCell className="whitespace-nowrap text-xs">
                      {formatDate(ev.created_at)}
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
