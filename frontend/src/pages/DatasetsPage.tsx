import { useCallback, useRef, useState } from 'react'
import { Upload, Database, Play, Eye, CloudUpload, Trash2 } from 'lucide-react'
import { PageHeader } from '@/components/PageHeader'
import { DemoBanner } from '@/components/DemoBanner'
import { DatasetPreview } from '@/components/DatasetPreview'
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
  useClearDatasets,
} from '@/hooks/useDatasets'
import { cn, formatBytes, formatDate, formatNumber, getErrorMessage } from '@/lib/utils'

export function DatasetsPage() {
  const fileRef = useRef<HTMLInputElement>(null)
  const [previewId, setPreviewId] = useState<string | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)
  const [actionInfo, setActionInfo] = useState<string | null>(null)
  const [dragOver, setDragOver] = useState(false)

  const { data: datasets, isLoading, isError, error, refetch } = useDatasets()
  const { data: runs } = usePipelineRuns()
  const upload = useUploadDatasets()
  const loadDemo = useLoadDemo()
  const loadCoherent = useLoadCoherent()
  const clearAll = useClearDatasets()
  const pipeline = useRunPipeline()
  const profile = useDatasetProfile(previewId)

  const hasDemo = datasets?.some((d) => d.is_demo_data)
  const hasOfficial = datasets?.some((d) => !d.is_demo_data)
  const mixed = Boolean(hasDemo && hasOfficial)

  const handleUpload = useCallback(
    async (files: FileList | File[] | null) => {
      if (!files?.length) return
      setActionError(null)
      setActionInfo(null)
      const list = Array.from(files)
      const csvOnly = list.filter((f) => f.name.toLowerCase().endsWith('.csv'))
      if (!csvOnly.length) {
        setActionError('Only .csv files are supported.')
        return
      }
      try {
        const created = await upload.mutateAsync(csvOnly)
        setActionInfo(
          `Clean slate + uploaded ${created.length} official file(s): ${created.map((d) => d.dataset_type).join(', ')}. Next: Process Pipeline, then Research.`,
        )
      } catch (e) {
        setActionError(getErrorMessage(e))
      }
    },
    [upload],
  )

  const handleLoadDemo = async () => {
    setActionError(null)
    setActionInfo(null)
    try {
      const created = await loadDemo.mutateAsync()
      setActionInfo(
        `Clean slate + loaded ${created.length} synthetic demo datasets (expected cohort = 3). Process Pipeline, then Research.`,
      )
    } catch (e) {
      setActionError(getErrorMessage(e))
    }
  }

  const handleLoadOfficial = async () => {
    setActionError(null)
    setActionInfo(null)

    const officialTypes = new Set(
      (datasets ?? []).filter((d) => !d.is_demo_data).map((d) => d.dataset_type),
    )
    const required = ['patients', 'conditions', 'medications', 'observations']
    const alreadyReady = required.every((t) => officialTypes.has(t))

    if (alreadyReady) {
      setActionInfo(
        'Official CSVs are already loaded. Click Process Pipeline, then run Research (expected cohort ≈ 66).',
      )
      return
    }

    // Try server folder (local/dev). On Render this 404s without wiping uploads.
    try {
      const created = await loadCoherent.mutateAsync()
      setActionInfo(
        `Loaded ${created.length} official datasets. Click Process Pipeline, then Research.`,
      )
      return
    } catch {
      // Production path: guide user to upload (same as Load Demo simplicity)
      setActionInfo(
        'Official files are not on the server yet. Select patients.csv, conditions.csv, medications.csv, and observations.csv to upload — then Process Pipeline.',
      )
      fileRef.current?.click()
    }
  }

  const handleClear = async () => {
    setActionError(null)
    setActionInfo(null)
    try {
      const result = await clearAll.mutateAsync('all')
      setPreviewId(null)
      setActionInfo(`Cleared ${result.removed} dataset(s). Load Demo OR upload official CSVs — not both.`)
    } catch (e) {
      setActionError(getErrorMessage(e))
    }
  }

  const handleProcess = async () => {
    setActionError(null)
    setActionInfo(null)
    try {
      const run = await pipeline.mutateAsync(undefined)
      setActionInfo(`Pipeline ${run.status}${run.message ? ` — ${run.message}` : ''}`)
    } catch (e) {
      setActionError(getErrorMessage(e))
    }
  }

  return (
    <div className="w-full min-w-0">
      <PageHeader
        title="Dataset Management"
        description="Use Demo OR Official — never both. Load/upload always starts from a clean slate."
        actions={
          <>
            <input
              ref={fileRef}
              type="file"
              accept=".csv,text/csv"
              multiple
              className="hidden"
              onChange={(e) => {
                void handleUpload(e.target.files)
                e.target.value = ''
              }}
            />
            <Button
              variant="outline"
              onClick={() => fileRef.current?.click()}
              loading={upload.isPending}
            >
              <Upload className="h-4 w-4" />
              Upload Official
            </Button>
            <Button variant="secondary" onClick={() => void handleLoadDemo()} loading={loadDemo.isPending}>
              <Database className="h-4 w-4" />
              Load Demo
            </Button>
            <Button
              variant="outline"
              onClick={() => void handleLoadOfficial()}
              loading={loadCoherent.isPending || upload.isPending}
            >
              <Database className="h-4 w-4" />
              Load Official
            </Button>
            <Button
              variant="outline"
              onClick={() => void handleClear()}
              loading={clearAll.isPending}
              disabled={!datasets?.length}
            >
              <Trash2 className="h-4 w-4" />
              Clear All
            </Button>
            <Button
              onClick={() => void handleProcess()}
              loading={pipeline.isPending}
              disabled={!datasets?.length || mixed}
            >
              <Play className="h-4 w-4" />
              Process Pipeline
            </Button>
          </>
        }
      />

      {hasDemo && <DemoBanner />}

      {mixed && (
        <div className="mb-4 rounded-md border border-amber-300 bg-amber-50 px-4 py-3 text-sm text-amber-900">
          Demo and Official datasets are both loaded. Click <strong>Clear All</strong>, then use only one
          source before processing.
        </div>
      )}

      <Card
        className={cn(
          'mb-4 border-dashed transition-colors',
          dragOver ? 'border-teal-400 bg-teal-50/60' : 'border-slate-300 bg-slate-50/40',
        )}
        onDragEnter={(e) => {
          e.preventDefault()
          setDragOver(true)
        }}
        onDragOver={(e) => {
          e.preventDefault()
          setDragOver(true)
        }}
        onDragLeave={(e) => {
          e.preventDefault()
          setDragOver(false)
        }}
        onDrop={(e) => {
          e.preventDefault()
          setDragOver(false)
          void handleUpload(e.dataTransfer.files)
        }}
      >
        <CardContent className="flex flex-col items-center justify-center gap-3 px-4 py-10 text-center sm:py-12">
          <div className="flex h-12 w-12 items-center justify-center rounded-full bg-teal-100 text-teal-700">
            <CloudUpload className="h-6 w-6" />
          </div>
          <div>
            <p className="text-sm font-semibold text-navy">Drag & drop official CSVs here</p>
            <p className="mt-1 max-w-xl text-xs text-slate-500">
              Upload <code>patients.csv</code>, <code>conditions.csv</code>,{' '}
              <code>medications.csv</code>, and <code>observations.csv</code>. This replaces any
              existing data (clean slate) — do not mix with Load Demo.
            </p>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => fileRef.current?.click()}
            loading={upload.isPending}
          >
            Browse files
          </Button>
        </CardContent>
      </Card>

      {actionError && (
        <div className="mb-4 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {actionError}
        </div>
      )}
      {actionInfo && (
        <div className="mb-4 rounded-md border border-teal-200 bg-teal-50 px-4 py-3 text-sm text-teal-900">
          {actionInfo}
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
                description="Load Demo for a quick walkthrough (cohort = 3), or upload the four official CSVs. Never mix both sources."
                action={
                  <div className="flex flex-wrap gap-2">
                    <Button size="sm" onClick={() => void handleLoadDemo()} loading={loadDemo.isPending}>
                      Load Demo Data
                    </Button>
                    <Button size="sm" variant="outline" onClick={() => fileRef.current?.click()}>
                      Upload CSV
                    </Button>
                  </div>
                }
              />
            </div>
          )}
          {datasets && datasets.length > 0 && (
            <div className="overflow-x-auto">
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
            </div>
          )}
        </CardContent>
      </Card>

      {previewId && (
        <>
          {profile.isLoading && (
            <Card className="mt-4">
              <CardHeader>
                <CardTitle>Loading dataset preview…</CardTitle>
              </CardHeader>
              <CardContent>
                <SkeletonTable rows={4} />
              </CardContent>
            </Card>
          )}
          {profile.isError && (
            <Card className="mt-4">
              <CardHeader>
                <CardTitle>Dataset preview · {previewId.slice(0, 8)}…</CardTitle>
              </CardHeader>
              <CardContent>
                <ErrorState error={profile.error} />
              </CardContent>
            </Card>
          )}
          {profile.data && (
            <DatasetPreview
              datasetId={previewId}
              filename={datasets?.find((d) => d.id === previewId)?.filename}
              isDemoData={profile.data.is_demo_data}
              profile={profile.data.profile}
              onClose={() => setPreviewId(null)}
            />
          )}
        </>
      )}

      {runs && runs.length > 0 && (
        <Card className="mt-4">
          <CardHeader>
            <CardTitle>Recent pipeline runs</CardTitle>
          </CardHeader>
          <CardContent className="p-0">
            <div className="overflow-x-auto">
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Status</TableHead>
                    <TableHead>Stage</TableHead>
                    <TableHead>Progress</TableHead>
                    <TableHead>Details</TableHead>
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
                      <TableCell className="max-w-xs truncate text-xs text-slate-600" title={run.error || run.message || ''}>
                        {run.error || run.message || '—'}
                      </TableCell>
                      <TableCell>
                        {run.duration_ms != null ? `${run.duration_ms} ms` : '—'}
                      </TableCell>
                      <TableCell>{formatDate(run.created_at)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
