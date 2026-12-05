import { useEffect, useState } from 'react'
import AppHeader from './components/AppHeader'
import DashboardView from './components/DashboardView'
import JourneyWorkspace from './components/JourneyWorkspace'
import ProductOverview from './components/ProductOverview'
import SettingsView from './components/SettingsView'
import TargetUsers from './components/TargetUsers'
import WorkspaceView from './components/WorkspaceView'
import { TRACK_OPTIONS } from './data/prdContent'
import { api } from './services/api'

const LOCAL_STORAGE_KEY = 'notebook_prd_levels_1_3_v1'

function loadLocalNotebooks() {
  try {
    const raw = localStorage.getItem(LOCAL_STORAGE_KEY)
    if (!raw) return []
    const parsed = JSON.parse(raw)
    return Array.isArray(parsed.notebooks) ? parsed.notebooks : []
  } catch {
    return []
  }
}

export default function App() {
  const [currentView, setCurrentView] = useState('overview')
  const [workspaceTab, setWorkspaceTab] = useState('syllabus')
  const [backendOnline, setBackendOnline] = useState(false)
  const [notebooks, setNotebooks] = useState(loadLocalNotebooks)
  const [activeNotebookId, setActiveNotebookId] = useState(null)
  const [selectedTopicId, setSelectedTopicId] = useState(null)
  const [activities, setActivities] = useState([])
  const [draftForm, setDraftForm] = useState({
    name: '',
    subject: '',
    track: TRACK_OPTIONS[0],
  })

  useEffect(() => {
    let active = true
    async function initBackend() {
      try {
        await api.health()
        const [list, acts] = await Promise.all([api.listNotebooks(), api.getActivity()])
        if (!active) return
        setBackendOnline(true)
        setNotebooks(list)
        setActivities(acts)
        setActiveNotebookId((prev) =>
          list.some((n) => n.id === prev) ? prev : (list[0]?.id ?? null),
        )
      } catch {
        if (active) setBackendOnline(false)
      }
    }
    initBackend()
    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!backendOnline) {
      try {
        localStorage.setItem(
          LOCAL_STORAGE_KEY,
          JSON.stringify({ notebooks, activeNotebookId }),
        )
      } catch {
        // ignore storage quota issues
      }
    }
  }, [backendOnline, notebooks, activeNotebookId])

  const activeNotebook =
    notebooks.find((n) => n.id === activeNotebookId) || notebooks[0] || null

  function scrollToJourney() {
    setCurrentView('overview')
    setTimeout(() => {
      document.getElementById('journey')?.scrollIntoView({ behavior: 'smooth' })
    }, 50)
  }

  function handleSelectPersona(group) {
    setDraftForm({
      name: group.presetName,
      subject: group.presetSubject,
      track: group.presetTrack,
    })
    scrollToJourney()
  }

  function handleDraftChange(field, value) {
    setDraftForm((prev) => ({ ...prev, [field]: value }))
  }

  async function handleCreateNotebook({ name, subject, initial_subject, track }) {
    const subj = initial_subject || subject || ''
    if (backendOnline) {
      const created = await api.createNotebook({
        name,
        track,
        initial_subject: subj,
      })
      setNotebooks((prev) => [created, ...prev])
      setActiveNotebookId(created.id)
      const acts = await api.getActivity()
      setActivities(acts)
      setDraftForm((prev) => ({ ...prev, name: '', subject: '' }))
      return created
    }

    const localNb = {
      id: `nb-${Date.now()}`,
      name,
      subject: subj || 'Database Management System',
      track,
      syllabus: null,
      subjects: [],
      pyqs: [],
      stats: { subjects: 0, units: 0, topics: 0, generated_topics: 0, pyqs: 0 },
    }
    setNotebooks((prev) => [localNb, ...prev])
    setActiveNotebookId(localNb.id)
    setDraftForm((prev) => ({ ...prev, name: '', subject: '' }))
    return localNb
  }

  async function handleRenameNotebook(id, nextName) {
    if (backendOnline) {
      const updated = await api.updateNotebook(id, { name: nextName })
      setNotebooks((prev) => prev.map((nb) => (nb.id === id ? updated : nb)))
      return
    }
    setNotebooks((prev) =>
      prev.map((nb) => (nb.id === id ? { ...nb, name: nextName } : nb)),
    )
  }

  async function handleDeleteNotebook(id) {
    if (backendOnline) {
      await api.deleteNotebook(id)
    }
    setNotebooks((prev) => {
      const remaining = prev.filter((nb) => nb.id !== id)
      if (activeNotebookId === id) {
        setActiveNotebookId(remaining[0]?.id ?? null)
      }
      return remaining
    })
  }

  async function handleAttachSyllabus(notebookId, syllabusMeta, rawFile = null) {
    if (backendOnline) {
      const updated = rawFile
        ? await api.uploadSyllabus(notebookId, rawFile)
        : await api.loadSampleSyllabus(notebookId)
      handleNotebookUpdated(updated)
      return
    }
    setNotebooks((prev) =>
      prev.map((nb) => (nb.id === notebookId ? { ...nb, syllabus: syllabusMeta } : nb)),
    )
  }

  function handleRemoveSyllabus(notebookId) {
    setNotebooks((prev) =>
      prev.map((nb) => (nb.id === notebookId ? { ...nb, syllabus: null } : nb)),
    )
  }

  function handleNotebookUpdated(updated) {
    setNotebooks((prev) => prev.map((nb) => (nb.id === updated.id ? updated : nb)))
    if (backendOnline) {
      api.getActivity().then(setActivities).catch(() => {})
    }
  }

  function handleOpenNotebookWorkspace(id) {
    setActiveNotebookId(id)
    setWorkspaceTab('syllabus')
    setCurrentView('workspace')
  }

  async function handleJumpToTopic(notebookId, topicId) {
    setActiveNotebookId(notebookId)
    setSelectedTopicId(topicId)
    setWorkspaceTab('notes')
    setCurrentView('workspace')
  }

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      <AppHeader
        currentView={currentView}
        onNavigate={setCurrentView}
        backendOnline={backendOnline}
        onJumpToTopic={handleJumpToTopic}
      />

      {!backendOnline && currentView !== 'overview' && (
        <div className="border-b border-amber-200 bg-amber-50 px-4 py-2 text-center text-xs font-medium text-amber-900">
          FastAPI backend is offline. Start it with{' '}
          <code className="rounded bg-amber-100 px-1.5 py-0.5 font-mono">
            uvicorn backend.app.main:app --reload
          </code>{' '}
          to persist syllabi, RAG-Titan retrieval, notes generation, and PYQs.
        </div>
      )}

      <main>
        {currentView === 'overview' && (
          <>
            <ProductOverview onStartJourney={scrollToJourney} />
            <TargetUsers
              selectedPresetTrack={draftForm.track}
              onSelectPersona={handleSelectPersona}
            />
            <JourneyWorkspace
              notebooks={notebooks}
              activeNotebook={activeNotebook}
              activeNotebookId={activeNotebook?.id ?? null}
              draftForm={draftForm}
              onDraftChange={handleDraftChange}
              onCreateNotebook={handleCreateNotebook}
              onSelectNotebook={(id) => {
                setActiveNotebookId(id)
              }}
              onRenameNotebook={handleRenameNotebook}
              onDeleteNotebook={handleDeleteNotebook}
              onAttachSyllabus={handleAttachSyllabus}
              onRemoveSyllabus={handleRemoveSyllabus}
            />
            {activeNotebook && (
              <div className="border-t border-stone-200 bg-indigo-50/60 py-6 text-center">
                <button
                  type="button"
                  onClick={() => handleOpenNotebookWorkspace(activeNotebook.id)}
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs hover:bg-indigo-700"
                >
                  Continue to Full Workspace ({activeNotebook.name}) →
                </button>
              </div>
            )}
          </>
        )}

        {(currentView === 'dashboard' ||
          currentView === 'notebooks' ||
          currentView === 'activity') && (
          <DashboardView
            mode={currentView}
            notebooks={notebooks}
            activities={activities}
            onCreateNotebook={handleCreateNotebook}
            onOpenNotebook={handleOpenNotebookWorkspace}
            onRenameNotebook={handleRenameNotebook}
            onDeleteNotebook={handleDeleteNotebook}
          />
        )}

        {currentView === 'workspace' && (
          <WorkspaceView
            notebook={activeNotebook}
            activeTab={workspaceTab}
            onTabChange={setWorkspaceTab}
            selectedTopicId={selectedTopicId}
            onSelectTopic={setSelectedTopicId}
            onNotebookUpdated={handleNotebookUpdated}
            onBackToNotebooks={() => setCurrentView('notebooks')}
          />
        )}

        {currentView === 'settings' && <SettingsView backendOnline={backendOnline} />}
      </main>

      <footer className="border-t border-stone-200 bg-stone-50 py-8">
        <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-3 px-4 text-xs text-stone-500 sm:flex-row sm:items-center sm:px-6">
          <p className="font-medium text-stone-700">
            NOTEBOOK — Build a better way to study, not just another way to generate text.
          </p>
          <p>FastAPI + RAG-Titan + Ollama / Groq + React &amp; Tailwind CSS</p>
        </div>
      </footer>
    </div>
  )
}
