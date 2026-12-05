import { useState } from 'react'
import { TRACK_OPTIONS } from '../data/prdContent'

export default function DashboardView({
  mode,
  notebooks,
  activities,
  onCreateNotebook,
  onOpenNotebook,
  onRenameNotebook,
  onDeleteNotebook,
}) {
  const [name, setName] = useState('')
  const [subject, setSubject] = useState('')
  const [track, setTrack] = useState(TRACK_OPTIONS[0])
  const [error, setError] = useState('')
  const [creating, setCreating] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [editName, setEditName] = useState('')

  const totalTopics = notebooks.reduce((acc, nb) => acc + (nb.stats?.topics || 0), 0)
  const generatedTopics = notebooks.reduce(
    (acc, nb) => acc + (nb.stats?.generated_topics || 0),
    0,
  )
  const totalPyqs = notebooks.reduce((acc, nb) => acc + (nb.stats?.pyqs || 0), 0)

  async function handleSubmit(e) {
    e.preventDefault()
    if (!name.trim()) {
      setError('Enter a notebook name.')
      return
    }
    setError('')
    setCreating(true)
    try {
      await onCreateNotebook({
        name: name.trim(),
        track,
        initial_subject: subject.trim(),
      })
      setName('')
      setSubject('')
    } catch (err) {
      setError(err.message || 'Failed to create notebook')
    } finally {
      setCreating(false)
    }
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
      {mode === 'dashboard' && (
        <div className="mb-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {[
            { label: 'Notebooks', value: notebooks.length, accent: 'text-indigo-600' },
            { label: 'Extracted Topics', value: totalTopics, accent: 'text-stone-900' },
            { label: 'Generated Notes', value: generatedTopics, accent: 'text-emerald-600' },
            { label: 'Uploaded PYQs', value: totalPyqs, accent: 'text-amber-600' },
          ].map((stat) => (
            <div
              key={stat.label}
              className="rounded-2xl border border-stone-200 bg-white p-5 shadow-2xs"
            >
              <p className="text-xs font-semibold uppercase tracking-wider text-stone-500">
                {stat.label}
              </p>
              <p className={`mt-2 text-3xl font-bold ${stat.accent}`}>{stat.value}</p>
            </div>
          ))}
        </div>
      )}

      {mode === 'activity' ? (
        <div className="rounded-2xl border border-stone-200 bg-white p-6">
          <h1 className="text-xl font-bold text-stone-900">Recent Activity</h1>
          <p className="mt-1 text-sm text-stone-500">
            Latest syllabus uploads, note generations, edits, and PYQ extractions.
          </p>
          {activities.length === 0 ? (
            <p className="mt-6 rounded-xl border border-dashed border-stone-200 p-6 text-center text-sm text-stone-500">
              No activity recorded yet. Create a notebook and upload a syllabus to begin.
            </p>
          ) : (
            <ul className="mt-4 divide-y divide-stone-100">
              {activities.map((item) => (
                <li key={item.id} className="flex items-center justify-between gap-4 py-3">
                  <div>
                    <span className="rounded bg-stone-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-stone-700">
                      {item.action}
                    </span>
                    <p className="mt-1 text-sm text-stone-800">{item.detail}</p>
                  </div>
                  <span className="shrink-0 text-xs text-stone-400">
                    {item.created_at ? new Date(item.created_at).toLocaleString() : ''}
                  </span>
                </li>
              ))}
            </ul>
          )}
        </div>
      ) : (
        <div className="grid gap-6 lg:grid-cols-12">
          {/* Create Notebook Card */}
          <form
            onSubmit={handleSubmit}
            className="h-fit rounded-2xl border border-stone-200 bg-white p-6 shadow-2xs lg:col-span-4"
          >
            <h2 className="text-lg font-bold text-stone-900">Create Notebook</h2>
            <p className="mt-1 text-xs text-stone-500">
              Organize subjects by semester, university, or target exam.
            </p>

            <div className="mt-4 space-y-3.5">
              <div>
                <label className="block text-xs font-semibold text-stone-700">
                  Notebook Name
                </label>
                <input
                  type="text"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g., AKTU Semester Preparation"
                  className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-stone-700">
                  Initial Subject (Optional)
                </label>
                <input
                  type="text"
                  value={subject}
                  onChange={(e) => setSubject(e.target.value)}
                  placeholder="e.g., Database Management System"
                  className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-stone-700">
                  Target Track
                </label>
                <select
                  value={track}
                  onChange={(e) => setTrack(e.target.value)}
                  className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                >
                  {TRACK_OPTIONS.map((t) => (
                    <option key={t} value={t}>
                      {t}
                    </option>
                  ))}
                </select>
              </div>

              {error && (
                <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
                  {error}
                </p>
              )}

              <button
                type="submit"
                disabled={creating}
                className="w-full rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-60"
              >
                {creating ? 'Creating...' : '+ Create Notebook'}
              </button>
            </div>
          </form>

          {/* Notebooks Grid */}
          <div className="lg:col-span-8">
            <div className="flex items-center justify-between">
              <h2 className="text-lg font-bold text-stone-900">My Notebooks</h2>
              <span className="text-xs font-medium text-stone-500">
                {notebooks.length} total
              </span>
            </div>

            {notebooks.length === 0 ? (
              <div className="mt-4 rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
                <p className="text-sm font-semibold text-stone-800">
                  No notebooks yet
                </p>
                <p className="mt-1 text-xs text-stone-500">
                  Create your first notebook on the left to upload a syllabus PDF and generate notes.
                </p>
              </div>
            ) : (
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                {notebooks.map((nb) => {
                  const topicsCount = nb.stats?.topics || 0
                  const doneCount = nb.stats?.generated_topics || 0
                  const pct =
                    topicsCount > 0 ? Math.round((doneCount / topicsCount) * 100) : 0

                  return (
                    <div
                      key={nb.id}
                      className="flex flex-col justify-between rounded-2xl border border-stone-200 bg-white p-5 shadow-2xs transition hover:border-indigo-300"
                    >
                      <div>
                        <div className="flex items-start justify-between gap-2">
                          {editingId === nb.id ? (
                            <div className="flex w-full gap-2">
                              <input
                                type="text"
                                value={editName}
                                onChange={(e) => setEditName(e.target.value)}
                                className="w-full rounded-lg border border-indigo-300 px-2.5 py-1 text-sm focus:outline-none"
                              />
                              <button
                                type="button"
                                onClick={async () => {
                                  if (editName.trim()) {
                                    await onRenameNotebook(nb.id, editName.trim())
                                  }
                                  setEditingId(null)
                                }}
                                className="rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white"
                              >
                                Save
                              </button>
                            </div>
                          ) : (
                            <h3 className="text-base font-bold text-stone-900">{nb.name}</h3>
                          )}
                        </div>
                        <p className="mt-1 text-xs text-stone-500">{nb.track}</p>

                        <div className="mt-4 flex flex-wrap gap-2 text-[11px] font-medium text-stone-600">
                          <span className="rounded-md bg-stone-100 px-2 py-1">
                            {nb.stats?.subjects || 0} Subjects
                          </span>
                          <span className="rounded-md bg-stone-100 px-2 py-1">
                            {nb.stats?.units || 0} Units
                          </span>
                          <span className="rounded-md bg-stone-100 px-2 py-1">
                            {topicsCount} Topics
                          </span>
                          <span className="rounded-md bg-stone-100 px-2 py-1">
                            {nb.stats?.pyqs || 0} PYQs
                          </span>
                        </div>

                        <div className="mt-4">
                          <div className="flex items-center justify-between text-[11px] font-semibold text-stone-600">
                            <span>Note generation progress</span>
                            <span>
                              {doneCount}/{topicsCount} ({pct}%)
                            </span>
                          </div>
                          <div className="mt-1.5 h-2 overflow-hidden rounded-full bg-stone-100">
                            <div
                              className="h-full rounded-full bg-emerald-600 transition-all"
                              style={{ width: `${pct}%` }}
                            />
                          </div>
                        </div>
                      </div>

                      <div className="mt-5 flex items-center justify-between border-t border-stone-100 pt-3">
                        <button
                          type="button"
                          onClick={() => onOpenNotebook(nb.id)}
                          className="rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                        >
                          Open Workspace
                        </button>
                        <div className="flex items-center gap-2">
                          <button
                            type="button"
                            onClick={() => {
                              setEditingId(nb.id)
                              setEditName(nb.name)
                            }}
                            className="text-xs font-medium text-stone-500 hover:text-stone-900"
                          >
                            Rename
                          </button>
                          <button
                            type="button"
                            onClick={() => onDeleteNotebook(nb.id)}
                            className="text-xs font-medium text-rose-600 hover:text-rose-700"
                          >
                            Delete
                          </button>
                        </div>
                      </div>
                    </div>
                  )
                })}
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
