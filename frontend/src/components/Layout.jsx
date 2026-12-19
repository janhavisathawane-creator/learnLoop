import { Link, Outlet, useLocation } from 'react-router'
import { USE_FIXTURES } from '../api/learnloop'
import { useSession } from '../state/session'

const STEPS = [
  { path: '/', label: 'Set up' },
  { path: '/topics', label: 'Review topics' },
]

export default function Layout() {
  const { pathname } = useLocation()
  const { mock } = useSession()
  const current = STEPS.findIndex((s) => s.path === pathname)

  return (
    <div className="min-h-dvh bg-slate-50 text-slate-900">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:rounded focus:bg-white focus:px-3 focus:py-2 focus:shadow">
        Skip to content
      </a>
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-4xl flex-wrap items-center justify-between gap-3 px-4 py-3">
          <Link to="/" className="flex items-center gap-2 font-semibold tracking-tight">
            <img src="/favicon.svg" alt="" className="size-7" />
            LearnLoop
          </Link>
          <div className="flex items-center gap-3">
            {current >= 0 && (
              <ol className="flex items-center gap-2 text-sm" aria-label="Progress">
                {STEPS.map((step, i) => (
                  <li key={step.path} className="flex items-center gap-2">
                    {i > 0 && <span className="h-px w-5 bg-slate-300" aria-hidden="true" />}
                    <span
                      aria-current={i === current ? 'step' : undefined}
                      className={
                        i === current
                          ? 'rounded-full bg-brand-600 px-2.5 py-0.5 font-medium text-white'
                          : i < current
                            ? 'rounded-full bg-brand-100 px-2.5 py-0.5 text-brand-800'
                            : 'rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-500'
                      }
                    >
                      {i + 1}. {step.label}
                    </span>
                  </li>
                ))}
              </ol>
            )}
            {(USE_FIXTURES || mock) && (
              <span
                className="rounded-md border border-amber-300 bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-800"
                title={USE_FIXTURES ? 'VITE_USE_FIXTURES=true: answers come from src/fixtures' : 'The backend marked this response as mock data'}
              >
                Sample data
              </span>
            )}
          </div>
        </div>
      </header>
      <main id="main" className="mx-auto max-w-4xl px-4 py-8">
        <Outlet />
      </main>
    </div>
  )
}
