import { cn } from '@/lib/utils'

export interface ProgressProps {
  value: number
  className?: string
  barClassName?: string
}

export function Progress({ value, className, barClassName }: ProgressProps) {
  const clamped = Math.min(100, Math.max(0, value))
  return (
    <div className={cn('h-2 w-full overflow-hidden rounded-full bg-slate-100', className)}>
      <div
        className={cn('h-full rounded-full bg-teal-500 transition-all duration-300', barClassName)}
        style={{ width: `${clamped}%` }}
      />
    </div>
  )
}
