import { useMemo, useState } from 'react'
import { Link, Navigate } from 'react-router'
import { updateTopics } from '../api/learnloop'
import Alert from '../components/Alert'
import ErrorAlert from '../components/ErrorAlert'
import { formatLongDate } from '../lib/dates'
import { findPrerequisiteCycle, validateTopics } from '../lib/validation'
import { useSession } from '../state/session'

const toDraft = (topics) =>
  topics.map((t) => ({ ...t, examWeight: String(t.examWeight), baseMinutes: String(t.baseMinutes), prerequisiteIds: [...(t.prerequisiteIds || [])] }))

export default function TopicReview() {
  const session = useSession()
  const subject = session.subject
  const [draft, setDraft] = useState(() => (subject ? toDraft(subject.topics) : []))
  const [saving, setSaving] = useState(false)
  const [saveError, setSaveError] = useState(null)
  const [saved, setSaved] = useState(!!session.topicsSaved)

  const nameOf = useMemo(() => new Map(draft.map((t) => [t.id, t.name])), [draft])
  const fieldErrors = useMemo(() => validateTopics(draft), [draft])
  const cycle = useMemo(() => findPrerequisiteCycle(draft), [draft])
  const totalWeight = draft.reduce((sum, t) => sum + (Number(t.examWeight) || 0), 0)
  const totalMinutes = draft.reduce((sum, t) => sum + (Number(t.baseMinutes) || 0), 0)
  const dirty = useMemo(() => subject && JSON.stringify(toDraft(subject.topics)) !== JSON.stringify(draft), [subject, draft])

  if (!subject) return <Navigate to="/" replace />

  const edit = (id, patch) => {
    setSaved(false)
    setSaveError(null)
    setDraft((topics) => topics.map((t) => (t.id === id ? { ...t, ...patch } : t)))
  }

  async function save() {
    if (saving || cycle || Object.keys(fieldErrors).length) return
    setSaving(true)
    setSaveError(null)
    const topics = draft.map((t) => ({ ...t, examWeight: Number(t.examWeight), baseMinutes: Number(t.baseMinutes) }))
    try {
      const res = await updateTopics(subject.id, topics)
      const updated = { ...subject, ...res.data, topics: res.data?.topics ?? topics }
      session.update({ subject: updated, topicsSaved: true, mock: session.mock || res.mock })
      setDraft(toDraft(updated.topics))
      setSaved(true)
    } catch (err) {
      setSaveError(err)
    } finally {
      setSaving(false)
    }
  }

  const hasErrors = !!cycle || Object.keys(fieldErrors).length > 0

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Check your topics</h1>
          <p className="mt-1 text-slate-600">
            {subject.name} · exam on {formatLongDate(subject.examDate)}. Fix anything the syllabus reader got wrong.
          </p>
        </div>
        <Link to="/" className="text-sm font-medium text-brand-700 hover:underline">
          ← Change details
        </Link>
      </div>

      {subject.warnings?.length > 0 && (
        <Alert tone="warning" title="Please double-check">
          <ul className="list-disc space-y-0.5 pl-5">
            {subject.warnings.map((w) => (
              <li key={`${w.code}-${w.message}`}>{w.message}</li>
            ))}
          </ul>
        </Alert>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white shadow-sm">
        <table className="w-full min-w-[640px] text-left text-sm">
          <caption className="sr-only">Topics extracted from your syllabus</caption>
          <thead className="border-b border-slate-200 bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
            <tr>
              <th scope="col" className="px-4 py-3 font-medium">Topic</th>
              <th scope="col" className="w-28 px-4 py-3 font-medium">Exam weight</th>
              <th scope="col" className="w-32 px-4 py-3 font-medium">Study time</th>
              <th scope="col" className="px-4 py-3 font-medium">Learn first</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {draft.map((topic) => (
              <TopicRow key={topic.id} topic={topic} topics={draft} nameOf={nameOf} errors={fieldErrors[topic.id]} onEdit={edit} inCycle={cycle?.includes(topic.id)} />
            ))}
          </tbody>
          <tfoot className="border-t border-slate-200 bg-slate-50 text-slate-600">
            <tr>
              <th scope="row" className="px-4 py-2.5 font-medium">{draft.length} topics</th>
              <td className={`px-4 py-2.5 tabular-nums ${totalWeight === 100 ? '' : 'font-medium text-amber-700'}`}>{totalWeight}%</td>
              <td className="px-4 py-2.5 tabular-nums">{formatMinutes(totalMinutes)}</td>
              <td />
            </tr>
          </tfoot>
        </table>
      </div>

      {cycle && (
        <Alert tone="error" title="These prerequisites go round in a loop">
          {cycle.map((id) => nameOf.get(id)).join(' → ')}. Remove one of these links so there is a clear order to learn them in.
        </Alert>
      )}
      {!cycle && totalWeight !== 100 && (
        <Alert tone="warning">Exam weights add up to {totalWeight}%, not 100%. That&apos;s fine if it&apos;s intentional, but check for a typo.</Alert>
      )}

      <ErrorAlert error={saveError} onRetry={save} title="Your changes were not saved" />
      {saved && !dirty && (
        <Alert tone="success" title="Topics saved">
          Your study plan is built from these topics next.
        </Alert>
      )}

      <div className="flex flex-wrap items-center justify-end gap-3">
        {dirty && (
          <button type="button" className="btn-secondary" onClick={() => setDraft(toDraft(subject.topics))} disabled={saving}>
            Undo changes
          </button>
        )}
        <button type="button" className="btn-primary" onClick={save} disabled={saving || hasErrors || (saved && !dirty)}>
          {saving ? 'Saving…' : saved && !dirty ? 'Saved' : 'Save topics'}
        </button>
      </div>
    </div>
  )
}

function TopicRow({ topic, topics, nameOf, errors, onEdit, inCycle }) {
  const candidates = topics.filter((t) => t.id !== topic.id && !topic.prerequisiteIds.includes(t.id))
  const idBase = `topic-${topic.id}`

  return (
    <tr className={inCycle ? 'bg-red-50/60' : undefined}>
      <th scope="row" className="px-4 py-3 align-top font-medium text-slate-900">
        <span id={`${idBase}-name`}>{topic.name}</span>
        <p className="mt-0.5 text-xs font-normal text-slate-500">
          {topic.sourcePages?.length ? `Syllabus p. ${topic.sourcePages.join(', ')}` : 'Page not found'}
        </p>
      </th>
      <td className="px-4 py-3 align-top">
        <NumberCell
          id={`${idBase}-weight`}
          label={`Exam weight for ${topic.name}`}
          value={topic.examWeight}
          suffix="%"
          error={errors?.examWeight}
          onChange={(v) => onEdit(topic.id, { examWeight: v })}
        />
      </td>
      <td className="px-4 py-3 align-top">
        <NumberCell
          id={`${idBase}-minutes`}
          label={`Study time in minutes for ${topic.name}`}
          value={topic.baseMinutes}
          suffix="min"
          error={errors?.baseMinutes}
          onChange={(v) => onEdit(topic.id, { baseMinutes: v })}
        />
      </td>
      <td className="px-4 py-3 align-top">
        <ul className="flex flex-wrap gap-1.5" aria-label={`Prerequisites of ${topic.name}`}>
          {topic.prerequisiteIds.map((pid) => (
            <li key={pid} className="inline-flex items-center gap-1 rounded-full bg-slate-100 py-0.5 pl-2.5 pr-1 text-slate-700">
              {nameOf.get(pid) ?? `Topic ${pid}`}
              <button
                type="button"
                className="rounded-full px-1 text-slate-500 hover:bg-slate-200 hover:text-slate-800"
                aria-label={`Remove ${nameOf.get(pid)} as a prerequisite of ${topic.name}`}
                onClick={() => onEdit(topic.id, { prerequisiteIds: topic.prerequisiteIds.filter((x) => x !== pid) })}
              >
                ×
              </button>
            </li>
          ))}
          {topic.prerequisiteIds.length === 0 && <li className="text-slate-400">None</li>}
        </ul>
        {candidates.length > 0 && (
          <select
            className="mt-2 rounded-md border border-slate-300 bg-white px-2 py-1 text-xs text-slate-600"
            aria-label={`Add a prerequisite to ${topic.name}`}
            value=""
            onChange={(e) => onEdit(topic.id, { prerequisiteIds: [...topic.prerequisiteIds, Number(e.target.value)] })}
          >
            <option value="">+ Add</option>
            {candidates.map((c) => (
              <option key={c.id} value={c.id}>
                {c.name}
              </option>
            ))}
          </select>
        )}
      </td>
    </tr>
  )
}

function NumberCell({ id, label, value, suffix, error, onChange }) {
  return (
    <div>
      <div className="relative">
        <input
          id={id}
          aria-label={label}
          aria-invalid={error ? true : undefined}
          aria-describedby={error ? `${id}-error` : undefined}
          inputMode="numeric"
          className={`input py-1.5 pr-10 tabular-nums ${error ? 'border-red-400' : ''}`}
          value={value}
          onChange={(e) => onChange(e.target.value)}
        />
        <span className="pointer-events-none absolute inset-y-0 right-2.5 flex items-center text-xs text-slate-500">{suffix}</span>
      </div>
      {error && (
        <p id={`${id}-error`} className="mt-1 text-xs text-red-700">
          Use {error}
        </p>
      )}
    </div>
  )
}

function formatMinutes(total) {
  const h = Math.floor(total / 60)
  const m = total % 60
  return h ? `${h} h ${m ? `${m} min` : ''}`.trim() : `${m} min`
}
