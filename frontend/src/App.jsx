import { useState } from 'react'
import { readFile } from './readFile.js'

// Keep these limits in sync with app/main.py
const MIN_CHARS = 50
const MAX_CHARS = 10000

async function post(path, body) {
  const res = await fetch(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  }).catch(() => null)

  const data = await res?.json().catch(() => null)
  if (!res?.ok || !data) {
    // FastAPI validation errors put an array in detail; only show plain messages
    throw new Error(
      typeof data?.detail === 'string' ? data.detail : 'Something went wrong. Please try again.',
    )
  }
  return data
}

function DocumentField({ id, label, value, onChange }) {
  const [error, setError] = useState('')

  async function handleFile(e) {
    const file = e.target.files[0]
    e.target.value = '' // lets the same file be picked again
    if (!file) return
    setError('')
    try {
      onChange(await readFile(file))
    } catch (err) {
      setError(err.message)
    }
  }

  return (
    <div className="field">
      <div className="field-head">
        <label htmlFor={id}>{label}</label>
        <label className="upload">
          Open PDF or TXT
          <input type="file" accept=".pdf,.txt" onChange={handleFile} aria-label={`Open ${label} file`} />
        </label>
      </div>
      <textarea
        id={id}
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder="Paste the text here, or open a file"
      />
      <small className={value.trim().length > MAX_CHARS ? 'over' : ''}>
        {value.trim().length.toLocaleString()} characters ({MIN_CHARS} to {MAX_CHARS.toLocaleString()} allowed)
      </small>
      {error && <p className="error" role="alert">{error}</p>}
    </div>
  )
}

function List({ title, items, ordered }) {
  const Tag = ordered ? 'ol' : 'ul'
  return (
    <section>
      <h3>{title}</h3>
      {items.length ? (
        <Tag>{items.map((item, i) => <li key={i}>{item}</li>)}</Tag>
      ) : (
        <p className="muted">None</p>
      )}
    </section>
  )
}

function ScorePart({ label, value, max }) {
  return (
    <div>
      <div className="part-label"><span>{label}</span><span>{value} / {max}</span></div>
      <meter value={value} max={max} aria-label={label} />
    </div>
  )
}

function FitReport({ report }) {
  return (
    <article className="card">
      <h2>Fit report</h2>
      <p className={`score ${report.verdict}`}>
        <strong>{report.matchScore}</strong> / 100, {report.verdict} match
      </p>
      <div className="parts">
        <ScorePart label="Must-have skills" value={report.mustHaveScore} max={60} />
        <ScorePart label="Experience" value={report.experienceScore} max={25} />
        <ScorePart label="Nice-to-have skills" value={report.niceToHaveScore} max={15} />
      </div>
      <div className="grid">
        <List title="Strengths" items={report.strengths} />
        <List title="Risks" items={report.risks} />
        <List title="Missing must-have skills" items={report.missingMustHaveSkills} />
        <List title="Missing nice-to-have skills" items={report.missingNiceToHaveSkills} />
      </div>
    </article>
  )
}

export default function App() {
  const [resume, setResume] = useState('')
  const [jd, setJd] = useState('')
  const [submitted, setSubmitted] = useState(null) // the texts the current report is about
  const [report, setReport] = useState(null)
  const [prep, setPrep] = useState(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState('') // '', 'report' or 'prep'

  const ready = [resume, jd].every((text) => {
    const { length } = text.trim()
    return length >= MIN_CHARS && length <= MAX_CHARS
  })

  async function run(name, action) {
    setLoading(name)
    setError('')
    try {
      await action()
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading('')
    }
  }

  function handleAnalyze(e) {
    e.preventDefault()
    const documents = { resume, jd }
    setReport(null)
    setPrep(null)
    run('report', async () => {
      setReport(await post('/api/analyze', documents))
      setSubmitted(documents)
    })
  }

  const handlePrep = () => run('prep', async () => setPrep(await post('/api/prep', submitted)))

  return (
    <main>
      <h1>HireLens</h1>
      <p className="muted">See how well a resume fits a job description, and prepare for the interview.</p>

      <form onSubmit={handleAnalyze}>
        <div className="grid">
          <DocumentField id="resume" label="Resume" value={resume} onChange={setResume} />
          <DocumentField id="jd" label="Job description" value={jd} onChange={setJd} />
        </div>
        <button disabled={!ready || !!loading}>{loading === 'report' ? 'Analyzing…' : 'Analyze'}</button>
        <p className="muted note">
          HireLens does not store your text. It is sent to Groq, an AI provider, for analysis. AI scores
          can be wrong, so do not use them as the only basis for a hiring decision.
        </p>
      </form>

      <div aria-live="polite">
        {report && <FitReport report={report} />}
        {report && !prep && (
          <button onClick={handlePrep} disabled={!!loading}>
            {loading === 'prep' ? 'Preparing…' : 'Prepare for the interview'}
          </button>
        )}
        {prep && (
          <article className="card">
            <h2>Interview prep</h2>
            <p className="muted">Check every bullet against your real experience before you use it.</p>
            <List title="Resume bullets reworded for this job" items={prep.tailoredBullets} />
            <List title="Questions to practise" items={prep.interviewQuestions} ordered />
          </article>
        )}
      </div>
      {error && <p className="error" role="alert">{error}</p>}
    </main>
  )
}
