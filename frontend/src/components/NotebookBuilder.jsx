import { useState } from 'react'

export default function NotebookBuilder({
  notebook,
  ollamaInfo,
  selectedModel,
  onSelectModel,
  buildingDocs,
  busyTopicId,
  error,
  onBackHome,
  onBuildDocs,
  onGenerateSingleTopic,
  onAddUnit,
  onAddTopic,
  onRenameTopic,
  onDeleteTopic,
}) {
  const [unitDraft, setUnitDraft] = useState('')
  const [topicDrafts, setTopicDrafts] = useState({})
  const [renamingId, setRenamingId] = useState(null)
  const [renameDraft, setRenameDraft] = useState('')
  const [fullScreenOpen, setFullScreenOpen] = useState(false)

  const totalTopics = notebook.stats?.topics || 0
  const generatedTopics = notebook.stats?.generated_topics || 0
  const docsReady = Boolean(notebook.docs_url)

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      {/* Full-Screen MkDocs Viewer Overlay */}
      {fullScreenOpen && docsReady && (
        <div className="fixed inset-0 z-50 flex flex-col bg-stone-950">
          <div className="flex items-center justify-between border-b border-stone-800 bg-stone-900 px-4 py-2 text-white">
            <div className="flex items-center gap-3">
              <span className="rounded-md bg-amber-400/20 px-2 py-0.5 text-xs font-bold text-amber-300">
                {notebook.semester}
              </span>
              <span className="text-sm font-semibold">
                {notebook.subject || notebook.name} — MkDocs Material
              </span>
            </div>
            <div className="flex items-center gap-2">
              <a
                href={notebook.docs_url}
                target="_blank"
                rel="noopener noreferrer"
                className="rounded-lg bg-amber-500 px-3 py-1 text-xs font-bold text-stone-950 hover:bg-amber-400"
              >
                Open in New Tab ↗
              </a>
              <button
                type="button"
                onClick={() => setFullScreenOpen(false)}
                className="rounded-lg bg-white/10 px-3 py-1 text-xs font-semibold text-white hover:bg-white/20"
              >
                Exit Full Screen
              </button>
            </div>
          </div>
          <iframe
            title="Generated MkDocs Site"
            src={notebook.docs_url}
            className="h-full w-full flex-1 border-0 bg-stone-950"
          />
        </div>
      )}

      {/* Clean Stone/White/Indigo Header */}
      <header className="sticky top-0 z-30 border-b border-stone-200 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={onBackHome}
              className="rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-xs font-semibold text-stone-700 hover:bg-stone-50"
            >
              ← Home / Upload
            </button>
            <div className="flex items-center gap-2">
              <span className="rounded-md bg-indigo-50 px-2.5 py-0.5 text-xs font-semibold text-indigo-700">
                {notebook.semester || 'Sem'}
              </span>
              <h1 className="text-sm font-bold text-stone-900 sm:text-base">
                {notebook.subject || notebook.name}
              </h1>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-1.5 rounded-full border border-stone-200 bg-stone-50 px-3 py-1 text-xs font-semibold text-stone-700">
              <span
                className={`h-2 w-2 rounded-full ${
                  ollamaInfo.reachable ? 'bg-emerald-500' : 'bg-amber-500'
                }`}
              />
              <span className="text-stone-500">Model:</span>
              {ollamaInfo.models?.length > 0 ? (
                <select
                  value={selectedModel}
                  onChange={(e) => onSelectModel(e.target.value)}
                  className="bg-transparent font-mono text-xs text-indigo-700 focus:outline-none"
                >
                  {ollamaInfo.models.map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              ) : (
                <span className="font-mono text-indigo-700">{selectedModel}</span>
              )}
            </div>

            {docsReady && (
              <button
                type="button"
                onClick={() => setFullScreenOpen(true)}
                className="rounded-xl bg-amber-500 px-4 py-1.5 text-xs font-bold text-stone-950 shadow-xs hover:bg-amber-400"
              >
                Open Full-Screen Docs ↗
              </button>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-8 sm:px-6">
        {error && (
          <div className="mb-6 rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs font-semibold text-rose-700">
            {error}
          </div>
        )}

        {/* MkDocs Build & Docs Link Banner */}
        <section className="rounded-2xl border border-stone-200 bg-white p-6 shadow-xs">
          <div className="flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <div className="flex flex-wrap items-center gap-2 text-xs font-semibold">
                <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-indigo-700">
                  {notebook.source_type || 'SYLLABUS'} • {notebook.source_filename || 'Uploaded'}
                </span>
                <span className="text-stone-500">
                  {notebook.stats?.units || 0} Units • {totalTopics} Topics ({generatedTopics}/{totalTopics} notes ready)
                </span>
              </div>
              <h2 className="mt-2 text-2xl font-bold text-stone-900">
                {docsReady
                  ? 'MkDocs Material Site Ready'
                  : 'Review Topics & Generate MkDocs Notes'}
              </h2>
              <p className="mt-1 text-xs leading-relaxed text-stone-600">
                Generate one topic at a time, one unit, or all topics using{' '}
                <code>{selectedModel}</code>. Your MkDocs site compiles in-process in under a
                second with an amber/orange Material theme.
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <button
                type="button"
                disabled={buildingDocs || totalTopics === 0}
                onClick={() => onBuildDocs({ force: false })}
                className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:opacity-50"
              >
                {buildingDocs
                  ? `Generating with ${selectedModel}...`
                  : 'Generate All Missing Notes'}
              </button>

              {docsReady && (
                <button
                  type="button"
                  disabled={buildingDocs}
                  onClick={() => onBuildDocs({ force: true })}
                  className="rounded-xl border border-stone-300 bg-white px-4 py-2.5 text-xs font-semibold text-stone-700 hover:bg-stone-50"
                >
                  Rebuild All
                </button>
              )}
            </div>
          </div>

          {docsReady && (
            <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50/70 px-4 py-3">
              <div className="flex items-center gap-3">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 text-xs font-bold text-white">
                  ✓
                </span>
                <div>
                  <p className="text-xs font-bold text-stone-900">
                    MkDocs Documentation Link (Amber / Orange Material Theme)
                  </p>
                  <a
                    href={notebook.docs_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-mono text-xs text-indigo-700 underline underline-offset-4 hover:text-indigo-900"
                  >
                    {window.location.origin}
                    {notebook.docs_url}
                  </a>
                </div>
              </div>

              <div className="flex items-center gap-2">
                <button
                  type="button"
                  onClick={() => setFullScreenOpen(true)}
                  className="rounded-xl bg-stone-900 px-4 py-2 text-xs font-semibold text-white hover:bg-stone-800"
                >
                  Open Full Screen
                </button>
                <a
                  href={notebook.docs_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="rounded-xl bg-amber-500 px-4 py-2 text-xs font-bold text-stone-950 hover:bg-amber-400"
                >
                  Open Docs Tab ↗
                </a>
              </div>
            </div>
          )}
        </section>

        {/* Editable Units & Topics */}
        <section className="mt-8 space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <h3 className="text-xs font-bold uppercase tracking-wider text-stone-500">
              Extracted Units &amp; Topics
            </h3>
            <div className="flex items-center gap-2">
              <input
                type="text"
                value={unitDraft}
                onChange={(e) => setUnitDraft(e.target.value)}
                placeholder="+ Add another unit..."
                className="w-56 rounded-xl border border-stone-300 bg-white px-3 py-1.5 text-xs text-stone-900 placeholder:text-stone-400 focus:border-indigo-500 focus:outline-none"
              />
              <button
                type="button"
                disabled={!unitDraft.trim()}
                onClick={() => {
                  const title = unitDraft.trim()
                  if (!title) return
                  setUnitDraft('')
                  onAddUnit(title)
                }}
                className="rounded-xl border border-stone-300 bg-white px-3 py-1.5 text-xs font-semibold text-stone-800 hover:bg-stone-100 disabled:opacity-40"
              >
                + Unit
              </button>
            </div>
          </div>

          {notebook.units.map((unit) => (
            <div
              key={unit.id}
              className="rounded-2xl border border-stone-200 bg-white p-5 shadow-2xs"
            >
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-stone-100 pb-3">
                <div className="flex items-center gap-2.5">
                  <h4 className="text-base font-bold text-stone-900">{unit.title}</h4>
                  <button
                    type="button"
                    disabled={buildingDocs}
                    onClick={() => onBuildDocs({ unitId: unit.id, force: false })}
                    className="rounded-lg bg-indigo-50 px-2.5 py-1 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-40"
                  >
                    Generate Unit
                  </button>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="text"
                    value={topicDrafts[unit.id] || ''}
                    onChange={(e) =>
                      setTopicDrafts((p) => ({ ...p, [unit.id]: e.target.value }))
                    }
                    placeholder="Add topic..."
                    className="w-48 rounded-lg border border-stone-300 bg-stone-50 px-2.5 py-1 text-xs text-stone-900 placeholder:text-stone-400 focus:border-indigo-500 focus:bg-white focus:outline-none"
                  />
                  <button
                    type="button"
                    disabled={!(topicDrafts[unit.id] || '').trim()}
                    onClick={() => {
                      const title = (topicDrafts[unit.id] || '').trim()
                      if (!title) return
                      setTopicDrafts((p) => ({ ...p, [unit.id]: '' }))
                      onAddTopic(unit.id, title)
                    }}
                    className="rounded-lg bg-indigo-600 px-3 py-1 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-40"
                  >
                    + Topic
                  </button>
                </div>
              </div>

              <ul className="mt-4 space-y-2">
                {unit.topics.map((topic) => {
                  const hasNotes = Boolean(topic.markdown_notes?.trim())
                  const isBusy = busyTopicId === topic.id

                  return (
                    <li
                      key={topic.id}
                      className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-stone-200 bg-stone-50/70 px-4 py-2.5"
                    >
                      {renamingId === topic.id ? (
                        <div className="flex flex-1 items-center gap-2">
                          <input
                            type="text"
                            value={renameDraft}
                            onChange={(e) => setRenameDraft(e.target.value)}
                            className="w-full rounded-lg border border-indigo-400 bg-white px-2.5 py-1 text-xs text-stone-900 focus:outline-none"
                          />
                          <button
                            type="button"
                            onClick={() => {
                              const next = renameDraft.trim()
                              setRenamingId(null)
                              if (next) onRenameTopic(topic.id, next)
                            }}
                            className="rounded-lg bg-indigo-600 px-3 py-1 text-xs font-semibold text-white"
                          >
                            Save
                          </button>
                        </div>
                      ) : (
                        <div className="min-w-0 flex-1">
                          <div className="flex flex-wrap items-center gap-2.5">
                            <span
                              className={`h-2 w-2 shrink-0 rounded-full ${
                                hasNotes ? 'bg-emerald-500' : 'bg-stone-300'
                              }`}
                            />
                            <span className="text-sm font-semibold text-stone-900">
                              {topic.title}
                            </span>
                            {hasNotes && (
                              <span className="rounded bg-emerald-100 px-2 py-0.5 text-[10px] font-bold text-emerald-800">
                                Docs Ready
                              </span>
                            )}
                          </div>
                          {topic.subtopics?.length > 0 && (
                            <div className="mt-1.5 flex flex-wrap gap-1.5 pl-4">
                              {topic.subtopics.map((sub) => (
                                <span
                                  key={sub}
                                  className="rounded-md border border-stone-200 bg-white px-2 py-0.5 text-[11px] text-stone-600"
                                >
                                  {sub}
                                </span>
                              ))}
                            </div>
                          )}
                        </div>
                      )}

                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          disabled={isBusy || buildingDocs}
                          onClick={() => onGenerateSingleTopic(topic.id)}
                          className="rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-40"
                        >
                          {isBusy ? 'Generating...' : hasNotes ? 'Regenerate' : 'Generate'}
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setRenamingId(topic.id)
                            setRenameDraft(topic.title)
                          }}
                          className="text-xs font-medium text-stone-500 hover:text-stone-900"
                        >
                          Edit
                        </button>
                        <button
                          type="button"
                          onClick={() => onDeleteTopic(topic.id)}
                          className="text-xs font-medium text-rose-600 hover:text-rose-700"
                        >
                          Delete
                        </button>
                      </div>
                    </li>
                  )
                })}
              </ul>
            </div>
          ))}
        </section>
      </main>
    </div>
  )
}
