import { useEffect, useRef, useState } from 'react'
import { Bot, Send, AlertTriangle, CheckCircle2 } from 'lucide-react'
import { PageHeader } from '@/components/PageHeader'
import { DemoBanner } from '@/components/DemoBanner'
import {
  Badge,
  Button,
  Card,
  CardContent,
  CardHeader,
  CardTitle,
  Textarea,
} from '@/components/ui'
import { useAskAI } from '@/hooks/useAI'
import { cn, formatNumber, getErrorMessage } from '@/lib/utils'
import type { ChatMessage } from '@/types'

const SUGGESTIONS = [
  'How many T2D patients started metformin and later had HbA1c > 5.7%?',
  'Explain the approved research criteria',
  'What columns are in the observations dataset?',
]

const MODES = [
  { id: 'research', label: 'Research' },
  { id: 'dictionary', label: 'Dictionary' },
  { id: 'quality', label: 'Quality' },
  { id: 'explain', label: 'Explain' },
] as const

export function AssistantPage() {
  const [messages, setMessages] = useState<ChatMessage[]>([])
  const [input, setInput] = useState('')
  const [mode, setMode] = useState<(typeof MODES)[number]['id']>('research')
  const bottomRef = useRef<HTMLDivElement>(null)
  const ask = useAskAI()

  const lastResponse = [...messages].reverse().find((m) => m.role === 'assistant')?.response
  const llmUnavailable = lastResponse?.llm_available === false
  const showDemo = lastResponse?.is_demo_data === true

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth', block: 'end' })
  }, [messages, ask.isPending])

  const send = async (question: string) => {
    const trimmed = question.trim()
    if (!trimmed || ask.isPending) return

    const userMsg: ChatMessage = {
      id: crypto.randomUUID(),
      role: 'user',
      content: trimmed,
      timestamp: new Date(),
    }
    setMessages((prev) => [...prev, userMsg])
    setInput('')

    try {
      const response = await ask.mutateAsync({ question: trimmed, mode })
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

      <div className="grid w-full min-w-0 grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_minmax(260px,320px)]">
        {/* Chat panel */}
        <Card className="flex min-h-[28rem] w-full min-w-0 flex-col overflow-hidden sm:min-h-[32rem] lg:h-[min(68vh,40rem)]">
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
                        key={s}
                        type="button"
                        className="rounded-md border border-slate-200 bg-white px-3 py-2 text-left text-xs leading-relaxed text-slate-600 transition hover:border-teal-300 hover:bg-teal-50/50"
                        onClick={() => void send(s)}
                      >
                        {s}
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
                      'w-full max-w-[min(100%,42rem)] rounded-lg px-3 py-3 text-sm sm:px-4',
                      msg.role === 'user'
                        ? 'bg-navy text-white'
                        : 'border border-slate-200 bg-slate-50 text-slate-800',
                    )}
                  >
                    <p className="whitespace-pre-wrap break-words">{msg.content}</p>

                    {msg.response?.criteria && (
                      <div className="mt-3 overflow-hidden rounded-md border border-slate-200 bg-white p-3 text-slate-800">
                        <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-500">
                          Extracted criteria
                        </p>
                        <dl className="grid grid-cols-1 gap-x-3 gap-y-1.5 text-xs sm:grid-cols-2">
                          {Object.entries(msg.response.criteria).map(([k, v]) => (
                            <div key={k} className="min-w-0">
                              <dt className="truncate text-slate-400">{k}</dt>
                              <dd className="break-all font-medium text-navy">{String(v)}</dd>
                            </div>
                          ))}
                        </dl>
                      </div>
                    )}

                    {msg.response?.executed && msg.response.result && (
                      <div className="mt-3 overflow-hidden rounded-md border border-teal-200 bg-teal-50 p-3 text-slate-800">
                        <div className="mb-2 flex flex-wrap items-center gap-2 text-xs font-semibold text-teal-800">
                          <span className="inline-flex items-center gap-1.5">
                            <CheckCircle2 className="h-3.5 w-3.5 shrink-0" />
                            Verified clinical result
                          </span>
                          {msg.response.approved && <Badge variant="success">Approved</Badge>}
                          {msg.response.used_fallback && <Badge variant="warning">Fallback</Badge>}
                        </div>
                        <p className="text-sm font-semibold text-navy">
                          Cohort:{' '}
                          {formatNumber(
                            typeof msg.response.result.cohort_count === 'number'
                              ? msg.response.result.cohort_count
                              : null,
                          )}
                        </p>
                      </div>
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

        {/* Criteria side panel — stacks under chat on smaller screens */}
        <Card className="h-fit w-full min-w-0 overflow-hidden xl:sticky xl:top-4">
          <CardHeader className="px-4 py-3 sm:px-5 sm:py-4">
            <CardTitle>Latest criteria snapshot</CardTitle>
          </CardHeader>
          <CardContent className="px-4 py-3 sm:px-5 sm:py-4">
            {lastResponse?.criteria ? (
              <pre className="max-h-[28rem] overflow-auto rounded-md bg-slate-50 p-3 text-[11px] leading-relaxed text-slate-700 sm:text-xs">
                {JSON.stringify(lastResponse.criteria, null, 2)}
              </pre>
            ) : (
              <p className="text-sm text-slate-500">
                Run an approved research question to see structured criteria extracted for the clinical
                engine.
              </p>
            )}

            {lastResponse?.executed && lastResponse.result && (
              <div className="mt-4 rounded-md border border-teal-200 bg-teal-50 p-3">
                <p className="text-xs font-semibold uppercase tracking-wide text-teal-700">
                  Last verified cohort
                </p>
                <p className="mt-1 text-2xl font-semibold text-navy">
                  {formatNumber(
                    typeof lastResponse.result.cohort_count === 'number'
                      ? lastResponse.result.cohort_count
                      : null,
                  )}
                </p>
                <div className="mt-2 flex flex-wrap gap-1.5">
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
