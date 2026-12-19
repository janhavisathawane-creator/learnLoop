import { describeError } from '../lib/errors'
import Alert from './Alert'

/** Shows an ApiError with its details and, when it can help, a "Try again" button. */
export default function ErrorAlert({ error, onRetry, title = 'That did not work' }) {
  if (!error) return null
  const { message, details, retryable } = describeError(error)
  return (
    <Alert
      tone="error"
      title={title}
      action={
        retryable && onRetry ? (
          <button type="button" onClick={onRetry} className="btn-secondary">
            Try again
          </button>
        ) : null
      }
    >
      <p>{message}</p>
      {details.length > 0 && (
        <ul className="mt-2 list-disc space-y-0.5 pl-5 text-red-800">
          {details.map((d) => (
            <li key={d}>{d}</li>
          ))}
        </ul>
      )}
    </Alert>
  )
}
