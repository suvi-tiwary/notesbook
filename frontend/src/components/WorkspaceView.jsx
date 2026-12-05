import { useState } from 'react'
import { api } from '../services/api'
import NotesReaderTab from './workspace/NotesReaderTab'
import { PracticeTab, PyqsTab, RevisionTab } from './workspace/StudyToolsTabs'
import SyllabusTab from './workspace/SyllabusTab'

const WORKSPACE_TABS = [
  { id: 'syllabus', label: 'Syllabus & Hierarchy' },
  { id: 'notes', label: 'Study Notes' },
  { id: 'pyqs', label: 'PYQs' },
  { id: 'practice', label: 'Practice' },
  { id: 'revision', label: 'Revision' },
]

export default function WorkspaceView({
  notebook,
  activeTab,
  onTabChange,
  selectedTopicId,
  onSelectTopic,
  onNotebookUpdated,
  onBackToNotebooks,
}) {
  const [localTab, setLocalTab] = useState(activeTab || 'syllabus')
  const [mkdocsModal, setMkdocsModal] = useState(null)
  const tab = activeTab || localTab
  const setTab = onTabChange || setLocalTab

  async function handlePreviewMkdocs() {
    try {
      const manifest = await api.exportMkdocs(notebook.id)
      setMkdocsModal(manifest)
    } catch {
      // ignore if backend offline
    }
  }

  if (!notebook) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-14 text-center sm:px-6">
        <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-10">
          <h2 className="text-lg font-bold text-stone-900">No active notebook selected</h2>
          <p className="mt-1 text-sm text-stone-600">
            Create or choose a notebook from My Notebooks to open its syllabus and study
            notes workspace.
          </p>
          <button
            type="button"
            onClick={onBackToNotebooks}
            className="mt-5 rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            Go to My Notebooks
          </button>
        </div>
      </div>
    )
  }

  function handleTopicUpdated(updatedTopic) {
    const nextSubjects = notebook.subjects.map((subj) => ({
      ...subj,
      units: subj.units.map((unit) => ({
        ...unit,
        topics: unit.topics.map((t) => (t.id === updatedTopic.id ? updatedTopic : t)),
      })),
    }))
    const allTopics = nextSubjects.flatMap((s) => s.units.flatMap((u) => u.topics))
    const generatedTopics = allTopics.filter((t) =>
      ['generated', 'edited'].includes(t.note_status),
    ).length
    onNotebookUpdated({
      ...notebook,
      subjects: nextSubjects,
      stats: {
        ...notebook.stats,
        topics: allTopics.length,
        generated_topics: generatedTopics,
      },
    })
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      {/* Notebook Workspace Header */}
      <div className="mb-6 flex flex-col gap-4 rounded-2xl border border-stone-200 bg-white p-5 shadow-2xs sm:flex-row sm:items-center sm:justify-between">
        <div>
          <div className="flex flex-wrap items-center gap-2 text-xs text-stone-500">
            <button
              type="button"
              onClick={onBackToNotebooks}
              className="font-semibold text-indigo-600 hover:underline"
            >
              My Notebooks
            </button>
            <span>/</span>
            <span>{notebook.track}</span>
          </div>
          <h1 className="mt-1 text-xl font-bold text-stone-900">{notebook.name}</h1>
        </div>

        {/* Workspace Tabs (PRD Section 7) */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="flex flex-wrap items-center gap-1.5 rounded-xl bg-stone-100 p-1">
            {WORKSPACE_TABS.map((item) => {
              const active = tab === item.id
              return (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => setTab(item.id)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                    active
                      ? 'bg-white text-indigo-700 shadow-2xs'
                      : 'text-stone-600 hover:text-stone-900'
                  }`}
                >
                  {item.label}
                </button>
              )
            })}
          </div>
          <button
            type="button"
            onClick={handlePreviewMkdocs}
            className="rounded-xl border border-stone-300 bg-white px-3 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
          >
            MkDocs Export
          </button>
        </div>
      </div>

      {mkdocsModal && (
        <div className="mb-6 rounded-2xl border border-indigo-200 bg-white p-5 shadow-sm">
          <div className="flex items-center justify-between border-b border-stone-100 pb-3">
            <div>
              <h2 className="text-sm font-bold text-stone-900">
                MkDocs Material / Zensical Export Manifest
              </h2>
              <p className="text-xs text-stone-500">
                {Object.keys(mkdocsModal.files || {}).length} Markdown topic files mapped
              </p>
            </div>
            <button
              type="button"
              onClick={() => setMkdocsModal(null)}
              className="rounded-lg border border-stone-200 px-2.5 py-1 text-xs font-semibold text-stone-600 hover:bg-stone-50"
            >
              Close
            </button>
          </div>
          <pre className="mt-3 max-h-60 overflow-auto rounded-xl bg-stone-900 p-3 font-mono text-xs text-stone-100">
            {mkdocsModal.mkdocs_yml}
          </pre>
        </div>
      )}

      {tab === 'syllabus' && (
        <SyllabusTab
          notebook={notebook}
          onNotebookUpdated={onNotebookUpdated}
          onOpenTopicNotes={(topicId) => {
            onSelectTopic(topicId)
            setTab('notes')
          }}
        />
      )}

      {tab === 'notes' && (
        <NotesReaderTab
          notebook={notebook}
          selectedTopicId={selectedTopicId}
          onSelectTopic={onSelectTopic}
          onTopicUpdated={handleTopicUpdated}
        />
      )}

      {tab === 'pyqs' && (
        <PyqsTab
          notebook={notebook}
          selectedTopicId={selectedTopicId}
          onNotebookUpdated={onNotebookUpdated}
        />
      )}

      {tab === 'practice' && (
        <PracticeTab
          notebook={notebook}
          selectedTopicId={selectedTopicId}
          onSelectTopic={onSelectTopic}
          onTopicUpdated={handleTopicUpdated}
        />
      )}

      {tab === 'revision' && (
        <RevisionTab
          notebook={notebook}
          selectedTopicId={selectedTopicId}
          onSelectTopic={onSelectTopic}
          onTopicUpdated={handleTopicUpdated}
        />
      )}
    </div>
  )
}
