import { useRef, useState } from 'react'
import { Upload, Database, Play, Eye } from 'lucide-react'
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
  Progress,
  SkeletonTable,
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from '@/components/ui'
import {
  useDatasets,
  useLoadDemo,
  useLoadCoherent,
  useUploadDatasets,
  useRunPipeline,
  useDatasetProfile,
  usePipelineRuns,
} from '@/hooks/useDatasets'
import { formatBytes, formatDate, formatNumber, getErrorMessage } from '@/lib/utils'

export function DatasetsPage() {
  const fileRef = useRef<HTMLInputElement>(null)
  const [previewId, setPreviewId] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  const { data: datasets, isLoading, isError, error, refetch } = useDatasets()
  const { data: runs } = usePipelineRuns()
  const upload = useUploadDatasets()
  const loadDemo = useLoadDemo()
  const loadCoherent = useLoadCoherent()
  const pipeline = useRunPipeline()
  const profile = useDatasetProfile(previewId)

  const hasDemo = datasets?.some((d) => d.is_demo_data)

  const handleUpload = async (files: FileList | null) => {
    if (!files?.length) return
    setActionError(null)
    try {
      await upload.mutateAsync(Array.from(files))
    } catch (e) {
      setActionError(getErrorMessage(e))
    }
  }

  const handleLoadDemo = async () => {
    setActionError(null)
    try {
      await loadDemo.mutateAsync()
    } catch (e) {
      setActionError(getErrorMessage(e))
    }
  }

  const handleLoadCoherent = async () => {
    setActionError(null)
    try {
      await loadCoherent.mutateAsync()
    } catch (e) {
      setActionError(getErrorMessage(e))
    }
  }

  const handleProcess = async () => {
    setActionError(null)
    try {
      await pipeline.mutateAsync(undefined)
    } catch (e) {
      setActionError(getErrorMessage(e))
    }
  }

  return (
    <div>
      <PageHeader
        title="Dataset Management"
        description="Upload clinical CSVs, load demo Synthea-like data, and run the processing pipeline"
        actions={
          <>
            <input
              ref={fileRef}
              type="file"
              accept=".csv"
              multiple
              className="hidden"
              onChange={(e) => void handleUpload(e.target.files)}
            />
            <Button
              variant="outline"
              onClick={() => fileRef.current?.click()}
              loading={upload.isPending}
            >
              <Upload className="h-4 w-4" />
              Upload CSV
            </Button>
            <Button variant="secondary" onClick={() => void handleLoadDemo()} loading={loadDemo.isPending}>
              <Database className="h-4 w-4" />
              Load Demo
            </Button>
            <Button
              variant="outline"
              onClick={() => void handleLoadCoherent()}
              loading={loadCoherent.isPending}
            >
              <Database className="h-4 w-4" />
              Load Official CSVs
            </Button>
            <Button
              onClick={() => void handleProcess()}
              loading={pipeline.isPending}
              disabled={!datasets?.length}
            >
              <Play className="h-4 w-4" />
              Process Pipeline
            </Button>
          </>
        }
      />

      {hasDemo && <DemoBanner />}

      {actionError && (
        <div className="mb-4 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {actionError}
        </div>
      )}

      {pipeline.data && (
        <Card className="mb-4">
          <CardContent className="flex flex-col gap-2 py-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="text-sm font-medium text-navy">
                Pipeline {pipeline.data.status}
                {pipeline.data.stage ? ` · ${pipeline.data.stage}` : ''}
              </p>
              {pipeline.data.message && (
                <p className="text-xs text-slate-500">{pipeline.data.message}</p>
              )}
            </div>
            <div className="w-full sm:w-48">
              <Progress value={pipeline.data.progress_pct ?? 0} />
              <p className="mt-1 text-right text-xs text-slate-400">
                {pipeline.data.progress_pct ?? 0}%
              </p>
            </div>
          </CardContent>
        </Card>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Datasets</CardTitle>
        </CardHeader>
        <CardContent className="p-0">
          {isLoading && <SkeletonTable rows={4} />}
          {isError && (
            <div className="p-4">
              <ErrorState error={error} onRetry={() => void refetch()} />
            </div>
          )}
          {!isLoading && !isError && (!datasets || datasets.length === 0) && (
            <div className="p-4">
              <EmptyState
                title="No datasets loaded"
                description="Upload CSV files (patients, conditions, medications, observations) or load demo data to begin."
                action={
                  <Button size="sm" onClick={() => void handleLoadDemo()} loading={loadDemo.isPending}>
                    Load Demo Data
                  </Button>
                }
              />
            </div>
          )}
          {datasets && datasets.length > 0 && (
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Filename</TableHead>
                  <TableHead>Type</TableHead>
                  <TableHead>Status</TableHead>
                  <TableHead>Records</TableHead>
                  <TableHead>Size</TableHead>
                  <TableHead>Created</TableHead>
                  <TableHead />
                </TableRow>
              </TableHeader>
              <TableBody>
                {datasets.map((ds) => (
                  <TableRow key={ds.id}>
                    <TableCell className="font-medium text-navy">
                      {ds.filename}
                      {ds.is_demo_data && (
                        <Badge variant="demo" className="ml-2">
                          Demo
                        </Badge>
                      )}
                    </TableCell>
                    <TableCell>{ds.dataset_type}</TableCell>
                    <TableCell>
                      <Badge variant={ds.status === 'processed' ? 'success' : 'default'}>
                        {ds.status}
                      </Badge>
                    </TableCell>
                    <TableCell>{formatNumber(ds.record_count)}</TableCell>
                    <TableCell>{formatBytes(ds.file_size_bytes)}</TableCell>
                    <TableCell>{formatDate(ds.created_at)}</TableCell>
                    <TableCell>
                      <Button
                        variant="ghost"
                        size="sm"
                        onClick={() => setPreviewId(previewId === ds.id ? null : ds.id)}
                      >
                        <Eye className="h-4 w-4" />
                        Preview
                      </Button>
                    </TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          )}
        </CardContent>
      </Card>

      {previewId && (
        <Card className="mt-4">
          <CardHeader>
            <CardTitle>Dataset preview · {previewId.slice(0, 8)}…</CardTitle>
          </CardHeader>
          <CardContent>
            {profile.isLoading && <SkeletonTable rows={3} />}
            {profile.isError && <ErrorState error={profile.error} />}
            {profile.data && (
              <pre className="max-h-80 overflow-auto rounded-md bg-slate-50 p-4 text-xs text-slate-700">
                {JSON.stringify(profile.data.profile, null, 2)}
              </pre>
            )}
          </CardContent>
        </Card>
      )}

      {runs && runs.length > 0 && (
        <Card className="mt-4">
          <CardHeader>
            <CardTitle>Recent pipeline runs</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Status</TableHead>
                  <TableHead>Stage</TableHead>
                  <TableHead>Progress</TableHead>
                  <TableHead>Duration</TableHead>
                  <TableHead>Created</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {runs.slice(0, 8).map((run) => (
                  <TableRow key={run.id}>
                    <TableCell>
                      <Badge
                        variant={
                          run.status === 'completed'
                            ? 'success'
                            : run.status === 'failed'
                              ? 'danger'
                              : 'info'
                        }
                      >
                        {run.status}
                      </Badge>
                      {run.is_demo_data && (
                        <Badge variant="demo" className="ml-2">
                          Demo
                        </Badge>
                      )}
                    </TableCell>
                    <TableCell>{run.stage ?? '—'}</TableCell>
                    <TableCell>{run.progress_pct ?? 0}%</TableCell>
                    <TableCell>{run.duration_ms != null ? `${run.duration_ms} ms` : '—'}</TableCell>
                    <TableCell>{formatDate(run.created_at)}</TableCell>
                  </TableRow>
                ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
