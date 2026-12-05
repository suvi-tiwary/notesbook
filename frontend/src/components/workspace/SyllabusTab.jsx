import { useRef, useState } from 'react'
import { api } from '../../services/api'

export default function SyllabusTab({
  notebook,
  onNotebookUpdated,
  onOpenTopicNotes,
}) {
  const fileRef = useRef(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [showManual, setShowManual] = useState(false)
  const [manualSubject, setManualSubject] = useState(
    notebook.subjects?.[0]?.title || 'Database Management System',
  )
  const [manualText, setManualText] = useState(
    'Unit 1: Introduction to DBMS\nDatabase Fundamentals, Database Architecture, Data Models, ER Model\n\nUnit 2: Relational Model & SQL\nRelational Algebra, Keys and Constraints, SQL Queries',
  )
  const [newSubjectTitle, setNewSubjectTitle] = useState('')
  const [unitDrafts, setUnitDrafts] = useState({})
  const [topicDrafts, setTopicDrafts] = useState({})
  const [renamingTopicId, setRenamingTopicId] = useState(null)
  const [renameText, setRenameText] = useState('')

  async function runAction(fn) {
    setError('')
    setBusy(true)
    try {
      const updated = await fn()
      onNotebookUpdated(updated)
    } catch (err) {
      setError(err.message || 'Action failed.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-6">
      {/* Syllabus Upload / Manual / Regenerate Controls */}
      <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-2xs">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <h2 className="text-lg font-bold text-stone-900">
              Syllabus Upload &amp; Structure Extraction
            </h2>
            <p className="mt-1 text-xs text-stone-500">
              Upload PDF, DOCX, or TXT syllabi, load the AKTU DBMS sample, or edit the
              Subject → Unit → Topic hierarchy before generating notes.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <input
              ref={fileRef}
              type="file"
              accept=".pdf,.docx,.txt"
              onChange={(e) => {
                const file = e.target.files?.[0]
                if (file) {
                  runAction(() =>
                    api.uploadSyllabus(
                      notebook.id,
                      file,
                      notebook.subjects?.[0]?.title || notebook.name,
                    ),
                  )
                }
                e.target.value = ''
              }}
              className="hidden"
            />
            <button
              type="button"
              disabled={busy}
              onClick={() => fileRef.current?.click()}
              className="rounded-xl bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              Upload PDF / DOCX / TXT
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => runAction(() => api.loadSampleSyllabus(notebook.id))}
              className="rounded-xl border border-indigo-200 bg-indigo-50 px-3.5 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-50"
            >
              Load AKTU DBMS Sample
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => setShowManual((v) => !v)}
              className="rounded-xl border border-stone-300 bg-white px-3.5 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
            >
              {showManual ? 'Close Manual Input' : 'Create Manually'}
            </button>
            {notebook.latest_syllabus && (
              <button
                type="button"
                disabled={busy}
                onClick={() => runAction(() => api.regenerateSyllabus(notebook.id))}
                className="rounded-xl border border-stone-300 bg-stone-50 px-3.5 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-100"
              >
                Regenerate Structure
              </button>
            )}
          </div>
        </div>

        {notebook.latest_syllabus && (
          <div className="mt-4 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-emerald-200 bg-emerald-50/70 px-4 py-2.5 text-xs">
            <div className="flex items-center gap-2">
              <span className="rounded bg-emerald-600 px-2 py-0.5 font-mono text-[10px] font-bold text-white">
                {notebook.latest_syllabus.file_format}
              </span>
              <span className="font-semibold text-stone-900">
                {notebook.latest_syllabus.filename}
              </span>
            </div>
            {notebook.latest_syllabus.warnings?.length > 0 && (
              <span className="text-amber-800">
                {notebook.latest_syllabus.warnings[0]}
              </span>
            )}
          </div>
        )}

        {showManual && (
          <div className="mt-4 space-y-3 rounded-xl border border-stone-200 bg-stone-50 p-4">
            <div>
              <label className="block text-xs font-semibold text-stone-700">
                Subject Name
              </label>
              <input
                type="text"
                value={manualSubject}
                onChange={(e) => setManualSubject(e.target.value)}
                className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-stone-700">
                Syllabus Outline (Units &amp; Topics)
              </label>
              <textarea
                rows={5}
                value={manualText}
                onChange={(e) => setManualText(e.target.value)}
                className="mt-1 w-full rounded-lg border border-stone-300 bg-white px-3 py-2 font-mono text-xs focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <button
              type="button"
              disabled={busy}
              onClick={() =>
                runAction(() =>
                  api.createManualSyllabus(notebook.id, {
                    subject_title: manualSubject,
                    raw_text: manualText,
                  }),
                ).then(() => setShowManual(false))
              }
              className="rounded-lg bg-stone-900 px-4 py-2 text-xs font-semibold text-white hover:bg-stone-800"
            >
              Parse &amp; Save Syllabus
            </button>
          </div>
        )}

        {error && (
          <p className="mt-3 rounded-xl bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-700">
            {error}
          </p>
        )}
      </div>

      {/* Editable Subject -> Unit -> Topic Hierarchy */}
      <div className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <h3 className="text-base font-bold text-stone-900">
            Extracted Syllabus Hierarchy
          </h3>
          <div className="flex items-center gap-2">
            <input
              type="text"
              value={newSubjectTitle}
              onChange={(e) => setNewSubjectTitle(e.target.value)}
              placeholder="Add subject (e.g., Operating Systems)"
              className="w-60 rounded-xl border border-stone-300 bg-white px-3 py-1.5 text-xs focus:border-indigo-500 focus:outline-none"
            />
            <button
              type="button"
              disabled={busy || !newSubjectTitle.trim()}
              onClick={() => {
                const title = newSubjectTitle.trim()
                setNewSubjectTitle('')
                runAction(() => api.addSubject(notebook.id, title))
              }}
              className="rounded-xl bg-stone-900 px-3 py-1.5 text-xs font-semibold text-white disabled:opacity-40"
            >
              + Subject
            </button>
          </div>
        </div>

        {(notebook.subjects || []).length === 0 ? (
          <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-sm text-stone-500">
            Upload a syllabus file or load the AKTU DBMS sample above to populate subjects,
            units, and topics.
          </div>
        ) : (
          notebook.subjects.map((subject) => (
            <div
              key={subject.id}
              className="rounded-2xl border border-stone-200 bg-white p-5 shadow-2xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-stone-100 pb-3">
                <div className="flex items-center gap-2">
                  <span className="rounded-md bg-stone-900 px-2 py-0.5 text-[11px] font-bold text-white">
                    Subject
                  </span>
                  <h4 className="text-base font-bold text-stone-900">{subject.title}</h4>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="text"
                    value={unitDrafts[subject.id] || ''}
                    onChange={(e) =>
                      setUnitDrafts((p) => ({ ...p, [subject.id]: e.target.value }))
                    }
                    placeholder="New unit title..."
                    className="w-48 rounded-lg border border-stone-300 px-2.5 py-1 text-xs focus:border-indigo-500 focus:outline-none"
                  />
                  <button
                    type="button"
                    disabled={busy || !(unitDrafts[subject.id] || '').trim()}
                    onClick={() => {
                      const title = (unitDrafts[subject.id] || '').trim()
                      setUnitDrafts((p) => ({ ...p, [subject.id]: '' }))
                      runAction(() => api.addUnit(notebook.id, subject.id, title))
                    }}
                    className="rounded-lg border border-stone-300 bg-stone-50 px-2.5 py-1 text-xs font-semibold text-stone-800 hover:bg-stone-100 disabled:opacity-40"
                  >
                    + Unit
                  </button>
                </div>
              </div>

              <div className="mt-4 space-y-4">
                {subject.units.map((unit) => (
                  <div
                    key={unit.id}
                    className="rounded-xl border border-stone-200 bg-stone-50/70 p-4"
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-indigo-100 px-2 py-0.5 text-[11px] font-semibold text-indigo-800">
                          Unit
                        </span>
                        <h5 className="text-sm font-bold text-stone-900">{unit.title}</h5>
                      </div>
                      <div className="flex items-center gap-2">
                        <input
                          type="text"
                          value={topicDrafts[unit.id] || ''}
                          onChange={(e) =>
                            setTopicDrafts((p) => ({ ...p, [unit.id]: e.target.value }))
                          }
                          placeholder="Add topic..."
                          className="w-44 rounded-lg border border-stone-300 bg-white px-2.5 py-1 text-xs focus:border-indigo-500 focus:outline-none"
                        />
                        <button
                          type="button"
                          disabled={busy || !(topicDrafts[unit.id] || '').trim()}
                          onClick={() => {
                            const title = (topicDrafts[unit.id] || '').trim()
                            setTopicDrafts((p) => ({ ...p, [unit.id]: '' }))
                            runAction(() => api.addTopic(notebook.id, unit.id, title))
                          }}
                          className="rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-40"
                        >
                          + Topic
                        </button>
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => runAction(() => api.deleteUnit(notebook.id, unit.id))}
                          className="rounded-lg px-2 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50"
                        >
                          Remove Unit
                        </button>
                      </div>
                    </div>

                    <ul className="mt-3 space-y-2">
                      {unit.topics.map((topic) => (
                        <li
                          key={topic.id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-stone-200 bg-white px-3 py-2"
                        >
                          {renamingTopicId === topic.id ? (
                            <div className="flex flex-1 items-center gap-2">
                              <input
                                type="text"
                                value={renameText}
                                onChange={(e) => setRenameText(e.target.value)}
                                className="w-full rounded border border-indigo-300 px-2 py-1 text-xs focus:outline-none"
                              />
                              <button
                                type="button"
                                onClick={() => {
                                  const t = renameText.trim()
                                  setRenamingTopicId(null)
                                  if (t) runAction(() => api.renameTopic(notebook.id, topic.id, t))
                                }}
                                className="rounded bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white"
                              >
                                Save
                              </button>
                            </div>
                          ) : (
                            <div className="flex items-center gap-2.5">
                              <span
                                className={`h-2 w-2 rounded-full ${
                                  topic.note_status === 'edited'
                                    ? 'bg-indigo-600'
                                    : topic.note_status === 'generated'
                                      ? 'bg-emerald-600'
                                      : 'bg-stone-300'
                                }`}
                              />
                              <span className="text-sm font-medium text-stone-800">
                                {topic.title}
                              </span>
                              <span className="rounded bg-stone-100 px-1.5 py-0.5 text-[10px] font-semibold uppercase text-stone-500">
                                {topic.note_status.replace('_', ' ')}
                              </span>
                            </div>
                          )}

                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() => onOpenTopicNotes(topic.id)}
                              className="rounded-lg bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                            >
                              {topic.note_status === 'not_started'
                                ? 'Generate Notes'
                                : 'Read Notes'}
                            </button>
                            <button
                              type="button"
                              onClick={() => {
                                setRenamingTopicId(topic.id)
                                setRenameText(topic.title)
                              }}
                              className="text-xs font-medium text-stone-500 hover:text-stone-900"
                            >
                              Edit
                            </button>
                            <button
                              type="button"
                              onClick={() =>
                                runAction(() => api.deleteTopic(notebook.id, topic.id))
                              }
                              className="text-xs font-medium text-rose-600 hover:text-rose-700"
                            >
                              Delete
                            </button>
                          </div>
                        </li>
                      ))}
                    </ul>
                  </div>
                ))}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  )
}
