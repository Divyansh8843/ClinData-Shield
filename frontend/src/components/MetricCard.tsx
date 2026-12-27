import type { LucideIcon } from 'lucide-react'
import { Card, CardContent } from '@/components/ui'
import { cn, formatNumber } from '@/lib/utils'

interface MetricCardProps {
  label: string
  value: number | string | null | undefined
  icon: LucideIcon
  hint?: string
  accent?: 'teal' | 'cyan' | 'navy'
}

const accents = {
  teal: 'bg-teal-50 text-teal-600',
  cyan: 'bg-cyan-50 text-cyan-600',
  navy: 'bg-navy/5 text-navy',
}

export function MetricCard({ label, value, icon: Icon, hint, accent = 'teal' }: MetricCardProps) {
  const display = typeof value === 'number' ? formatNumber(value) : (value ?? '—')
  return (
    <Card>
      <CardContent className="flex items-start gap-4 py-5">
        <div className={cn('flex h-10 w-10 shrink-0 items-center justify-center rounded-lg', accents[accent])}>
          <Icon className="h-5 w-5" />
        </div>
        <div className="min-w-0">
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
          <p className="mt-1 truncate text-2xl font-semibold text-navy">{display}</p>
          {hint && <p className="mt-0.5 text-xs text-slate-400">{hint}</p>}
        </div>
      </CardContent>
    </Card>
  )
}
