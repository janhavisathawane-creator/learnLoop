import { useRef, useState } from 'react'
import { useNavigate } from 'react-router'
import { createStudent, createSubject } from '../api/learnloop'
import ErrorAlert from '../components/ErrorAlert'
import Field from '../components/Field'
import LoadingPanel from '../components/LoadingPanel'
import { addDaysISO, daysBetween, todayISO } from '../lib/dates'
import { FILE_ERROR_CODES, describeError } from '../lib/errors'
import { LIMITS, validateOnboarding } from '../lib/validation'
import { useSession } from '../state/session'

const FIELD_ORDER = ['name', 'minutesPerDay', 'examDate', 'subjectName', 'syllabus']

export default function Onboarding() {
  const navigate = useNavigate()
  const session = useSession()
  const today = todayISO()

  const [values, setValues] = useState(() => ({
    name: session.student?.name ?? '',
    minutesPerDay: session.student?.minutesPerDay ? String(session.student.minutesPerDay) : '',
    examDate: session.subject?.examDate ?? '',
    subjectName: session.subject?.name ?? '',
    syllabus: null,
  }))
  const [errors, setErrors] = useState({})
  const [submitError, setSubmitError] = useState(null)
  const [busy, setBusy] = useState(null) // null | 'student' | 'subject'
  const formRef = useRef(null)

  const set = (field) => (event) => {
    const value = field === 'syllabus' ? event.target.files?.[0] ?? null : event.target.value
    setValues((v) => ({ ...v, [field]: value }))
    if (errors[field]) setErrors(({ [field]: _removed, ...rest }) => rest)
  }

  async function handleSubmit(event) {
    event.preventDefault()
    if (busy) return
    setSubmitError(null)

    const found = validateOnboarding(values, today)
    setErrors(found)
    const firstInvalid = FIELD_ORDER.find((f) => found[f])
    if (firstInvalid) {
      formRef.current?.querySelector(`#${firstInvalid}`)?.focus()
      return
    }

    const name = values.name.trim()
    const minutesPerDay = Number(values.minutesPerDay)
    try {
      // Reuse the student from an earlier attempt, so retrying a failed upload never creates a duplicate.
      let student = session.student
      if (!student || student.name !== name || student.minutesPerDay !== minutesPerDay) {
        setBusy('student')
        const res = await createStudent({ name, minutesPerDay })
        student = res.data
        session.update({ student, mock: res.mock })
      }

      setBusy('subject')
      const res = await createSubject({
        file: values.syllabus,
        name: values.subjectName.trim(),
        examDate: values.examDate,
        studentId: student.id,
      })
      session.update({ subject: res.data, topicsSaved: false, mock: session.mock || res.mock })
      navigate('/topics')
    } catch (err) {
      if (FILE_ERROR_CODES.has(err.code)) {
        setErrors((e) => ({ ...e, syllabus: describeError(err).message }))
        formRef.current?.querySelector('#syllabus')?.focus()
      } else {
        setSubmitError(err)
      }
    } finally {
      setBusy(null)
    }
  }

  const daysLeft = values.examDate && !errors.examDate ? daysBetween(today, values.examDate) : null

  return (
    <div className="mx-auto max-w-xl">
      <h1 className="text-2xl font-semibold tracking-tight">Plan your study time</h1>
      <p className="mt-1 text-slate-600">
        Tell us how much time you have and upload your syllabus. We&apos;ll pull out the topics so you can check them.
      </p>

      <form ref={formRef} onSubmit={handleSubmit} noValidate className="mt-6 space-y-5 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <fieldset disabled={!!busy} className="space-y-5">
          <Field id="name" label="Your name" error={errors.name}>
            {(a11y) => (
              <input {...a11y} className="input" autoComplete="given-name" value={values.name} onChange={set('name')} maxLength={LIMITS.nameMax} />
            )}
          </Field>

          <div className="grid gap-5 sm:grid-cols-2">
            <Field
              id="minutesPerDay"
              label="Study time per day"
              hint={`Minutes, ${LIMITS.minutesPerDayMin}–${LIMITS.minutesPerDayMax}`}
              error={errors.minutesPerDay}
            >
              {(a11y) => (
                <div className="relative">
                  <input
                    {...a11y}
                    className="input pr-16"
                    inputMode="numeric"
                    placeholder="90"
                    value={values.minutesPerDay}
                    onChange={set('minutesPerDay')}
                  />
                  <span className="pointer-events-none absolute inset-y-0 right-3 flex items-center text-sm text-slate-500">min</span>
                </div>
              )}
            </Field>

            <Field
              id="examDate"
              label="Exam date"
              hint={daysLeft ? `${daysLeft} day${daysLeft === 1 ? '' : 's'} from today` : 'The exam day itself is not a study day'}
              error={errors.examDate}
            >
              {(a11y) => <input {...a11y} type="date" className="input" min={addDaysISO(today, 1)} value={values.examDate} onChange={set('examDate')} />}
            </Field>
          </div>

          <Field id="subjectName" label="Subject" error={errors.subjectName}>
            {(a11y) => (
              <input
                {...a11y}
                className="input"
                placeholder="Data Structures"
                value={values.subjectName}
                onChange={set('subjectName')}
                maxLength={LIMITS.subjectNameMax}
              />
            )}
          </Field>

          <Field id="syllabus" label="Syllabus" hint="PDF with selectable text, up to 10 MB" error={errors.syllabus}>
            {(a11y) => (
              <input
                {...a11y}
                type="file"
                accept="application/pdf,.pdf"
                onChange={set('syllabus')}
                className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-md file:border-0 file:bg-brand-50 file:px-3 file:py-2 file:font-medium file:text-brand-800 hover:file:bg-brand-100"
              />
            )}
          </Field>
        </fieldset>

        {busy === 'subject' && (
          <LoadingPanel
            title="Reading your syllabus"
            steps={['Extracting text from the PDF…', 'Finding topics and exam weights…', 'Working out prerequisites…', 'Almost there, this can take up to a minute…']}
          />
        )}
        {busy === 'student' && <LoadingPanel title="Saving your profile" />}

        <ErrorAlert error={submitError} onRetry={() => formRef.current?.requestSubmit()} />

        <button type="submit" className="btn-primary w-full" disabled={!!busy}>
          {busy ? 'Working…' : 'Extract topics'}
        </button>
      </form>
    </div>
  )
}
