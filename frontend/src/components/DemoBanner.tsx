import { AlertTriangle } from 'lucide-react'

export function DemoBanner({ message }: { message?: string }) {
  return (
    <div className="mb-4 flex items-start gap-3 rounded-md border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-900">
      <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
      <div>
        <p className="font-semibold">DEMO DATA</p>
        <p className="text-amber-800/90">
          {message ??
            'Synthetic demo data — not official results. Do not treat these figures as production clinical findings.'}
        </p>
      </div>
    </div>
  )
}
