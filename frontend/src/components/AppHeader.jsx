import { useState } from 'react'
import { api } from '../services/api'

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview (1–3)' },
  { id: 'dashboard', label: 'Dashboard' },
  { id: 'notebooks', label: 'My Notebooks' },
  { id: 'workspace', label: 'Workspace' },
  { id: 'activity', label: 'Recent Activity' },
  { id: 'settings', label: 'Settings' },
]

export default function AppHeader({
  currentView,
  onNavigate,
  backendOnline,
  onJumpToTopic,
}) {
  const [query, setQuery] = useState('')
  const [results, setResults] = useState([])
  const [searching, setSearching] = useState(false)
  const [showResults, setShowResults] = useState(false)

  async function handleSearchChange(val) {
    setQuery(val)
    const trimmed = val.trim()
    if (!trimmed || !backendOnline) {
      setResults([])
      setShowResults(false)
      return
    }
    setSearching(true)
    setShowResults(true)
    try {
      const data = await api.search(trimmed)
      setResults(data.results || [])
    } catch {
      setResults([])
    } finally {
      setSearching(false)
    }
  }

  return (
    <header className="sticky top-0 z-40 border-b border-stone-200 bg-white/95 backdrop-blur-md">
      <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <button
          type="button"
          onClick={() => onNavigate('overview')}
          className="flex items-center gap-2.5 text-left"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-xs">
            <svg
              className="h-5 w-5"
              viewBox="0 0 24 24"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
              aria-hidden="true"
            >
              <path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20" />
              <path d="M8 7h8" />
              <path d="M8 11h6" />
            </svg>
          </span>
          <span>
            <span className="block text-sm font-bold tracking-tight text-stone-900">
              NOTEBOOK
            </span>
            <span className="block text-[11px] font-medium text-stone-500">
              AI Digital Textbook
            </span>
          </span>
        </button>

        {/* Main Navigation (PRD Section 7) */}
        <nav className="flex flex-wrap items-center gap-1">
          {NAV_ITEMS.map((item) => {
            const active = currentView === item.id
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onNavigate(item.id)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition sm:text-sm ${
                  active
                    ? 'bg-indigo-50 text-indigo-700'
                    : 'text-stone-600 hover:bg-stone-100 hover:text-stone-900'
                }`}
              >
                {item.label}
              </button>
            )
          })}
        </nav>

        {/* Search + Backend Status */}
        <div className="relative flex items-center gap-3">
          <div className="relative">
            <input
              type="search"
              value={query}
              onChange={(e) => handleSearchChange(e.target.value)}
              onFocus={() => query.trim() && setShowResults(true)}
              onBlur={() => setTimeout(() => setShowResults(false), 180)}
              placeholder="Search topics across notebooks..."
              className="w-48 rounded-xl border border-stone-200 bg-stone-50 px-3 py-1.5 text-xs text-stone-900 placeholder:text-stone-400 focus:border-indigo-500 focus:bg-white focus:outline-none sm:w-60"
            />
            {showResults && (
              <div className="absolute right-0 mt-1.5 w-80 rounded-xl border border-stone-200 bg-white p-2 shadow-lg">
                {searching ? (
                  <p className="px-3 py-2 text-xs text-stone-500">Searching...</p>
                ) : results.length === 0 ? (
                  <p className="px-3 py-2 text-xs text-stone-500">No matching topics found.</p>
                ) : (
                  <ul className="max-h-64 space-y-1 overflow-y-auto">
                    {results.map((r) => (
                      <li key={r.topic_id}>
                        <button
                          type="button"
                          onMouseDown={() => {
                            onJumpToTopic(r.notebook_id, r.topic_id)
                            setShowResults(false)
                            setQuery('')
                          }}
                          className="w-full rounded-lg px-3 py-2 text-left hover:bg-indigo-50"
                        >
                          <p className="text-xs font-semibold text-stone-900">
                            {r.topic_title}
                          </p>
                          <p className="text-[11px] text-stone-500">
                            {r.notebook_name} • {r.unit_title}
                          </p>
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            )}
          </div>

          <span
            title={backendOnline ? 'FastAPI backend connected' : 'Backend offline'}
            className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-[11px] font-semibold ${
              backendOnline
                ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                : 'border-amber-200 bg-amber-50 text-amber-800'
            }`}
          >
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                backendOnline ? 'bg-emerald-600' : 'bg-amber-500'
              }`}
            />
            {backendOnline ? 'API Live' : 'Offline'}
          </span>
        </div>
      </div>
    </header>
  )
}
