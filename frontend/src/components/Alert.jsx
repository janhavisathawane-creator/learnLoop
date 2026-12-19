const TONES = {
  error: 'border-red-200 bg-red-50 text-red-900',
  warning: 'border-amber-200 bg-amber-50 text-amber-900',
  success: 'border-emerald-200 bg-emerald-50 text-emerald-900',
  info: 'border-sky-200 bg-sky-50 text-sky-900',
}

export default function Alert({ tone = 'info', title, children, action, ...rest }) {
  const role = tone === 'error' ? 'alert' : 'status'
  return (
    <div role={role} className={`rounded-lg border px-4 py-3 text-sm ${TONES[tone]}`} {...rest}>
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          {title && <p className="font-medium">{title}</p>}
          {children && <div className={title ? 'mt-1' : undefined}>{children}</div>}
        </div>
        {action}
      </div>
    </div>
  )
}
