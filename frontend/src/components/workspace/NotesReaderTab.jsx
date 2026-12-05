import { useState } from 'react'
import { api } from '../../services/api'
import MarkdownRenderer from '../MarkdownRenderer'

export default function NotesReaderTab({
  notebook,
  selectedTopicId,
  onSelectTopic,
  onTopicUpdated,
}) {
  const [generating, setGenerating] = useState(false)
  const [busySectionKey, setBusySectionKey] = useState(null)
  const [editingKey, setEditingKey] = useState(null)
  const [editDraft, setEditDraft] = useState('')
  const [statusNote, setStatusNote] = useState('')
  const [error, setError] = useState('')

  // Flatten topics with parent context
  const allEntries = []
  for (const subj of notebook.subjects || []) {
    for (const unit of subj.units || []) {
      for (const topic of unit.topics || []) {
        allEntries.push({ subject: subj, unit, topic })
      }
    }
  }

  const activeEntry =
    allEntries.find((e) => e.topic.id === selectedTopicId) || allEntries[0] || null
  const activeTopic = activeEntry?.topic || null

  const relatedTopics = activeEntry
    ? activeEntry.unit.topics.filter((t) => t.id !== activeTopic.id)
    : []

  async function handleGenerateAll() {
    if (!activeTopic) return
    setGenerating(true)
    setError('')
    setStatusNote('')
    try {
      const res = await api.generateNotes(notebook.id, activeTopic.id)
      onTopicUpdated(res.topic)
      if (res.provider_note) {
        setStatusNote(
          `Generated with RAG-Titan grounded template (${res.provider_note}).`,
        )
      } else {
        setStatusNote(`Generated via ${res.topic.generation_mode}.`)
      }
    } catch (err) {
      setError(err.message || 'Failed to generate notes.')
    } finally {
      setGenerating(false)
    }
  }

  async function handleSaveSection(sectionKey) {
    if (!activeTopic) return
    setBusySectionKey(sectionKey)
    setError('')
    try {
      const nextSections = activeTopic.sections.map((sec) =>
        sec.key === sectionKey
          ? { ...sec, content: editDraft, user_edited: true }
          : sec,
      )
      const res = await api.saveNotes(notebook.id, activeTopic.id, nextSections)
      onTopicUpdated(res.topic)
      setEditingKey(null)
      setStatusNote('Personal edits saved. This section will be preserved on future topic regeneration.')
    } catch (err) {
      setError(err.message || 'Failed to save section.')
    } finally {
      setBusySectionKey(null)
    }
  }

  async function handleRegenerateSection(sectionKey, action) {
    if (!activeTopic) return
    setBusySectionKey(sectionKey)
    setError('')
    setStatusNote('')
    try {
      const res = await api.regenerateSection(
        notebook.id,
        activeTopic.id,
        sectionKey,
        action,
      )
      onTopicUpdated(res.topic)
      setStatusNote(`Updated section using "${action.replace('_', ' ')}".`)
    } catch (err) {
      setError(err.message || 'Failed to regenerate section.')
    } finally {
      setBusySectionKey(null)
    }
  }

  function handleDownloadMarkdown() {
    if (!activeTopic?.markdown_content) return
    const blob = new Blob([activeTopic.markdown_content], {
      type: 'text/markdown;charset=utf-8',
    })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = `${activeTopic.title.toLowerCase().replace(/[^a-z0-9]+/g, '-')}.md`
    a.click()
    URL.revokeObjectURL(url)
  }

  if (!activeTopic) {
    return (
      <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center text-sm text-stone-500">
        No topics found yet. Upload a syllabus or add topics in the Syllabus tab first.
      </div>
    )
  }

  const sections = activeTopic.sections || []
  const toc = activeTopic.toc || []

  return (
    <div className="grid gap-6 lg:grid-cols-12">
      {/* Left Sidebar: Subject -> Unit -> Topic Navigation */}
      <aside className="rounded-2xl border border-stone-200 bg-white p-4 shadow-2xs lg:col-span-3 lg:h-[calc(100vh-11rem)] lg:overflow-y-auto">
        <p className="text-[11px] font-bold uppercase tracking-wider text-stone-500">
          Syllabus Tree
        </p>
        <div className="mt-3 space-y-4">
          {notebook.subjects.map((subj) => (
            <div key={subj.id}>
              <p className="text-xs font-bold text-stone-900">{subj.title}</p>
              <div className="mt-2 space-y-3 border-l border-stone-200 pl-3">
                {subj.units.map((unit) => (
                  <div key={unit.id}>
                    <p className="text-[11px] font-semibold text-stone-500">
                      {unit.title}
                    </p>
                    <ul className="mt-1 space-y-1">
                      {unit.topics.map((topic) => {
                        const isSelected = topic.id === activeTopic.id
                        return (
                          <li key={topic.id}>
                            <button
                              type="button"
                              onClick={() => onSelectTopic(topic.id)}
                              className={`flex w-full items-center justify-between gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs transition ${
                                isSelected
                                  ? 'bg-indigo-50 font-semibold text-indigo-800'
                                  : 'text-stone-700 hover:bg-stone-100'
                              }`}
                            >
                              <span className="truncate">{topic.title}</span>
                              <span
                                className={`h-1.5 w-1.5 shrink-0 rounded-full ${
                                  topic.note_status === 'edited'
                                    ? 'bg-indigo-600'
                                    : topic.note_status === 'generated'
                                      ? 'bg-emerald-600'
                                      : 'bg-stone-300'
                                }`}
                              />
                            </button>
                          </li>
                        )
                      })}
                    </ul>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      </aside>

      {/* Main Content: Textbook Reading & Section Editor */}
      <div className="space-y-4 lg:col-span-6">
        <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-2xs">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-xs font-semibold text-indigo-600">
                {activeEntry.subject.title} • {activeEntry.unit.title}
              </p>
              <h2 className="mt-1 text-2xl font-bold tracking-tight text-stone-900">
                {activeTopic.title}
              </h2>
              {activeTopic.generation_mode && (
                <p className="mt-1 font-mono text-[11px] text-stone-500">
                  Source: RAG-Titan + {activeTopic.generation_mode}
                </p>
              )}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={generating}
                onClick={handleGenerateAll}
                className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white shadow-xs hover:bg-indigo-700 disabled:opacity-60"
              >
                {generating
                  ? 'Generating...'
                  : sections.length > 0
                    ? 'Regenerate Unedited'
                    : 'Generate Topic Notes'}
              </button>
              {activeTopic.markdown_content && (
                <button
                  type="button"
                  onClick={handleDownloadMarkdown}
                  className="rounded-xl border border-stone-300 bg-white px-3 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
                >
                  Export .md
                </button>
              )}
            </div>
          </div>

          {statusNote && (
            <p className="mt-4 rounded-xl border border-indigo-200 bg-indigo-50/70 px-3.5 py-2 text-xs font-medium text-indigo-900">
              {statusNote}
            </p>
          )}
          {error && (
            <p className="mt-4 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-medium text-rose-700">
              {error}
            </p>
          )}
        </div>

        {sections.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-10 text-center">
            <h3 className="text-base font-bold text-stone-900">
              Ready to build your digital textbook page
            </h3>
            <p className="mx-auto mt-1 max-w-md text-xs leading-relaxed text-stone-600">
              Click <strong>Generate Topic Notes</strong> above to retrieve context via
              RAG-Titan and generate all 12 exam-oriented sections (definitions, examples,
              Mermaid diagrams, exam points, FAQs, and quick revision).
            </p>
          </div>
        ) : (
          <div className="space-y-4">
            {sections.map((sec, index) => {
              const isEditing = editingKey === sec.key
              const isBusy = busySectionKey === sec.key

              return (
                <article
                  key={sec.key}
                  id={`sec-${sec.key}`}
                  className="scroll-mt-24 rounded-2xl border border-stone-200 bg-white p-6 shadow-2xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-100 pb-3">
                    <div className="flex items-center gap-2">
                      <span className="font-mono text-xs font-bold text-indigo-600">
                        {String(index + 1).padStart(2, '0')}
                      </span>
                      <h3 className="text-base font-bold text-stone-900">{sec.title}</h3>
                      {sec.user_edited && (
                        <span className="rounded-full bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-700">
                          User Edited
                        </span>
                      )}
                    </div>

                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => {
                          setEditingKey(sec.key)
                          setEditDraft(sec.content)
                        }}
                        className="rounded-lg border border-stone-200 px-2 py-1 text-[11px] font-semibold text-stone-700 hover:bg-stone-100"
                      >
                        Edit
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => handleRegenerateSection(sec.key, 'simpler')}
                        className="rounded-lg border border-stone-200 px-2 py-1 text-[11px] font-medium text-stone-600 hover:bg-stone-100"
                      >
                        Simpler
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() => handleRegenerateSection(sec.key, 'more_examples')}
                        className="rounded-lg border border-stone-200 px-2 py-1 text-[11px] font-medium text-stone-600 hover:bg-stone-100"
                      >
                        + Example
                      </button>
                      <button
                        type="button"
                        disabled={isBusy}
                        onClick={() =>
                          handleRegenerateSection(
                            sec.key,
                            sec.key === 'diagrams' ? 'regenerate_diagram' : 'expand',
                          )
                        }
                        className="rounded-lg border border-stone-200 px-2 py-1 text-[11px] font-medium text-stone-600 hover:bg-stone-100"
                      >
                        {sec.key === 'diagrams' ? 'New Diagram' : 'Expand'}
                      </button>
                    </div>
                  </div>

                  {isEditing ? (
                    <div className="mt-4 space-y-3">
                      <textarea
                        rows={7}
                        value={editDraft}
                        onChange={(e) => setEditDraft(e.target.value)}
                        className="w-full rounded-xl border border-indigo-300 bg-stone-50 p-3 font-mono text-xs leading-relaxed text-stone-900 focus:bg-white focus:outline-none"
                      />
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          disabled={isBusy}
                          onClick={() => handleSaveSection(sec.key)}
                          className="rounded-lg bg-indigo-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                        >
                          Save Section
                        </button>
                        <button
                          type="button"
                          onClick={() => setEditingKey(null)}
                          className="rounded-lg border border-stone-300 px-3 py-1.5 text-xs font-semibold text-stone-700"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  ) : (
                    <div className="mt-3">
                      <MarkdownRenderer content={sec.content} />
                    </div>
                  )}
                </article>
              )
            })}
          </div>
        )}
      </div>

      {/* Right Sidebar: Table of Contents, AI Assistance, Related Topics */}
      <aside className="space-y-4 lg:col-span-3 lg:h-[calc(100vh-11rem)] lg:overflow-y-auto">
        <div className="rounded-2xl border border-stone-200 bg-white p-4 shadow-2xs">
          <p className="text-[11px] font-bold uppercase tracking-wider text-stone-500">
            Table of Contents
          </p>
          {toc.length === 0 ? (
            <p className="mt-2 text-xs text-stone-400">
              Generate notes to populate section navigation.
            </p>
          ) : (
            <ul className="mt-2.5 space-y-1">
              {toc.map((item) => (
                <li key={item.id}>
                  <a
                    href={`#sec-${item.id}`}
                    className="flex items-center justify-between rounded-lg px-2 py-1 text-xs text-stone-700 hover:bg-stone-100 hover:text-indigo-700"
                  >
                    <span className="truncate">
                      {item.number}. {item.title}
                    </span>
                    {item.user_edited && (
                      <span className="ml-1 h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-600" />
                    )}
                  </a>
                </li>
              ))}
            </ul>
          )}
        </div>

        {sections.length > 0 && (
          <div className="rounded-2xl border border-stone-200 bg-white p-4 shadow-2xs">
            <p className="text-[11px] font-bold uppercase tracking-wider text-stone-500">
              AI Assistance
            </p>
            <div className="mt-2.5 space-y-2">
              <button
                type="button"
                onClick={() => handleRegenerateSection('detailed_explanation', 'simpler')}
                className="w-full rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-left text-xs font-semibold text-stone-800 hover:bg-indigo-50"
              >
                Explain detailed section simpler
              </button>
              <button
                type="button"
                onClick={() =>
                  handleRegenerateSection('step_by_step_examples', 'more_examples')
                }
                className="w-full rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-left text-xs font-semibold text-stone-800 hover:bg-indigo-50"
              >
                Add another worked example
              </button>
              <button
                type="button"
                onClick={() => handleRegenerateSection('diagrams', 'regenerate_diagram')}
                className="w-full rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-left text-xs font-semibold text-stone-800 hover:bg-indigo-50"
              >
                Regenerate Mermaid diagram
              </button>
            </div>
          </div>
        )}

        <div className="rounded-2xl border border-stone-200 bg-white p-4 shadow-2xs">
          <p className="text-[11px] font-bold uppercase tracking-wider text-stone-500">
            Related Topics in Unit
          </p>
          {relatedTopics.length === 0 ? (
            <p className="mt-2 text-xs text-stone-400">No sibling topics in this unit.</p>
          ) : (
            <ul className="mt-2 space-y-1">
              {relatedTopics.map((rt) => (
                <li key={rt.id}>
                  <button
                    type="button"
                    onClick={() => onSelectTopic(rt.id)}
                    className="w-full rounded-lg px-2 py-1.5 text-left text-xs font-medium text-stone-700 hover:bg-indigo-50 hover:text-indigo-700"
                  >
                    → {rt.title}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </aside>
    </div>
  )
}
