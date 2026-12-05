import { useEffect, useState } from 'react'
import LandingStudio from './components/LandingStudio'
import NotebookBuilder from './components/NotebookBuilder'
import { api } from './services/api'

export default function App() {
  const [view, setView] = useState('home')
  const [notebooks, setNotebooks] = useState([])
  const [activeNotebookId, setActiveNotebookId] = useState(null)
  const [ollamaInfo, setOllamaInfo] = useState({
    reachable: false,
    model: 'gemma3:4b',
    models: [],
  })
  const [selectedModel, setSelectedModel] = useState('gemma3:4b')
  const [busy, setBusy] = useState(false)
  const [buildingDocs, setBuildingDocs] = useState(false)
  const [busyTopicId, setBusyTopicId] = useState(null)
  const [error, setError] = useState('')

  useEffect(() => {
    let active = true
    async function init() {
      try {
        const [healthRes, list] = await Promise.all([api.health(), api.listNotebooks()])
        if (!active) return
        if (healthRes?.ollama) {
          setOllamaInfo(healthRes.ollama)
          if (healthRes.ollama.model) setSelectedModel(healthRes.ollama.model)
        }
        setNotebooks(list)
        if (list.length > 0) setActiveNotebookId(list[0].id)
      } catch {
        // Backend offline until user starts it in terminal
      }
    }
    init()
    return () => {
      active = false
    }
  }, [])

  const activeNotebook =
    notebooks.find((n) => n.id === activeNotebookId) || notebooks[0] || null

  function syncNotebook(updated) {
    setNotebooks((prev) => {
      const exists = prev.some((n) => n.id === updated.id)
      return exists ? prev.map((n) => (n.id === updated.id ? updated : n)) : [updated, ...prev]
    })
    setActiveNotebookId(updated.id)
  }

  async function handleCreateAndUpload({ semester, subject, file }) {
    setBusy(true)
    setError('')
    try {
      const created = await api.createNotebook({ name: subject, semester, subject })
      const updated = await api.uploadSyllabus(created.id, file, selectedModel)
      syncNotebook(updated)
      setView('builder')
    } catch (err) {
      setError(err.message || 'Upload failed. Check backend terminal.')
    } finally {
      setBusy(false)
    }
  }

  async function handleCreateSample({ semester, subject }) {
    setBusy(true)
    setError('')
    try {
      const created = await api.createNotebook({ name: subject, semester, subject })
      const updated = await api.loadSampleSyllabus(created.id)
      syncNotebook(updated)
      setView('builder')
    } catch (err) {
      setError(err.message || 'Failed to load sample.')
    } finally {
      setBusy(false)
    }
  }

  async function handleCreateManual({ semester, subject, rawText }) {
    setBusy(true)
    setError('')
    try {
      const created = await api.createNotebook({ name: subject, semester, subject })
      const updated = await api.manualSyllabus(created.id, { subject, raw_text: rawText })
      syncNotebook(updated)
      setView('builder')
    } catch (err) {
      setError(err.message || 'Failed to parse text.')
    } finally {
      setBusy(false)
    }
  }

  async function handleDeleteNotebook(id) {
    try {
      await api.deleteNotebook(id)
      setNotebooks((prev) => prev.filter((n) => n.id !== id))
      if (activeNotebookId === id) setActiveNotebookId(null)
    } catch (err) {
      setError(err.message || 'Delete failed.')
    }
  }

  async function handleBuildDocs({ unitId = null, force = false } = {}) {
    if (!activeNotebook) return
    setBuildingDocs(true)
    setError('')
    try {
      const updated = await api.buildDocs(activeNotebook.id, {
        unitId,
        force,
        model: selectedModel,
      })
      syncNotebook(updated)
    } catch (err) {
      setError(err.message || 'Failed to build MkDocs site.')
    } finally {
      setBuildingDocs(false)
    }
  }

  async function handleGenerateSingleTopic(topicId) {
    setBusyTopicId(topicId)
    setError('')
    try {
      const updated = await api.generateTopic(topicId, selectedModel)
      syncNotebook(updated)
    } catch (err) {
      setError(err.message || 'Failed to generate topic.')
    } finally {
      setBusyTopicId(null)
    }
  }

  if (view === 'builder' && activeNotebook) {
    return (
      <NotebookBuilder
        notebook={activeNotebook}
        ollamaInfo={ollamaInfo}
        selectedModel={selectedModel}
        onSelectModel={setSelectedModel}
        buildingDocs={buildingDocs}
        busyTopicId={busyTopicId}
        error={error}
        onBackHome={() => {
          setError('')
          setView('home')
        }}
        onBuildDocs={handleBuildDocs}
        onGenerateSingleTopic={handleGenerateSingleTopic}
        onAddUnit={async (title) => {
          const updated = await api.addUnit(activeNotebook.id, title)
          syncNotebook(updated)
        }}
        onAddTopic={async (unitId, title) => {
          const updated = await api.addTopic(unitId, title)
          syncNotebook(updated)
        }}
        onRenameTopic={async (topicId, title) => {
          const updated = await api.renameTopic(topicId, title)
          syncNotebook(updated)
        }}
        onDeleteTopic={async (topicId) => {
          const updated = await api.deleteTopic(topicId)
          syncNotebook(updated)
        }}
      />
    )
  }

  return (
    <LandingStudio
      notebooks={notebooks}
      ollamaInfo={ollamaInfo}
      selectedModel={selectedModel}
      onSelectModel={setSelectedModel}
      busy={busy}
      error={error}
      onCreateAndUpload={handleCreateAndUpload}
      onCreateSample={handleCreateSample}
      onCreateManual={handleCreateManual}
      onOpenNotebook={(id) => {
        setActiveNotebookId(id)
        setError('')
        setView('builder')
      }}
      onDeleteNotebook={handleDeleteNotebook}
    />
  )
}
