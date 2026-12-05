import { useEffect, useState } from 'react'
import MarkdownRenderer from './components/MarkdownRenderer'
import UploadPanel from './components/UploadPanel'
import { api } from './services/api'
import { extractMarkdownHeadings } from './services/markdownUtils'

export default function App() {
  const [notebooks, setNotebooks] = useState([])
  const [activeNotebookId, setActiveNotebookId] = useState(null)
  const [selectedTopicId, setSelectedTopicId] = useState(null)
  const [ollamaInfo, setOllamaInfo] = useState({
    reachable: false,
    model: 'gemma3:4b',
    models: [],
  })
  const [selectedModel, setSelectedModel] = useState('gemma3:4b')
  const [showUpload, setShowUpload] = useState(false)
  const [newNotebookName, setNewNotebookName] = useState('')
  const [showNewNotebook, setShowNewNotebook] = useState(false)
  const [unitDraft, setUnitDraft] = useState('')
  const [topicDrafts, setTopicDrafts] = useState({})
  const [busyUpload, setBusyUpload] = useState(false)
  const [streamingTopicId, setStreamingTopicId] = useState(null)
  const [streamPreview, setStreamPreview] = useState('')
  const [streamStatus, setStreamStatus] = useState('')
  const [isEditingNotes, setIsEditingNotes] = useState(false)
  const [editDraft, setEditDraft] = useState('')
  const [mkdocsModal, setMkdocsModal] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    async function loadInitial() {
      try {
        const [healthRes, nbList] = await Promise.all([
          api.health(),
          api.listNotebooks(),
        ])
        if (!active) return
        if (healthRes?.ollama) {
          setOllamaInfo(healthRes.ollama)
          if (healthRes.ollama.model) {
            setSelectedModel(healthRes.ollama.model)
          }
        }
        setNotebooks(nbList)
        if (nbList.length > 0) {
          setActiveNotebookId(nbList[0].id)
          const firstTopic = nbList[0].units?.[0]?.topics?.[0]
          if (firstTopic) setSelectedTopicId(firstTopic.id)
        }
      } catch {
        // Backend offline handled cleanly in UI
      }
    }
    loadInitial()
    return () => {
      active = false
    }
  }, [])

  const activeNotebook =
    notebooks.find((n) => n.id === activeNotebookId) || notebooks[0] || null

  const allTopics = []
  for (const unit of activeNotebook?.units || []) {
    for (const topic of unit.topics || []) {
      allTopics.push({ unit, topic })
    }
  }

  const activeEntry =
    allTopics.find((item) => item.topic.id === selectedTopicId) || allTopics[0] || null
  const activeTopic = activeEntry?.topic || null

  const displayedMarkdown =
    streamingTopicId && activeTopic && streamingTopicId === activeTopic.id
      ? streamPreview
      : activeTopic?.markdown_notes || ''

  const tocHeadings = extractMarkdownHeadings(displayedMarkdown)

  function replaceNotebookInState(updated) {
    setNotebooks((prev) => {
      const exists = prev.some((n) => n.id === updated.id)
      return exists ? prev.map((n) => (n.id === updated.id ? updated : n)) : [updated, ...prev]
    })
    setActiveNotebookId(updated.id)
    const firstTopic = updated.units?.[0]?.topics?.[0]
    if (firstTopic) {
      setSelectedTopicId((prev) =>
        updated.units.some((u) => u.topics.some((t) => t.id === prev))
          ? prev
          : firstTopic.id,
      )
    }
  }

  async function ensureActiveNotebook() {
    if (activeNotebook) return activeNotebook
    const created = await api.createNotebook({
      name: 'My Study Notebook',
      subject: 'Database Management System',
    })
    setNotebooks((prev) => [created, ...prev])
    setActiveNotebookId(created.id)
    return created
  }

  async function handleCreateNotebook(e) {
    e.preventDefault()
    if (!newNotebookName.trim()) return
    setError('')
    try {
      const created = await api.createNotebook({
        name: newNotebookName.trim(),
        subject: newNotebookName.trim(),
      })
      setNotebooks((prev) => [created, ...prev])
      setActiveNotebookId(created.id)
      setSelectedTopicId(null)
      setNewNotebookName('')
      setShowNewNotebook(false)
      setShowUpload(true)
    } catch (err) {
      setError(err.message || 'Could not create notebook.')
    }
  }

  async function handleUploadFile(file) {
    setBusyUpload(true)
    setError('')
    try {
      const nb = await ensureActiveNotebook()
      const updated = await api.uploadSyllabus(nb.id, file, selectedModel)
      replaceNotebookInState(updated)
      setShowUpload(false)
      if (updated.warning) setError(updated.warning)
    } catch (err) {
      setError(err.message || 'Upload failed.')
    } finally {
      setBusyUpload(false)
    }
  }

  async function handleLoadSample() {
    setBusyUpload(true)
    setError('')
    try {
      const nb = await ensureActiveNotebook()
      const updated = await api.loadSampleSyllabus(nb.id)
      replaceNotebookInState(updated)
      setShowUpload(false)
    } catch (err) {
      setError(err.message || 'Failed to load sample.')
    } finally {
      setBusyUpload(false)
    }
  }

  async function handleManualSyllabus(subject, rawText) {
    setBusyUpload(true)
    setError('')
    try {
      const nb = await ensureActiveNotebook()
      const updated = await api.manualSyllabus(nb.id, { subject, raw_text: rawText })
      replaceNotebookInState(updated)
      setShowUpload(false)
    } catch (err) {
      setError(err.message || 'Failed to parse outline.')
    } finally {
      setBusyUpload(false)
    }
  }

  async function handleStreamNotes(mode = 'easy') {
    if (!activeTopic) return
    setError('')
    setIsEditingNotes(false)
    setStreamingTopicId(activeTopic.id)
    setStreamPreview('')
    setStreamStatus(`Streaming easy notes with ${selectedModel}...`)

    let accumulated = ''
    try {
      await api.streamTopicNotes(activeTopic.id, {
        mode,
        model: selectedModel,
        onEvent: (evt) => {
          if (evt.type === 'token') {
            accumulated += evt.text
            setStreamPreview(accumulated)
          } else if (evt.type === 'info') {
            setStreamStatus(evt.text)
          } else if (evt.type === 'done') {
            const finalMd = evt.markdown || accumulated
            setNotebooks((prev) =>
              prev.map((nb) =>
                nb.id !== activeNotebook.id
                  ? nb
                  : {
                      ...nb,
                      units: nb.units.map((u) => ({
                        ...u,
                        topics: u.topics.map((t) =>
                          t.id === activeTopic.id
                            ? {
                                ...t,
                                markdown_notes: finalMd,
                                model_used: evt.model || selectedModel,
                              }
                            : t,
                        ),
                      })),
                    },
              ),
            )
            setStreamStatus(`Generated with ${evt.model || selectedModel}`)
          }
        },
      })
    } catch (err) {
      setError(err.message || 'Streaming failed.')
      try {
        const refreshed = await api.listNotebooks()
        setNotebooks(refreshed)
      } catch {
        // ignore refresh failure
      }
    } finally {
      setStreamingTopicId(null)
    }
  }

  async function handleSaveEditedNotes() {
    if (!activeTopic) return
    try {
      const updated = await api.saveTopicNotes(activeTopic.id, editDraft)
      setNotebooks((prev) =>
        prev.map((nb) =>
          nb.id !== activeNotebook.id
            ? nb
            : {
                ...nb,
                units: nb.units.map((u) => ({
                  ...u,
                  topics: u.topics.map((t) =>
                    t.id === activeTopic.id
                      ? { ...t, markdown_notes: updated.markdown_notes }
                      : t,
                  ),
                })),
              },
        ),
      )
      setIsEditingNotes(false)
      setStreamStatus('Saved your edits.')
    } catch (err) {
      setError(err.message || 'Failed to save edits.')
    }
  }

  async function handleExportMkdocs() {
    if (!activeNotebook) return
    try {
      const data = await api.exportMkdocs(activeNotebook.id)
      setMkdocsModal(data)
    } catch (err) {
      setError(err.message || 'Could not export MkDocs.')
    }
  }

  function handleDownloadTopicMd() {
    if (!activeTopic || !displayedMarkdown) return
    const blob = new Blob([`# ${activeTopic.title}\n\n${displayedMarkdown}\n`], {
      type: 'text/markdown;charset=utf-8',
    })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${activeTopic.title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.md`
    a.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      {/* MkDocs Material Top Bar */}
      <header className="sticky top-0 z-40 border-b border-stone-200 bg-indigo-700 text-white shadow-xs">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-2.5 sm:px-6">
          <div className="flex items-center gap-3">
            <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/15 font-bold">
              N
            </span>
            <div>
              <p className="text-sm font-bold tracking-tight">Notebook Docs</p>
              <p className="text-[11px] text-indigo-100">
                Syllabus PDF &amp; Screenshot → Streaming MkDocs Notes
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {notebooks.length > 0 && (
              <select
                value={activeNotebook?.id || ''}
                onChange={(e) => {
                  const nextId = Number(e.target.value)
                  setActiveNotebookId(nextId)
                  const nb = notebooks.find((n) => n.id === nextId)
                  setSelectedTopicId(nb?.units?.[0]?.topics?.[0]?.id ?? null)
                }}
                className="rounded-lg bg-white/15 px-2.5 py-1.5 text-xs font-semibold text-white focus:outline-none"
              >
                {notebooks.map((nb) => (
                  <option key={nb.id} value={nb.id} className="text-stone-900">
                    {nb.name}
                  </option>
                ))}
              </select>
            )}

            <button
              type="button"
              onClick={() => setShowNewNotebook((v) => !v)}
              className="rounded-lg bg-white/15 px-3 py-1.5 text-xs font-semibold hover:bg-white/25"
            >
              + Notebook
            </button>

            <button
              type="button"
              onClick={() => setShowUpload((v) => !v)}
              className="rounded-lg bg-white px-3 py-1.5 text-xs font-semibold text-indigo-700 shadow-xs hover:bg-indigo-50"
            >
              Upload PDF / Screenshot
            </button>

            {activeNotebook && (
              <button
                type="button"
                onClick={handleExportMkdocs}
                className="rounded-lg border border-white/30 px-3 py-1.5 text-xs font-semibold hover:bg-white/15"
              >
                MkDocs Export
              </button>
            )}

            {/* Ollama gemma3:4b status & model picker */}
            <div className="flex items-center gap-1.5 rounded-full bg-stone-900/35 px-2.5 py-1 text-[11px] font-semibold">
              <span
                className={`h-2 w-2 rounded-full ${
                  ollamaInfo.reachable ? 'bg-emerald-400' : 'bg-amber-400'
                }`}
              />
              <span>Ollama:</span>
              {ollamaInfo.models?.length > 0 ? (
                <select
                  value={selectedModel}
                  onChange={(e) => setSelectedModel(e.target.value)}
                  className="bg-transparent font-mono text-[11px] focus:outline-none"
                >
                  {ollamaInfo.models.map((m) => (
                    <option key={m} value={m} className="text-stone-900">
                      {m}
                    </option>
                  ))}
                </select>
              ) : (
                <span className="font-mono">{selectedModel}</span>
              )}
            </div>
          </div>
        </div>

        {showNewNotebook && (
          <form
            onSubmit={handleCreateNotebook}
            className="mx-auto flex max-w-7xl items-center gap-2 border-t border-white/15 px-4 py-2 sm:px-6"
          >
            <input
              type="text"
              value={newNotebookName}
              onChange={(e) => setNewNotebookName(e.target.value)}
              placeholder="New notebook name (e.g., AKTU DBMS Unit 1)..."
              className="w-72 rounded-lg bg-white px-3 py-1.5 text-xs text-stone-900 placeholder:text-stone-400 focus:outline-none"
              autoFocus
            />
            <button
              type="submit"
              className="rounded-lg bg-emerald-500 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-600"
            >
              Create
            </button>
            <button
              type="button"
              onClick={() => setShowNewNotebook(false)}
              className="text-xs text-indigo-100 hover:underline"
            >
              Cancel
            </button>
          </form>
        )}
      </header>

      <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {error && (
          <div className="mb-4 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-semibold text-rose-700">
            {error}
          </div>
        )}

        {mkdocsModal && (
          <div className="mb-6 rounded-2xl border border-indigo-200 bg-white p-5 shadow-sm">
            <div className="flex items-center justify-between border-b border-stone-100 pb-3">
              <div>
                <h2 className="text-sm font-bold text-stone-900">
                  MkDocs Material Export ({Object.keys(mkdocsModal.files || {}).length} docs)
                </h2>
                <p className="text-xs text-stone-500">
                  Ready for `mkdocs serve` or static docs hosting.
                </p>
              </div>
              <button
                type="button"
                onClick={() => setMkdocsModal(null)}
                className="rounded-lg border border-stone-200 px-2.5 py-1 text-xs font-semibold text-stone-600"
              >
                Close
              </button>
            </div>
            <pre className="mt-3 max-h-60 overflow-auto rounded-xl bg-stone-900 p-3 font-mono text-xs text-stone-100">
              {mkdocsModal.mkdocs_yml}
            </pre>
          </div>
        )}

        {(showUpload || !activeNotebook || allTopics.length === 0) && (
          <div className="mb-6">
            <UploadPanel
              activeNotebook={activeNotebook}
              selectedModel={selectedModel}
              busy={busyUpload}
              onUploadFile={handleUploadFile}
              onLoadSample={handleLoadSample}
              onManualSubmit={handleManualSyllabus}
              onClose={allTopics.length > 0 ? () => setShowUpload(false) : null}
            />
          </div>
        )}

        {/* 3-Pane MkDocs Docs Workspace */}
        {activeNotebook && allTopics.length > 0 && (
          <div className="grid gap-6 lg:grid-cols-12">
            {/* Left Sidebar: Units & Topics Navigation */}
            <aside className="rounded-2xl border border-stone-200 bg-white p-4 shadow-2xs lg:col-span-3 lg:h-[calc(100vh-8rem)] lg:overflow-y-auto">
              <div className="border-b border-stone-100 pb-3">
                <p className="text-[11px] font-bold uppercase tracking-wider text-indigo-600">
                  {activeNotebook.subject || activeNotebook.name}
                </p>
                {activeNotebook.source_filename && (
                  <p className="mt-0.5 truncate text-[11px] text-stone-500">
                    {activeNotebook.source_type} • {activeNotebook.source_filename}
                  </p>
                )}
              </div>

              <div className="mt-4 space-y-5">
                {activeNotebook.units.map((unit) => (
                  <div key={unit.id}>
                    <p className="text-xs font-bold text-stone-900">{unit.title}</p>
                    <ul className="mt-2 space-y-1 border-l-2 border-stone-200 pl-2.5">
                      {unit.topics.map((topic) => {
                        const isSelected = activeTopic?.id === topic.id
                        const isStreaming = streamingTopicId === topic.id
                        const hasNotes = Boolean(topic.markdown_notes?.trim())
                        return (
                          <li key={topic.id} className="group flex items-center gap-1">
                            <button
                              type="button"
                              onClick={() => {
                                setSelectedTopicId(topic.id)
                                setIsEditingNotes(false)
                              }}
                              className={`flex flex-1 items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition ${
                                isSelected
                                  ? 'bg-indigo-50 font-semibold text-indigo-700'
                                  : 'text-stone-700 hover:bg-stone-100'
                              }`}
                            >
                              <span className="truncate">{topic.title}</span>
                              <span
                                className={`h-2 w-2 shrink-0 rounded-full ${
                                  isStreaming
                                    ? 'animate-pulse bg-indigo-600'
                                    : hasNotes
                                      ? 'bg-emerald-500'
                                      : 'bg-stone-300'
                                }`}
                              />
                            </button>
                            <button
                              type="button"
                              title="Delete topic"
                              onClick={async () => {
                                const updated = await api.deleteTopic(topic.id)
                                replaceNotebookInState(updated)
                              }}
                              className="hidden rounded px-1.5 py-1 text-[11px] text-rose-500 group-hover:inline-block hover:bg-rose-50"
                            >
                              ×
                            </button>
                          </li>
                        )
                      })}
                    </ul>

                    <div className="mt-2 flex gap-1.5 pl-2.5">
                      <input
                        type="text"
                        value={topicDrafts[unit.id] || ''}
                        onChange={(e) =>
                          setTopicDrafts((p) => ({ ...p, [unit.id]: e.target.value }))
                        }
                        placeholder="+ Add topic..."
                        className="w-full rounded-lg border border-stone-200 px-2 py-1 text-[11px] focus:border-indigo-400 focus:outline-none"
                      />
                      <button
                        type="button"
                        disabled={!(topicDrafts[unit.id] || '').trim()}
                        onClick={async () => {
                          const title = (topicDrafts[unit.id] || '').trim()
                          if (!title) return
                          setTopicDrafts((p) => ({ ...p, [unit.id]: '' }))
                          const updated = await api.addTopic(unit.id, title)
                          replaceNotebookInState(updated)
                        }}
                        className="rounded-lg bg-stone-900 px-2 py-1 text-[11px] font-semibold text-white disabled:opacity-40"
                      >
                        Add
                      </button>
                    </div>
                  </div>
                ))}
              </div>

              <div className="mt-5 flex gap-1.5 border-t border-stone-100 pt-4">
                <input
                  type="text"
                  value={unitDraft}
                  onChange={(e) => setUnitDraft(e.target.value)}
                  placeholder="+ New Unit..."
                  className="w-full rounded-lg border border-stone-200 px-2.5 py-1 text-xs focus:border-indigo-400 focus:outline-none"
                />
                <button
                  type="button"
                  disabled={!unitDraft.trim()}
                  onClick={async () => {
                    const title = unitDraft.trim()
                    if (!title) return
                    setUnitDraft('')
                    const updated = await api.addUnit(activeNotebook.id, title)
                    replaceNotebookInState(updated)
                  }}
                  className="rounded-lg border border-stone-300 px-2.5 py-1 text-xs font-semibold text-stone-700 hover:bg-stone-100 disabled:opacity-40"
                >
                  + Unit
                </button>
              </div>
            </aside>

            {/* Center Docs Reader & Live Streaming Pane */}
            <main className="rounded-2xl border border-stone-200 bg-white p-6 shadow-2xs lg:col-span-6">
              {activeTopic && (
                <>
                  <div className="flex flex-wrap items-start justify-between gap-3 border-b border-stone-100 pb-4">
                    <div>
                      <p className="text-xs font-semibold text-indigo-600">
                        {activeEntry.unit.title}
                      </p>
                      <h1 className="mt-1 text-2xl font-bold tracking-tight text-stone-900">
                        {activeTopic.title}
                      </h1>
                      {(streamStatus || activeTopic.model_used) && (
                        <p className="mt-1 font-mono text-[11px] text-stone-500">
                          {streamStatus || `Generated with ${activeTopic.model_used}`}
                        </p>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        type="button"
                        disabled={Boolean(streamingTopicId)}
                        onClick={() => handleStreamNotes('easy')}
                        className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-indigo-700 disabled:opacity-60"
                      >
                        {streamingTopicId === activeTopic.id
                          ? 'Streaming...'
                          : displayedMarkdown
                            ? 'Regenerate Stream'
                            : 'Stream Easy Notes'}
                      </button>

                      {displayedMarkdown && !streamingTopicId && (
                        <>
                          <button
                            type="button"
                            onClick={() => handleStreamNotes('simpler')}
                            className="rounded-xl border border-stone-200 px-3 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
                          >
                            Simpler
                          </button>
                          <button
                            type="button"
                            onClick={() => handleStreamNotes('examples')}
                            className="rounded-xl border border-stone-200 px-3 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
                          >
                            + Examples
                          </button>
                          <button
                            type="button"
                            onClick={() => {
                              setEditDraft(displayedMarkdown)
                              setIsEditingNotes((v) => !v)
                            }}
                            className="rounded-xl border border-stone-200 px-3 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
                          >
                            {isEditingNotes ? 'Cancel Edit' : 'Edit'}
                          </button>
                          <button
                            type="button"
                            onClick={handleDownloadTopicMd}
                            className="rounded-xl border border-stone-200 px-3 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
                          >
                            .md
                          </button>
                        </>
                      )}
                    </div>
                  </div>

                  {isEditingNotes ? (
                    <div className="mt-5 space-y-3">
                      <textarea
                        rows={16}
                        value={editDraft}
                        onChange={(e) => setEditDraft(e.target.value)}
                        className="w-full rounded-xl border border-indigo-300 bg-stone-50 p-4 font-mono text-xs leading-relaxed text-stone-900 focus:bg-white focus:outline-none"
                      />
                      <button
                        type="button"
                        onClick={handleSaveEditedNotes}
                        className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
                      >
                        Save Markdown Notes
                      </button>
                    </div>
                  ) : displayedMarkdown ? (
                    <div className="mt-5">
                      <MarkdownRenderer content={displayedMarkdown} />
                    </div>
                  ) : (
                    <div className="mt-10 rounded-2xl border border-dashed border-stone-200 bg-stone-50/70 p-8 text-center">
                      <p className="text-sm font-semibold text-stone-800">
                        Ready to stream MkDocs-style notes for {activeTopic.title}
                      </p>
                      <p className="mt-1 text-xs text-stone-500">
                        Click <strong>Stream Easy Notes</strong> above to generate simple,
                        exam-oriented explanations and diagrams live with{' '}
                        <code>{selectedModel}</code>.
                      </p>
                    </div>
                  )}
                </>
              )}
            </main>

            {/* Right Sidebar: MkDocs "On This Page" TOC */}
            <aside className="rounded-2xl border border-stone-200 bg-white p-4 shadow-2xs lg:col-span-3 lg:h-[calc(100vh-8rem)] lg:overflow-y-auto">
              <p className="text-[11px] font-bold uppercase tracking-wider text-stone-500">
                On This Page
              </p>
              {tocHeadings.length === 0 ? (
                <p className="mt-2.5 text-xs text-stone-400">
                  Headings appear here automatically as notes stream.
                </p>
              ) : (
                <ul className="mt-3 space-y-1">
                  {tocHeadings.map((h) => (
                    <li key={h.id}>
                      <a
                        href={`#${h.id}`}
                        className={`block rounded-lg px-2 py-1 text-xs transition hover:bg-indigo-50 hover:text-indigo-700 ${
                          h.level === 3 ? 'pl-5 text-stone-500' : 'font-medium text-stone-700'
                        }`}
                      >
                        {h.title}
                      </a>
                    </li>
                  ))}
                </ul>
              )}
            </aside>
          </div>
        )}
      </div>
    </div>
  )
}
