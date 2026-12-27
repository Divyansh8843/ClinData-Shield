import { useState } from 'react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  FunnelChart,
  Funnel,
  LabelList,
  Cell,
} from 'recharts'
import { Play } from 'lucide-react'
import { PageHeader } from '@/components/PageHeader'
import { DemoBanner } from '@/components/DemoBanner'
import { ErrorState } from '@/components/ErrorState'
import { EmptyState } from '@/components/EmptyState'
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
  SkeletonCard,
} from '@/components/ui'
import { useClinicalResults, useResearchQuestion, useRunClinicalQuery } from '@/hooks/useClinical'
import { formatDate, formatNumber, getErrorMessage } from '@/lib/utils'
import type { ClinicalQueryResponse } from '@/types'

const FUNNEL_COLORS = ['#0B1F3A', '#0D9488', '#06B6D4', '#2DD4BF', '#5EEAD4']

export function ResearchPage() {
  const question = useResearchQuestion()
  const results = useClinicalResults()
  const runQuery = useRunClinicalQuery()
  const [latest, setLatest] = useState<ClinicalQueryResponse | null>(null)
  const [actionError, setActionError] = useState<string | null>(null)

  const activeResult = latest?.result ?? results.data?.[0] ?? null
  const showDemo = activeResult?.is_demo_data || latest?.result?.is_demo_data

  const funnelData =
    activeResult?.funnel?.map((step) => ({
      name: String(step.label ?? step.stage ?? step.step ?? step.name ?? 'Stage'),
      value: Number(step.count ?? step.value ?? 0),
    })) ?? []

  const exclusions =
    activeResult?.exclusions?.map((ex) => ({
      reason: String(ex.label ?? ex.reason ?? 'Excluded'),
      count: Number(ex.count ?? 0),
    })) ?? []

  const handleRun = async () => {
    setActionError(null)
    try {
      const res = await runQuery.mutateAsync(undefined)
      setLatest(res)
    } catch (e) {
      setActionError(getErrorMessage(e))
    }
  }

  return (
    <div>
      <PageHeader
        title="Clinical Research Workspace"
        description="Approved deterministic query for metformin and elevated HbA1c cohort analysis"
        actions={
          <Button onClick={() => void handleRun()} loading={runQuery.isPending}>
            <Play className="h-4 w-4" />
            Run Approved Query
          </Button>
        }
      />

      {showDemo && <DemoBanner />}

      {actionError && (
        <div className="mb-4 rounded-md border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {actionError}
        </div>
      )}

      {question.isLoading ? (
        <SkeletonCard />
      ) : question.isError ? (
        <ErrorState error={question.error} onRetry={() => void question.refetch()} />
      ) : question.data ? (
        <Card className="mb-6">
          <CardHeader>
            <CardTitle>Research question</CardTitle>
            <CardDescription>Version {question.data.query_version}</CardDescription>
          </CardHeader>
          <CardContent>
            <p className="text-sm leading-relaxed text-slate-700">{question.data.question}</p>
            <ul className="mt-4 grid gap-2 sm:grid-cols-2">
              {question.data.rules.map((rule) => (
                <li
                  key={rule}
                  className="rounded-md border border-slate-100 bg-slate-50 px-3 py-2 text-xs text-slate-600"
                >
                  {rule}
                </li>
              ))}
            </ul>
          </CardContent>
        </Card>
      ) : null}

      {latest?.message && (
        <div className="mb-4 rounded-md border border-teal-200 bg-teal-50 px-4 py-3 text-sm text-teal-900">
          {latest.message}
        </div>
      )}

      {!activeResult && !runQuery.isPending && !results.isLoading ? (
        <EmptyState
          title="No clinical results yet"
          description="Process datasets, then run the approved research query to compute the verified cohort."
          action={
            <Button size="sm" onClick={() => void handleRun()} loading={runQuery.isPending}>
              Run Query
            </Button>
          }
        />
      ) : (
        <>
          <div className="grid gap-4 sm:grid-cols-3">
            <Card>
              <CardContent className="py-5">
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  Cohort count
                </p>
                <p className="mt-1 text-3xl font-semibold text-navy">
                  {formatNumber(activeResult?.cohort_count)}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="py-5">
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  Patients evaluated
                </p>
                <p className="mt-1 text-3xl font-semibold text-navy">
                  {formatNumber(activeResult?.total_patients_evaluated)}
                </p>
              </CardContent>
            </Card>
            <Card>
              <CardContent className="py-5">
                <p className="text-xs font-medium uppercase tracking-wide text-slate-500">
                  Execution
                </p>
                <p className="mt-1 text-3xl font-semibold text-navy">
                  {activeResult?.execution_duration_ms != null
                    ? `${activeResult.execution_duration_ms} ms`
                    : '—'}
                </p>
                {activeResult?.is_demo_data && (
                  <Badge variant="demo" className="mt-2">
                    Demo
                  </Badge>
                )}
              </CardContent>
            </Card>
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Cohort funnel</CardTitle>
              </CardHeader>
              <CardContent>
                {funnelData.length === 0 ? (
                  <EmptyState
                    title="No funnel data"
                    className="border-0 bg-transparent py-8"
                  />
                ) : (
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <FunnelChart>
                        <Tooltip
                          contentStyle={{
                            borderRadius: 8,
                            border: '1px solid #e2e8f0',
                            fontSize: 12,
                          }}
                        />
                        <Funnel dataKey="value" data={funnelData} isAnimationActive>
                          <LabelList position="right" fill="#0B1F3A" stroke="none" dataKey="name" />
                          {funnelData.map((_, i) => (
                            <Cell key={i} fill={FUNNEL_COLORS[i % FUNNEL_COLORS.length]} />
                          ))}
                        </Funnel>
                      </FunnelChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Exclusions</CardTitle>
              </CardHeader>
              <CardContent>
                {exclusions.length === 0 ? (
                  <EmptyState
                    title="No exclusions recorded"
                    className="border-0 bg-transparent py-8"
                  />
                ) : (
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={exclusions} layout="vertical" margin={{ left: 20 }}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                        <XAxis type="number" tick={{ fontSize: 12 }} />
                        <YAxis
                          type="category"
                          dataKey="reason"
                          width={120}
                          tick={{ fontSize: 11 }}
                        />
                        <Tooltip
                          contentStyle={{
                            borderRadius: 8,
                            border: '1px solid #e2e8f0',
                            fontSize: 12,
                          }}
                        />
                        <Bar dataKey="count" fill="#0D9488" radius={[0, 4, 4, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </CardContent>
            </Card>
          </div>

          {results.data && results.data.length > 1 && (
            <Card className="mt-6">
              <CardHeader>
                <CardTitle>Previous results</CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="divide-y divide-slate-100">
                  {results.data.slice(0, 10).map((r) => (
                    <li key={r.id} className="flex items-center justify-between py-2.5 text-sm">
                      <span className="text-navy">
                        Cohort {formatNumber(r.cohort_count)} · {formatDate(r.created_at)}
                      </span>
                      {r.is_demo_data && <Badge variant="demo">Demo</Badge>}
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          )}
        </>
      )}
    </div>
  )
}
