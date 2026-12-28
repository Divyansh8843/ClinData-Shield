import { useEffect, useRef, useState } from 'react'
import { Bot, Send, AlertTriangle, CheckCircle2, Code2, Eye, Sparkles } from 'lucide-react'
import { PageHeader } from '@/components/PageHeader'
import { DemoBanner } from '@/components/DemoBanner'
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Progress,
  Textarea,
} from '@/components/ui'
import { useAskAI } from '@/hooks/useAI'
import { cn, formatNumber, getErrorMessage } from '@/lib/utils'
import type { ChatMessage, ExtractedCriteria } from '@/types'

const SUGGESTIONS: Array<{ text: string; mode: (typeof MODES)[number]['id'] }> = [
  {
    text: 'How many T2D patients started metformin and later had HbA1c > 5.7%?',
    mode: 'research',
  },
  {
    text: 'Explain the approved research criteria',
    mode: 'research',
  },
  {
    text: 'What columns are in the observations dataset?',
    mode: 'dictionary',
  },
]

const MODES = [
  { id: 'research', label: 'Research' },
  { id: 'dictionary', label: 'Dictionary' },
  { id: 'quality', label: 'Quality' },
  { id: 'explain', label: 'Explain' },
] as const

const CRITERIA_LABELS: Record<string, string> = {
  diagnosis_code: 'Diagnosis Code (SNOMED)',
  medication: 'Medication',
  minimum_age: 'Minimum Age',
  observation_code: 'Observation (LOINC)',
  threshold: 'HbA1c Threshold',
  comparison_operator: 'Operator',
  date_rule: 'Date Rule',
  counting_method: 'Counting Method',
  supported: 'Template Match',
  unsupported_reason: 'Note',
}

function formatCriteriaValue(key: string, value: unknown): string {
  if (key === 'threshold' && typeof value === 'number') return `${value}%`
  if (key === 'minimum_age' && typeof value === 'number') return `≥ ${value} years`
  if (key === 'date_rule' && value === 'strictly_later_calendar_date') {
    return 'Strictly later date'
  }
  if (key === 'counting_method' && value === 'distinct_patient') {
    return 'Distinct patients'
  }
  if (typeof value === 'boolean') return value ? 'Supported' : 'Unsupported'
  if (value === null || value === undefined || value === '') return '—'
  return String(value)
}

function CriteriaCard({ criteria, compact = false }: { criteria: ExtractedCriteria; compact?: boolean }) {
  const entries = Object.entries(criteria).filter(
    ([k, v]) => !(k === 'unsupported_reason' && (v === null || v === undefined || v === '')),
  )

  return (
    <dl
      className={cn(
        'grid gap-2 text-xs',
        compact ? 'grid-cols-1 sm:grid-cols-2' : 'grid-cols-1',
      )}
    >
      {entries.map(([key, value]) => {
        const label = CRITERIA_LABELS[key] ?? key.replace(/_/g, ' ')
        const formatted = formatCriteriaValue(key, value)
        const isCode = key === 'diagnosis_code' || key === 'observation_code'
        const isSupported = key === 'supported'

        return (
          <div
            key={key}
            className="flex items-start justify-between gap-2 rounded-md border border-slate-100 bg-slate-50/70 px-2.5 py-2"
          >
            <dt className="text-[11px] font-medium text-slate-500">{label}</dt>
            <dd className="text-right font-semibold text-navy">
              {isSupported ? (
                <Badge variant={value ? 'success' : 'danger'}>{formatted}</Badge>
              ) : isCode ? (
                <code className="rounded bg-white px-1.5 py-0.5 font-mono text-[11px] text-teal-700 ring-1 ring-slate-200">
                  {formatted}
                </code>
              ) : (
                <span className="capitalize">{formatted}</span>
              )}
            </dd>
          </div>
        )
      })}
    </dl>
  )
}

function FormattedAnswer({ content }: { content: string }) {
  const blocks = content.split(/\n{2,}/).filter((b) => b.trim().length > 0)

  return (
    <div className="space-y-2.5 text-sm leading-relaxed text-slate-800">
      {blocks.map((block, bIdx) => {
        const lines = block.split('\n').filter((l) => l.trim().length > 0)

        // Bullet list block (optional heading on first line)
        const hasBullets = lines.some((l) => l.trim().startsWith('- '))
        if (hasBullets) {
          const firstLine = lines[0].trim()
          const heading = !firstLine.startsWith('- ') ? firstLine : null
          const bullets = (heading ? lines.slice(1) : lines).map((l) =>
            l.trim().replace(/^-\s+/, ''),
          )
          return (
            <div key={bIdx} className="space-y-1.5">
              {heading && (
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  {heading.replace(/:$/, '')}
                </p>
              )}
              <ul className="space-y-1 rounded-md border border-slate-200/80 bg-white px-3 py-2">
                {bullets.map((item, i) => {
                  const sep = item.indexOf(':')
                  if (sep > 0 && sep < 40) {
                    const k = item.slice(0, sep).trim()
                    const v = item.slice(sep + 1).trim()
                    return (
                      <li key={i} className="flex items-start justify-between gap-3 text-xs">
                        <span className="inline-flex items-start gap-2 text-slate-600">
                          <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-teal-500" />
                          <span>{k}</span>
                        </span>
                        <span className="shrink-0 text-right font-semibold text-navy">{v}</span>
                      </li>
                    )
                  }
                  return (
                    <li key={i} className="flex items-start gap-2 text-xs text-slate-700">
                      <span className="mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full bg-teal-500" />
                      <span>{item}</span>
                    </li>
                  )
                })}
              </ul>
            </div>
          )
        }

        // Demo notice block
        if (block.toUpperCase().includes('SYNTHETIC DEMO DATA')) {
          return (
            <div
              key={bIdx}
              className="rounded-md border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900"
            >
              {block}
            </div>
          )
        }

        // Key-value metadata block (multiple "Key: Value" lines)
        const kvLines = lines.map((l) => {
          const idx = l.indexOf(':')
          return idx > 0 && idx < 38 ? { k: l.slice(0, idx).trim(), v: l.slice(idx + 1).trim() } : null
        })
        if (kvLines.length >= 2 && kvLines.every(Boolean)) {
          return (
            <dl
              key={bIdx}
              className="grid grid-cols-1 gap-1.5 rounded-md border border-slate-200/80 bg-white p-2.5 text-xs sm:grid-cols-2"
            >
              {kvLines.map((kv, i) => (
                <div key={i} className="min-w-0 rounded bg-slate-50 px-2.5 py-1.5">
                  <dt className="text-[10px] font-medium uppercase tracking-wide text-slate-400">
                    {kv!.k}
                  </dt>
                  <dd className="break-words font-semibold text-navy">{kv!.v}</dd>
                </div>
              ))}
            </dl>
          )
        }

        // Regular paragraph
        return (
          <p key={bIdx} className="whitespace-pre-wrap break-words text-sm text-slate-700">
            {block}
          </p>
        )
      })}
    </div>
  )
}

interface FunnelItem {
  label?: string
  count?: number
}

function VerifiedResultCard({
  result,
  approved,
  usedFallback,
}: {
  result: Record<string, unknown>
  approved: boolean
  usedFallback: boolean
}) {
  const cohortCount = typeof result.cohort_count === 'number' ? result.cohort_count : null
  const totalPatients =
    typeof result.total_patients_evaluated === 'number' ? result.total_patients_evaluated : null
  const durationMs =
    typeof result.execution_duration_ms === 'number' ? result.execution_duration_ms : null
  const funnel = Array.isArray(result.funnel) ? (result.funnel as FunnelItem[]) : []
  const maxCount = Math.max(
    1,
    ...funnel.map((f) => (typeof f.count === 'number' ? f.count : 0)),
  )

  return (
    <div className="mt-3 overflow-hidden rounded-lg border border-teal-200 bg-gradient-to-br from-teal-50 via-white to-slate-50 p-3 text-slate-800 shadow-sm">
      <div className="mb-2.5 flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-semibold text-teal-800">
          <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
          Verified clinical result
        </span>
        <div className="flex flex-wrap gap-1.5">
          {approved && <Badge variant="success">Approved</Badge>}
          {usedFallback && <Badge variant="warning">Deterministic</Badge>}
        </div>
      </div>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
        <div className="rounded-md bg-white p-2.5 ring-1 ring-teal-200/80">
          <p className="text-[10px] font-medium uppercase tracking-wide text-teal-700">Cohort</p>
          <p className="mt-0.5 text-xl font-bold text-navy">{formatNumber(cohortCount)}</p>
        </div>
        <div className="rounded-md bg-white p-2.5 ring-1 ring-slate-200">
          <p className="text-[10px] font-medium uppercase tracking-wide text-slate-400">
            Evaluated
          </p>
          <p className="mt-0.5 text-xl font-semibold text-navy">{formatNumber(totalPatients)}</p>
        </div>
        {durationMs !== null && (
          <div className="col-span-2 rounded-md bg-white p-2.5 ring-1 ring-slate-200 sm:col-span-1">
            <p className="text-[10px] font-medium uppercase tracking-wide text-slate-400">
              Duration
            </p>
            <p className="mt-0.5 text-xl font-semibold text-navy">{durationMs} ms</p>
          </div>
        )}
      </div>

      {funnel.length > 0 && (
        <div className="mt-3 space-y-1.5 border-t border-teal-100 pt-2.5">
          <p className="text-[10px] font-semibold uppercase tracking-wide text-slate-500">
            Inclusion Funnel
          </p>
          {funnel.map((step, i) => {
            const count = typeof step.count === 'number' ? step.count : 0
            const pct = Math.round((count / maxCount) * 100)
            return (
              <div key={i} className="space-y-0.5">
                <div className="flex items-center justify-between text-[11px]">
                  <span className="truncate text-slate-600">{step.label ?? `Step ${i + 1}`}</span>
                  <span className="shrink-0 font-semibold text-navy">{formatNumber(count)}</span>
                </div>
                <Progress value={pct} />
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

export function AssistantPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [mode, setMode] = useState<(typeof MODES)[number]['id']>('research')
  const [showRawCriteria, setShowRawCriteria] = useState(false)
  const bottomRef = useRef<HTMLDivElement>(null)
  const ask = useAskAI()

  const lastResponse = [...messages].reverse().find((m) => m.role === 'assistant')?.response
  const llmUnavailable = lastResponse?.llm_available === false
  const showDemo = lastResponse?.is_demo_data === true

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, ask.isPending])

  const send = async (question: string, overrideMode?: (typeof MODES)[number]['id']) => {
    const trimmed = question.trim()
    if (!trimmed || ask.isPending) return
    const activeMode = overrideMode ?? mode
    if (overrideMode && overrideMode !== mode) {
      setMode(overrideMode)
    }

    const userMsg: ChatMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      content: trimmed,
      timestamp: new Date(),
    }
    setMessages((prev) => [...prev, userMsg])
    setInput('')

    try {
      const response = await ask.mutateAsync({ question: trimmed, mode: activeMode })
      setMessages((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: 'assistant',
          content: response.answer,
          response,
          timestamp: new Date(),
        },
      ])
    } catch (e) {
      setMessages((prev) => [
        ...prev,
        {
          id: crypto.randomUUID(),
          role: 'assistant',
          content: `Error: ${getErrorMessage(e)}`,
          timestamp: new Date(),
        },
      ])
    }
  }

  return (
    <div className="flex w-full min-w-0 flex-col gap-4">
      <PageHeader
        title="AI Research Assistant"
        description="Natural-language research support with verified clinical engine fallback"
      />

      {llmUnavailable && (
        <div className="flex w-full min-w-0 items-start gap-3 rounded-md border border-amber-200 bg-amber-50 px-3 py-3 text-sm text-amber-900 sm:px-4">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <div className="min-w-0 flex-1">
            <p className="font-semibold">AI unavailable</p>
            <p className="mt-0.5 break-words text-amber-800/90">
              LLM provider is offline or unreachable. The deterministic clinical engine may still
              answer approved research questions via fallback.
            </p>
          </div>
        </div>
      )}

      {showDemo && <DemoBanner />}

      <div className="flex w-full min-w-0 gap-2 overflow-x-auto pb-1 [-ms-overflow-style:none] [scrollbar-width:none] [&::-webkit-scrollbar]:hidden">
        {MODES.map((m) => (
          <Button
            key={m.id}
            size="sm"
            variant={mode === m.id ? 'primary' : 'outline'}
            className="shrink-0 capitalize"
            onClick={() => setMode(m.id)}
          >
            {m.label}
          </Button>
        ))}
      </div>

      <div className="grid w-full min-w-0 grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(280px,350px)]">
        {/* Chat panel */}
        <Card className="flex min-h-[28rem] w-full min-w-0 flex-col overflow-hidden sm:min-h-[32rem] lg:h-[min(68vh,42rem)]">
          <CardContent className="flex min-h-0 flex-1 flex-col gap-0 p-0">
            <div className="min-h-0 flex-1 space-y-4 overflow-y-auto overflow-x-hidden px-3 py-4 sm:px-5">
              {messages.length === 0 && (
                <div className="flex min-h-[16rem] flex-col items-center justify-center px-2 text-center sm:min-h-[20rem]">
                  <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-teal-50 text-teal-600">
                    <Bot className="h-6 w-6" />
                  </div>
                  <p className="text-sm font-medium text-navy">Ask a research question</p>
                  <p className="mt-1 max-w-md text-sm text-slate-500">
                    Criteria extraction and execution are constrained to the approved clinical query.
                  </p>
                  <div className="mt-6 flex w-full max-w-lg flex-col gap-2">
                    {SUGGESTIONS.map((s) => (
                      <button
                        key={s.text}
                        type="button"
                        className="flex items-center justify-between gap-2 rounded-md border border-slate-200 bg-white px-3 py-2.5 text-left text-xs leading-relaxed text-slate-600 transition hover:border-teal-300 hover:bg-teal-50/50 hover:text-navy"
                        onClick={() => void send(s.text, s.mode)}
                      >
                        <span>
                          <Sparkles className="mr-1.5 inline h-3.5 w-3.5 text-teal-600" />
                          {s.text}
                        </span>
                        <Badge variant="default" className="shrink-0 text-[10px] capitalize">
                          {s.mode}
                        </Badge>
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {messages.map((msg) => (
                <div
                  key={msg.id}
                  className={cn('flex w-full', msg.role === 'user' ? 'justify-end' : 'justify-start')}
                >
                  <div
                    className={cn(
                      'w-full max-w-[min(100%,44rem)] rounded-lg px-3.5 py-3 text-sm sm:px-4',
                      msg.role === 'user'
                        ? 'bg-navy text-white'
                        : 'border border-slate-200 bg-slate-50/80 text-slate-800',
                    )}
                  >
                    {msg.role === 'user' ? (
                      <p className="whitespace-pre-wrap break-words">{msg.content}</p>
                    ) : (
                      <FormattedAnswer content={msg.content} />
                    )}

                    {msg.response?.criteria && msg.response.approved && (
                      <div className="mt-3 overflow-hidden rounded-md border border-slate-200 bg-white p-3 text-slate-800">
                        <p className="mb-2 text-[11px] font-semibold uppercase tracking-wide text-slate-500">
                          Extracted criteria
                        </p>
                        <CriteriaCard criteria={msg.response.criteria} compact />
                      </div>
                    )}

                    {msg.response?.criteria && !msg.response.approved && (
                      <div className="mt-3 flex items-start gap-2 rounded-md border border-red-200 bg-red-50 px-3 py-2.5 text-xs text-red-900">
                        <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-600" />
                        <div className="min-w-0">
                          <p className="font-semibold">Guardrail Active · Unsupported Request</p>
                          <p className="mt-0.5 text-red-800">
                            {msg.response.criteria.unsupported_reason ||
                              'Outside the approved metformin_hba1c_v1 research template.'}
                          </p>
                        </div>
                      </div>
                    )}

                    {msg.response?.executed && msg.response.result && (
                      <VerifiedResultCard
                        result={msg.response.result}
                        approved={Boolean(msg.response.approved)}
                        usedFallback={Boolean(msg.response.used_fallback)}
                      />
                    )}
                  </div>
                </div>
              ))}

              {ask.isPending && (
                <div className="flex justify-start">
                  <div className="rounded-lg border border-slate-200 bg-slate-50 px-4 py-3 text-sm text-slate-500">
                    Running approved clinical workflow…
                  </div>
                </div>
              )}
              <div ref={bottomRef} />
            </div>

            {/* Composer — always below messages, never overlapping */}
            <div className="shrink-0 border-t border-slate-100 bg-white p-3 sm:p-4">
              <div className="flex w-full min-w-0 items-end gap-2">
                <Textarea
                  value={input}
                  onChange={(e) => setInput(e.target.value)}
                  placeholder="Ask about the approved research question, data dictionary, or quality…"
                  className="min-h-[4.5rem] max-h-40 min-w-0 flex-1 resize-y sm:min-h-[4.5rem]"
                  rows={3}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault()
                      void send(input)
                    }
                  }}
                />
                <Button
                  className="h-10 w-10 shrink-0 px-0 sm:h-10 sm:w-auto sm:px-4"
                  onClick={() => void send(input)}
                  loading={ask.isPending}
                  disabled={!input.trim()}
                  aria-label="Send message"
                >
                  <Send className="h-4 w-4" />
                  <span className="hidden sm:inline">Send</span>
                </Button>
              </div>
              <p className="mt-2 text-[11px] text-slate-400">
                Enter to send · Shift+Enter for new line · Counts always come from the Clinical Engine
              </p>
            </div>
          </CardContent>
        </Card>

        {/* Structured Criteria side panel */}
        <Card className="h-fit w-full min-w-0 overflow-hidden xl:sticky xl:top-4">
          <CardHeader className="flex flex-row items-center justify-between gap-2 border-b border-slate-100 px-4 py-3 sm:px-5 sm:py-3.5">
            <CardTitle className="text-sm">Latest criteria snapshot</CardTitle>
            {lastResponse?.criteria && (
              <button
                type="button"
                onClick={() => setShowRawCriteria((prev) => !prev)}
                className="inline-flex items-center gap-1 rounded px-2 py-1 text-[11px] font-medium text-slate-500 transition hover:bg-slate-100 hover:text-navy"
              >
                {showRawCriteria ? (
                  <>
                    <Eye className="h-3 w-3" />
                    Card
                  </>
                ) : (
                  <>
                    <Code2 className="h-3 w-3" />
                    JSON
                  </>
                )}
              </button>
            )}
          </CardHeader>
          <CardContent className="px-4 py-3 sm:px-5 sm:py-4">
            {lastResponse?.criteria ? (
              showRawCriteria ? (
                <pre className="max-h-[28rem] overflow-auto rounded-md bg-slate-950 p-3 font-mono text-[11px] leading-relaxed text-slate-100 sm:text-xs">
                  {JSON.stringify(lastResponse.criteria, null, 2)}
                </pre>
              ) : (
                <CriteriaCard criteria={lastResponse.criteria} />
              )
            ) : (
              <p className="text-sm text-slate-500">
                Run an approved research question to see structured criteria extracted for the clinical
                engine.
              </p>
            )}

            {lastResponse?.executed && lastResponse.result && (
              <div className="mt-4 rounded-lg border border-teal-200 bg-gradient-to-br from-teal-50 to-white p-3.5">
                <p className="text-[11px] font-semibold uppercase tracking-wide text-teal-700">
                  Last verified cohort
                </p>
                <p className="mt-1 text-3xl font-bold text-navy">
                  {formatNumber(
                    typeof lastResponse.result.cohort_count === 'number'
                      ? lastResponse.result.cohort_count
                      : null,
                  )}
                </p>
                <div className="mt-2.5 flex flex-wrap gap-1.5">
                  {lastResponse.approved && <Badge variant="success">Approved</Badge>}
                  {lastResponse.used_fallback && <Badge variant="warning">Fallback</Badge>}
                  {lastResponse.is_demo_data && <Badge variant="demo">Demo</Badge>}
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
