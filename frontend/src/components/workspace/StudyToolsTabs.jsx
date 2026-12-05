import { useRef, useState } from 'react'
import { api } from '../../services/api'
import MarkdownRenderer from '../MarkdownRenderer'

function flattenTopics(notebook) {
  const list = []
  for (const subj of notebook.subjects || []) {
    for (const unit of subj.units || []) {
      for (const topic of unit.topics || []) {
        list.push({ id: topic.id, title: topic.title, unitTitle: unit.title, topic })
      }
    }
  }
  return list
}

export function PyqsTab({ notebook, selectedTopicId, onNotebookUpdated }) {
  const fileRef = useRef(null)
  const topics = flattenTopics(notebook)
  const [filterTopicId, setFilterTopicId] = useState('all')
  const [busy, setBusy] = useState(false)
  const [solvingId, setSolvingId] = useState(null)
  const [error, setError] = useState('')
  const [questionDraft, setQuestionDraft] = useState('')
  const [yearDraft, setYearDraft] = useState('2024')
  const [marksDraft, setMarksDraft] = useState(10)
  const [topicDraft, setTopicDraft] = useState(selectedTopicId || topics[0]?.id || '')

  const pyqs = (notebook.pyqs || []).filter((p) =>
    filterTopicId === 'all' ? true : String(p.topic_id) === String(filterTopicId),
  )

  async function handleUploadPyq(file) {
    setBusy(true)
    setError('')
    try {
      const updated = await api.uploadPyqs(notebook.id, file)
      onNotebookUpdated(updated)
    } catch (err) {
      setError(err.message || 'Failed to extract PYQs.')
    } finally {
      setBusy(false)
    }
  }

  async function handleAddManual(e) {
    e.preventDefault()
    if (!questionDraft.trim()) return
    setBusy(true)
    setError('')
    try {
      const updated = await api.addPyqManual(notebook.id, {
        question: questionDraft.trim(),
        year: yearDraft.trim() || 'Previous Exam',
        marks: Number(marksDraft) || 10,
        topic_id: topicDraft ? Number(topicDraft) : null,
      })
      onNotebookUpdated(updated)
      setQuestionDraft('')
    } catch (err) {
      setError(err.message || 'Failed to add PYQ.')
    } finally {
      setBusy(false)
    }
  }

  async function handleSolve(pyqId) {
    setSolvingId(pyqId)
    setError('')
    try {
      const res = await api.solvePyq(pyqId)
      const nextPyqs = notebook.pyqs.map((p) =>
        p.id === pyqId ? { ...p, solution: res.solution } : p,
      )
      onNotebookUpdated({ ...notebook, pyqs: nextPyqs })
    } catch (err) {
      setError(err.message || 'Failed to generate solution.')
    } finally {
      setSolvingId(null)
    }
  }

  return (
    <div className="space-y-6">
      <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-2xs">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <div className="flex items-center gap-2">
              <h2 className="text-lg font-bold text-stone-900">
                Previous Year Questions (PYQs)
              </h2>
              <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-900">
                Actual Uploaded PYQs Only
              </span>
            </div>
            <p className="mt-1 text-xs text-stone-500">
              Upload PYQ PDFs/DOCX/TXT or add exam questions manually. Uploaded PYQs are
              never mixed with AI-generated practice questions.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,.docx,.txt"
              onChange={(e) => {
                const f = e.target.files?.[0]
                if (f) handleUploadPyq(f)
                e.target.value = ''
              }}
              className="hidden"
            />
            <button
              type="button"
              disabled={busy}
              onClick={() => fileRef.current?.click()}
              className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              Upload PYQ File
            </button>
          </div>
        </div>

        <form
          onSubmit={handleAddManual}
          className="mt-5 grid gap-3 rounded-xl border border-stone-200 bg-stone-50 p-4 sm:grid-cols-12"
        >
          <input
            type="text"
            value={questionDraft}
            onChange={(e) => setQuestionDraft(e.target.value)}
            placeholder="Add a previous year question (e.g., Explain 3-tier DBMS architecture with diagram)..."
            className="rounded-lg border border-stone-300 bg-white px-3 py-2 text-xs sm:col-span-6 focus:border-indigo-500 focus:outline-none"
          />
          <select
            value={topicDraft}
            onChange={(e) => setTopicDraft(e.target.value)}
            className="rounded-lg border border-stone-300 bg-white px-2.5 py-2 text-xs sm:col-span-3 focus:border-indigo-500 focus:outline-none"
          >
            <option value="">Map to topic...</option>
            {topics.map((t) => (
              <option key={t.id} value={t.id}>
                {t.title}
              </option>
            ))}
          </select>
          <input
            type="text"
            value={yearDraft}
            onChange={(e) => setYearDraft(e.target.value)}
            placeholder="Year"
            className="rounded-lg border border-stone-300 bg-white px-2.5 py-2 text-xs sm:col-span-1 focus:border-indigo-500 focus:outline-none"
          />
          <input
            type="number"
            min={1}
            max={50}
            value={marksDraft}
            onChange={(e) => setMarksDraft(e.target.value)}
            className="rounded-lg border border-stone-300 bg-white px-2.5 py-2 text-xs sm:col-span-1 focus:border-indigo-500 focus:outline-none"
          />
          <button
            type="submit"
            disabled={busy || !questionDraft.trim()}
            className="rounded-lg bg-stone-900 px-3 py-2 text-xs font-semibold text-white hover:bg-stone-800 disabled:opacity-40 sm:col-span-1"
          >
            Add
          </button>
        </form>

        {error && (
          <p className="mt-3 rounded-xl bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
            {error}
          </p>
        )}
      </div>

      {/* Topic Filter & PYQ List */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="text-sm font-bold text-stone-900">
          Topic-Wise PYQs ({pyqs.length})
        </h3>
        <select
          value={filterTopicId}
          onChange={(e) => setFilterTopicId(e.target.value)}
          className="rounded-xl border border-stone-300 bg-white px-3 py-1.5 text-xs font-medium text-stone-700"
        >
          <option value="all">All Topics</option>
          {topics.map((t) => (
            <option key={t.id} value={t.id}>
              {t.title}
            </option>
          ))}
        </select>
      </div>

      {pyqs.length === 0 ? (
        <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-sm text-stone-500">
          No PYQs uploaded yet. Upload a past paper file or add a question above.
        </div>
      ) : (
        <div className="space-y-3">
          {pyqs.map((pyq) => {
            const topicObj = topics.find((t) => t.id === pyq.topic_id)
            return (
              <div
                key={pyq.id}
                className="rounded-2xl border border-stone-200 bg-white p-5 shadow-2xs"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-2 text-[11px] font-semibold">
                    <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-amber-900">
                      Uploaded PYQ
                    </span>
                    <span className="rounded bg-stone-100 px-2 py-0.5 text-stone-700">
                      {pyq.year} • {pyq.marks} Marks
                    </span>
                    {topicObj && (
                      <span className="rounded bg-indigo-50 px-2 py-0.5 text-indigo-700">
                        {topicObj.title}
                      </span>
                    )}
                    {pyq.recurring_count > 1 && (
                      <span className="rounded bg-rose-50 px-2 py-0.5 text-rose-700">
                        Recurring ({pyq.recurring_count}x)
                      </span>
                    )}
                  </div>

                  <button
                    type="button"
                    disabled={solvingId === pyq.id}
                    onClick={() => handleSolve(pyq.id)}
                    className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                  >
                    {solvingId === pyq.id
                      ? 'Solving...'
                      : pyq.solution
                        ? 'Regenerate Solution'
                        : 'Generate Solution'}
                  </button>
                </div>

                <p className="mt-3 text-sm font-semibold text-stone-900">{pyq.question}</p>

                {pyq.solution && (
                  <div className="mt-4 rounded-xl border border-emerald-200 bg-emerald-50/40 p-4">
                    <MarkdownRenderer content={pyq.solution} />
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}
    </div>
  )
}

export function PracticeTab({
  notebook,
  selectedTopicId,
  onSelectTopic,
  onTopicUpdated,
}) {
  const topics = flattenTopics(notebook)
  const active = topics.find((t) => t.id === selectedTopicId) || topics[0] || null
  const [busy, setBusy] = useState(false)
  const [answers, setAnswers] = useState({})
  const [error, setError] = useState('')

  if (!active) {
    return (
      <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-sm text-stone-500">
        Add topics in the Syllabus tab to practice questions.
      </div>
    )
  }

  const practice = active.topic.practice || {}
  const hasPractice = Boolean(practice.mcqs?.length)

  async function handleGenerate() {
    setBusy(true)
    setError('')
    try {
      const updatedTopic = await api.generatePractice(notebook.id, active.id)
      onTopicUpdated(updatedTopic)
      setAnswers({})
    } catch (err) {
      setError(err.message || 'Failed to generate practice questions.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-stone-200 bg-white p-6 shadow-2xs">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-lg font-bold text-stone-900">Topic Question Practice</h2>
            <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700">
              AI-Generated Practice
            </span>
          </div>
          <p className="mt-1 text-xs text-stone-500">
            Practice MCQs, short-answer, long-answer, and conceptual questions right after
            reading a topic.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={active.id}
            onChange={(e) => onSelectTopic(Number(e.target.value))}
            className="rounded-xl border border-stone-300 bg-white px-3 py-2 text-xs font-medium text-stone-800"
          >
            {topics.map((t) => (
              <option key={t.id} value={t.id}>
                {t.title}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={busy}
            onClick={handleGenerate}
            className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {busy ? 'Generating...' : hasPractice ? 'Regenerate Set' : 'Generate Practice Set'}
          </button>
        </div>
      </div>

      {error && (
        <p className="rounded-xl bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
          {error}
        </p>
      )}

      {!hasPractice ? (
        <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-sm text-stone-500">
          Click <strong>Generate Practice Set</strong> to create MCQs, short-answer,
          long-answer, and conceptual questions for <strong>{active.title}</strong>.
        </div>
      ) : (
        <div className="space-y-6">
          {/* MCQs */}
          <div className="rounded-2xl border border-stone-200 bg-white p-6">
            <h3 className="text-base font-bold text-stone-900">Multiple Choice Questions</h3>
            <div className="mt-4 space-y-5">
              {practice.mcqs.map((mcq, qIdx) => {
                const chosen = answers[qIdx]
                return (
                  <div key={qIdx} className="rounded-xl border border-stone-200 bg-stone-50 p-4">
                    <p className="text-sm font-semibold text-stone-900">
                      {qIdx + 1}. {mcq.question}
                    </p>
                    <div className="mt-3 grid gap-2 sm:grid-cols-2">
                      {mcq.options.map((opt, oIdx) => {
                        const isChosen = chosen === oIdx
                        const isCorrect = mcq.answer_index === oIdx
                        let cls = 'border-stone-200 bg-white text-stone-800 hover:border-indigo-300'
                        if (chosen !== undefined) {
                          if (isCorrect) cls = 'border-emerald-500 bg-emerald-50 text-emerald-900'
                          else if (isChosen) cls = 'border-rose-400 bg-rose-50 text-rose-900'
                        }
                        return (
                          <button
                            key={oIdx}
                            type="button"
                            onClick={() => setAnswers((p) => ({ ...p, [qIdx]: oIdx }))}
                            className={`rounded-lg border px-3 py-2 text-left text-xs font-medium transition ${cls}`}
                          >
                            {opt}
                          </button>
                        )
                      })}
                    </div>
                    {chosen !== undefined && (
                      <p className="mt-2.5 text-xs text-stone-700">
                        <strong>Explanation:</strong> {mcq.explanation}
                      </p>
                    )}
                  </div>
                )
              })}
            </div>
          </div>

          {/* Short & Long & Conceptual */}
          <div className="grid gap-4 lg:grid-cols-2">
            <div className="rounded-2xl border border-stone-200 bg-white p-5">
              <h3 className="text-sm font-bold text-stone-900">Short-Answer Questions</h3>
              <div className="mt-3 space-y-3">
                {(practice.short_answers || []).map((item, idx) => (
                  <details
                    key={idx}
                    className="rounded-xl border border-stone-200 bg-stone-50 p-3 text-xs"
                  >
                    <summary className="cursor-pointer font-semibold text-stone-900">
                      {item.question}
                    </summary>
                    <p className="mt-2 leading-relaxed text-stone-700">{item.answer}</p>
                  </details>
                ))}
              </div>
            </div>

            <div className="rounded-2xl border border-stone-200 bg-white p-5">
              <h3 className="text-sm font-bold text-stone-900">
                Long-Answer &amp; Conceptual
              </h3>
              <div className="mt-3 space-y-3">
                {(practice.long_answers || []).map((item, idx) => (
                  <details
                    key={`la-${idx}`}
                    className="rounded-xl border border-stone-200 bg-stone-50 p-3 text-xs"
                  >
                    <summary className="cursor-pointer font-semibold text-stone-900">
                      {item.question}
                    </summary>
                    <pre className="mt-2 whitespace-pre-wrap font-sans leading-relaxed text-stone-700">
                      {item.outline}
                    </pre>
                  </details>
                ))}
                {(practice.conceptual || []).map((item, idx) => (
                  <details
                    key={`cq-${idx}`}
                    className="rounded-xl border border-indigo-200 bg-indigo-50/40 p-3 text-xs"
                  >
                    <summary className="cursor-pointer font-semibold text-indigo-950">
                      Conceptual: {item.question}
                    </summary>
                    <p className="mt-2 leading-relaxed text-stone-700">{item.explanation}</p>
                  </details>
                ))}
              </div>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}

export function RevisionTab({
  notebook,
  selectedTopicId,
  onSelectTopic,
  onTopicUpdated,
}) {
  const topics = flattenTopics(notebook)
  const active = topics.find((t) => t.id === selectedTopicId) || topics[0] || null
  const [busy, setBusy] = useState(false)

  if (!active) {
    return (
      <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-sm text-stone-500">
        Add topics in the Syllabus tab to view revision sheets.
      </div>
    )
  }

  const rev = active.topic.revision || {}
  const hasRev = Boolean(rev.quick_summary)

  async function handleGenerate() {
    setBusy(true)
    try {
      const updated = await api.generateRevision(notebook.id, active.id)
      onTopicUpdated(updated)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-stone-200 bg-white p-6 shadow-2xs">
        <div>
          <h2 className="text-lg font-bold text-stone-900">Topic Revision Sheet</h2>
          <p className="mt-1 text-xs text-stone-500">
            Quick summary, key definitions, rules, differences, exam points, and rapid
            self-test prompts.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <select
            value={active.id}
            onChange={(e) => onSelectTopic(Number(e.target.value))}
            className="rounded-xl border border-stone-300 bg-white px-3 py-2 text-xs font-medium text-stone-800"
          >
            {topics.map((t) => (
              <option key={t.id} value={t.id}>
                {t.title}
              </option>
            ))}
          </select>
          <button
            type="button"
            disabled={busy}
            onClick={handleGenerate}
            className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            {busy ? 'Generating...' : hasRev ? 'Refresh Sheet' : 'Generate Revision Sheet'}
          </button>
        </div>
      </div>

      {!hasRev ? (
        <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-sm text-stone-500">
          Click <strong>Generate Revision Sheet</strong> (or generate topic notes) to build
          your quick revision card for <strong>{active.title}</strong>.
        </div>
      ) : (
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-2xl border border-stone-200 bg-white p-5 md:col-span-2">
            <h3 className="text-sm font-bold text-indigo-700">Quick Summary</h3>
            <p className="mt-2 text-sm leading-relaxed text-stone-700">{rev.quick_summary}</p>
          </div>

          <div className="rounded-2xl border border-stone-200 bg-white p-5">
            <h3 className="text-sm font-bold text-stone-900">Important Definitions</h3>
            <ul className="mt-3 space-y-2.5 text-xs text-stone-700">
              {(rev.important_definitions || []).map((d, idx) => (
                <li key={idx} className="rounded-lg bg-stone-50 p-3">
                  <strong className="text-stone-900">{d.term}:</strong> {d.definition}
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-2xl border border-stone-200 bg-white p-5">
            <h3 className="text-sm font-bold text-stone-900">
              Key Rules &amp; Important Points
            </h3>
            <ul className="mt-3 list-disc space-y-2 pl-4 text-xs text-stone-700">
              {(rev.key_formulas_and_rules || []).map((rule, idx) => (
                <li key={`r-${idx}`}>{rule}</li>
              ))}
              {(rev.important_points || []).map((pt, idx) => (
                <li key={`p-${idx}`}>{pt}</li>
              ))}
            </ul>
          </div>

          <div className="rounded-2xl border border-stone-200 bg-white p-5 md:col-span-2">
            <h3 className="text-sm font-bold text-stone-900">Important Differences</h3>
            <div className="mt-3 overflow-x-auto rounded-xl border border-stone-200">
              <table className="min-w-full divide-y divide-stone-200 text-left text-xs">
                <thead className="bg-stone-50 font-semibold text-stone-800">
                  <tr>
                    <th className="px-3 py-2">Dimension</th>
                    <th className="px-3 py-2">Conceptual / Logical</th>
                    <th className="px-3 py-2">Physical / Implementation</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-stone-100 text-stone-700">
                  {(rev.important_differences || []).map((diff, idx) => (
                    <tr key={idx}>
                      <td className="px-3 py-2 font-semibold text-stone-900">
                        {diff.dimension}
                      </td>
                      <td className="px-3 py-2">{diff.left}</td>
                      <td className="px-3 py-2">{diff.right}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="rounded-2xl border border-stone-200 bg-white p-5 md:col-span-2">
            <h3 className="text-sm font-bold text-stone-900">Short Revision Questions</h3>
            <ol className="mt-3 list-decimal space-y-1.5 pl-5 text-xs font-medium text-stone-700">
              {(rev.short_revision_questions || []).map((q, idx) => (
                <li key={idx}>{q}</li>
              ))}
            </ol>
          </div>
        </div>
      )}
    </div>
  )
}
