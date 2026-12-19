import { Link } from 'react-router'

export default function NotFound() {
  return (
    <div className="mx-auto max-w-md text-center">
      <h1 className="text-2xl font-semibold">Page not found</h1>
      <p className="mt-2 text-slate-600">That page doesn&apos;t exist.</p>
      <Link to="/" className="btn-primary mt-6 inline-flex">
        Back to the start
      </Link>
    </div>
  )
}
