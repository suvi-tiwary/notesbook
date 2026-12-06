import { useRef, useState } from 'react'

export default function NotebookBuilder({
  notebook,
  ollamaInfo,
  provider,
  onSelectProvider,
  selectedModel,
  onSelectModel,
  buildingDocs,
  busyTopicId,
  error,
  onBackHome,
  onBuildDocs,
  onGenerateSingleTopic,
  onUploadMaterial,
  onDeleteMaterial,
  onAddUnit,
  onAddTopic,
  onRenameTopic,
  onDeleteTopic,
}) {
  const refFileInput = useRef(null)
  const studentFileInput = useRef(null)
  const [unitDraft, setUnitDraft] = useState('')
  const [topicDrafts, setTopicDrafts] = useState({})
  const [renamingId, setRenamingId] = useState(null)
  const [renameDraft, setRenameDraft] = useState('')
  const [debugTopicId, setDebugTopicId] = useState(null)
  const [fullScreenOpen, setFullScreenOpen] = useState(false)

  const totalTopics = notebook.stats?.topics || 0
  const generatedTopics = notebook.stats?.generated_topics || 0
  const docsReady = Boolean(notebook.docs_url)
  const materials = (notebook.materials || []).filter((m) => m.doc_type !== 'syllabus')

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
                  provider === 'groq' || ollamaInfo.reachable ? 'bg-emerald-500' : 'bg-amber-500'
                }`}
              />
              <select
                value={provider}
                onChange={(e) => onSelectProvider(e.target.value)}
                className="bg-transparent text-xs font-bold text-stone-700 focus:outline-none"
              >
                <option value="ollama">Ollama</option>
                <option value="groq">Groq</option>
              </select>
              <span className="text-stone-300">|</span>
              {provider === 'ollama' && ollamaInfo.models?.length > 0 ? (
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
                <span className="font-mono text-indigo-700">
                  {provider === 'groq' ? 'llama-3.3-70b-versatile' : selectedModel}
                </span>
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
                {notebook.course_info && (
                  <span className="rounded-full bg-stone-100 px-2.5 py-0.5 text-stone-700">
                    {notebook.course_info}
                  </span>
                )}
                <span className="text-stone-500">
                  {notebook.stats?.units || 0} Units • {totalTopics} Topics ({generatedTopics}/{totalTopics} notes ready)
                </span>
              </div>
              <h2 className="mt-2 text-2xl font-bold text-stone-900">
                {docsReady
                  ? 'MkDocs Material Site Ready'
                  : 'Review Topics & Generate Enhanced Notes'}
              </h2>
              <p className="mt-1 text-xs leading-relaxed text-stone-600">
                Each topic runs through the adaptive planner, RAG-Titan retrieval, visual
                engine (Mermaid/SVG), and educational quality evaluator before compiling
                MkDocs Material.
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
                  ? `Enhancing (${provider})...`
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

          {/* Optional Reference PDF & Student Notes Upload for RAG-Titan */}
          <div className="mt-5 rounded-xl border border-stone-200 bg-stone-50/70 p-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-xs font-bold text-stone-800">
                  Course Materials (RAG-Titan Grounding &amp; Student Notes Enhancement)
                </p>
                <p className="text-[11px] text-stone-500">
                  Attach reference PDFs or your existing notes to preserve your original
                  content, fill gaps, and verify accuracy.
                </p>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <input
                  ref={refFileInput}
                  type="file"
                  accept=".pdf,.docx,.txt,.png,.jpg,.jpeg"
                  onChange={(e) => {
                    const f = e.target.files?.[0]
                    if (f) onUploadMaterial(f, 'reference')
                    e.target.value = ''
                  }}
                  className="hidden"
                />
                <input
                  ref={studentFileInput}
                  type="file"
                  accept=".pdf,.docx,.txt,.png,.jpg,.jpeg"
                  onChange={(e) => {
                    const f = e.target.files?.[0]
                    if (f) onUploadMaterial(f, 'student_notes')
                    e.target.value = ''
                  }}
                  className="hidden"
                />
                <button
                  type="button"
                  onClick={() => refFileInput.current?.click()}
                  className="rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-xs font-semibold text-stone-700 hover:bg-stone-100"
                >
                  + Reference PDF
                </button>
                <button
                  type="button"
                  onClick={() => studentFileInput.current?.click()}
                  className="rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-100"
                >
                  + Existing Student Notes
                </button>
              </div>
            </div>

            {materials.length > 0 && (
              <div className="mt-3 flex flex-wrap gap-2">
                {materials.map((mat) => (
                  <span
                    key={mat.id}
                    className="inline-flex items-center gap-2 rounded-lg border border-stone-200 bg-white px-2.5 py-1 text-[11px] font-medium text-stone-700"
                  >
                    <span
                      className={`rounded px-1.5 py-0.5 text-[10px] font-bold uppercase ${
                        mat.doc_type === 'student_notes'
                          ? 'bg-indigo-100 text-indigo-800'
                          : 'bg-stone-100 text-stone-700'
                      }`}
                    >
                      {mat.doc_type === 'student_notes' ? 'Student Notes' : 'Reference'}
                    </span>
                    <span>{mat.filename}</span>
                    <button
                      type="button"
                      onClick={() => onDeleteMaterial(mat.id)}
                      className="text-rose-500 hover:text-rose-700"
                    >
                      ×
                    </button>
                  </span>
                ))}
              </div>
            )}
          </div>

          {docsReady && (
            <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-200 bg-amber-50/70 px-4 py-3">
              <div className="flex items-center gap-3">
                <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-emerald-600 text-xs font-bold text-white">
                  ✓
                </span>
                <div>
                  <p className="text-xs font-bold text-stone-900">
                    MkDocs Documentation Link (Mermaid + MathJax + Amber Material Theme)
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

              <ul className="mt-4 space-y-2.5">
                {unit.topics.map((topic) => {
                  const hasNotes = Boolean(topic.markdown_notes?.trim())
                  const isBusy = busyTopicId === topic.id
                  const evalObj = topic.evaluation || {}
                  const planObj = topic.plan || {}
                  const showDebug = debugTopicId === topic.id

                  return (
                    <li
                      key={topic.id}
                      className="rounded-xl border border-stone-200 bg-stone-50/70 px-4 py-3"
                    >
                      <div className="flex flex-wrap items-center justify-between gap-3">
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
                            <div className="flex flex-wrap items-center gap-2">
                              <span
                                className={`h-2 w-2 shrink-0 rounded-full ${
                                  hasNotes ? 'bg-emerald-500' : 'bg-stone-300'
                                }`}
                              />
                              <span className="text-sm font-semibold text-stone-900">
                                {topic.title}
                              </span>
                              {planObj.category && (
                                <span className="rounded bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold uppercase text-indigo-700">
                                  {planObj.category}
                                </span>
                              )}
                              {typeof evalObj.overall_score === 'number' && (
                                <span
                                  className={`rounded px-2 py-0.5 text-[10px] font-bold ${
                                    evalObj.passed
                                      ? 'bg-emerald-100 text-emerald-800'
                                      : 'bg-amber-100 text-amber-800'
                                  }`}
                                >
                                  Score {evalObj.overall_score}/10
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
                          {(planObj.sections || evalObj.overall_score !== undefined) && (
                            <button
                              type="button"
                              onClick={() =>
                                setDebugTopicId(showDebug ? null : topic.id)
                              }
                              className="rounded-lg border border-stone-300 bg-white px-2.5 py-1 text-[11px] font-semibold text-stone-600 hover:bg-stone-100"
                            >
                              {showDebug ? 'Hide Debug' : 'Plan & Eval'}
                            </button>
                          )}
                          <button
                            type="button"
                            disabled={isBusy || buildingDocs}
                            onClick={() => onGenerateSingleTopic(topic.id)}
                            className="rounded-lg border border-indigo-200 bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-100 disabled:opacity-40"
                          >
                            {isBusy ? 'Enhancing...' : hasNotes ? 'Regenerate' : 'Generate'}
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
                      </div>

                      {showDebug && (
                        <div className="mt-3 grid gap-3 rounded-xl border border-stone-200 bg-white p-4 text-xs sm:grid-cols-2">
                          <div>
                            <p className="font-bold text-stone-800">
                              Adaptive Plan ({planObj.category || 'conceptual'})
                            </p>
                            {planObj.reasoning && (
                              <p className="mt-1 text-[11px] text-stone-500">
                                {planObj.reasoning}
                              </p>
                            )}
                            <ol className="mt-2 list-decimal space-y-1 pl-4 text-[11px] text-stone-700">
                              {(planObj.sections || []).map((sec, idx) => (
                                <li key={idx}>{sec.heading}</li>
                              ))}
                            </ol>
                          </div>
                          <div>
                            <p className="font-bold text-stone-800">
                              Quality Evaluation ({evalObj.passed ? 'Passed' : 'Needs Attention'})
                            </p>
                            <div className="mt-2 grid grid-cols-2 gap-1.5 text-[11px] text-stone-700">
                              <span>Coverage: {evalObj.syllabus_coverage_score}/10</span>
                              <span>Depth: {evalObj.depth_score}/10</span>
                              <span>Accuracy: {evalObj.technical_correctness_score}/10</span>
                              <span>Continuity: {evalObj.continuity_score}/10</span>
                              <span>Examples: {evalObj.example_relevance_score}/10</span>
                              <span>Diagram: {evalObj.diagram_valid ? 'Valid' : 'Invalid'}</span>
                            </div>
                            {evalObj.missing_topics?.length > 0 && (
                              <p className="mt-2 text-[11px] text-rose-700">
                                Missing: {evalObj.missing_topics.join(', ')}
                              </p>
                            )}
                            {evalObj.critical_errors?.length > 0 && (
                              <p className="mt-1 text-[11px] text-rose-700">
                                Errors: {evalObj.critical_errors.join('; ')}
                              </p>
                            )}
                          </div>
                        </div>
                      )}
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
