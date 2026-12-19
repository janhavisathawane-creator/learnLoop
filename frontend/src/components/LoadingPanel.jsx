import { useEffect, useState } from 'react'

/** Long-running request indicator with an elapsed timer, so a 30-60 s wait never looks frozen. */
export default function LoadingPanel({ title, steps = [], stepEverySeconds = 8 }) {
  const [seconds, setSeconds] = useState(0)

  useEffect(() => {
    const started = Date.now()
    const timer = setInterval(() => setSeconds(Math.floor((Date.now() - started) / 1000)), 1000)
    return () => clearInterval(timer)
  }, [])

  const step = steps.length ? steps[Math.min(Math.floor(seconds / stepEverySeconds), steps.length - 1)] : null

  return (
    <div role="status" aria-live="polite" className="flex items-center gap-4 rounded-lg border border-brand-200 bg-brand-50 px-4 py-4">
      <span className="size-6 shrink-0 animate-spin rounded-full border-2 border-brand-300 border-t-brand-700" aria-hidden="true" />
      <div className="text-sm">
        <p className="font-medium text-brand-900">{title}</p>
        <p className="text-brand-800">
          {step && <span>{step} </span>}
          <span className="tabular-nums text-brand-700">({seconds}s)</span>
        </p>
      </div>
    </div>
  )
}
