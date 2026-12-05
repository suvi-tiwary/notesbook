import { useEffect, useState } from 'react'
import { api } from '../services/api'

export default function SettingsView({ backendOnline }) {
  const [loading, setLoading] = useState(backendOnline)
  const [saving, setSaving] = useState(false)
  const [message, setMessage] = useState('')
  const [form, setForm] = useState({
    provider: 'ollama',
    ollama_base_url: 'http://localhost:11434',
    ollama_model: 'llama3.1:8b',
    groq_model: 'llama-3.3-70b-versatile',
    groq_api_key: '',
  })
  const [health, setHealth] = useState(null)
  const [groqConfigured, setGroqConfigured] = useState(false)

  useEffect(() => {
    if (!backendOnline) return
    let active = true
    api
      .getLlmSettings()
      .then((data) => {
        if (!active) return
        setForm({
          provider: data.provider || 'ollama',
          ollama_base_url: data.ollama_base_url || 'http://localhost:11434',
          ollama_model: data.ollama_model || 'llama3.1:8b',
          groq_model: data.groq_model || 'llama-3.3-70b-versatile',
          groq_api_key: '',
        })
        setGroqConfigured(Boolean(data.groq_api_key_configured))
        setHealth(data.health || null)
      })
      .catch(() => {})
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [backendOnline])

  async function handleSave(e) {
    e.preventDefault()
    setSaving(true)
    setMessage('')
    try {
      const updated = await api.updateLlmSettings(form)
      setGroqConfigured(Boolean(updated.groq_api_key_configured))
      setHealth(updated.health || null)
      setForm((prev) => ({ ...prev, groq_api_key: '' }))
      setMessage('Provider configuration saved.')
    } catch (err) {
      setMessage(err.message || 'Failed to save settings.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="mx-auto max-w-4xl px-4 py-8 sm:px-6">
      <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-2xs">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-100 pb-4">
          <div>
            <h1 className="text-xl font-bold text-stone-900">
              AI &amp; LLM Provider Settings
            </h1>
            <p className="mt-1 text-xs text-stone-500">
              Switch between local Ollama and hosted Groq inference. Uses RAG-Titan
              grounded fallback if no external provider is active.
            </p>
          </div>
          {health && (
            <span
              className={`rounded-full px-3 py-1 text-xs font-semibold ${
                health.reachable
                  ? 'bg-emerald-50 text-emerald-700'
                  : 'bg-amber-50 text-amber-800'
              }`}
            >
              {health.provider.toUpperCase()}:{' '}
              {health.reachable ? 'Connected' : 'Fallback Mode (Not Reachable)'}
            </span>
          )}
        </div>

        {loading ? (
          <p className="py-8 text-sm text-stone-500">Loading provider settings...</p>
        ) : (
          <form onSubmit={handleSave} className="mt-6 space-y-5">
            <div>
              <label className="block text-xs font-semibold text-stone-700">
                Active LLM Provider
              </label>
              <div className="mt-2 grid gap-3 sm:grid-cols-2">
                {[
                  {
                    id: 'ollama',
                    title: 'Ollama (Local)',
                    desc: 'Offline-capable local model execution on your machine.',
                  },
                  {
                    id: 'groq',
                    title: 'Groq (Cloud)',
                    desc: 'Fast cloud inference using hosted open-weights models.',
                  },
                ].map((opt) => (
                  <button
                    key={opt.id}
                    type="button"
                    onClick={() => setForm((p) => ({ ...p, provider: opt.id }))}
                    className={`rounded-xl border p-4 text-left transition ${
                      form.provider === opt.id
                        ? 'border-indigo-600 bg-indigo-50/60 ring-2 ring-indigo-600/15'
                        : 'border-stone-200 hover:border-stone-300'
                    }`}
                  >
                    <p className="text-sm font-bold text-stone-900">{opt.title}</p>
                    <p className="mt-1 text-xs text-stone-600">{opt.desc}</p>
                  </button>
                ))}
              </div>
            </div>

            <div className="grid gap-4 sm:grid-cols-2">
              <div>
                <label className="block text-xs font-semibold text-stone-700">
                  Ollama Base URL
                </label>
                <input
                  type="text"
                  value={form.ollama_base_url}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, ollama_base_url: e.target.value }))
                  }
                  className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-stone-700">
                  Ollama Model
                </label>
                <input
                  type="text"
                  value={form.ollama_model}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, ollama_model: e.target.value }))
                  }
                  className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-stone-700">
                  Groq Model
                </label>
                <input
                  type="text"
                  value={form.groq_model}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, groq_model: e.target.value }))
                  }
                  className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="block text-xs font-semibold text-stone-700">
                  Groq API Key{' '}
                  {groqConfigured && (
                    <span className="font-normal text-emerald-700">(Configured)</span>
                  )}
                </label>
                <input
                  type="password"
                  value={form.groq_api_key}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, groq_api_key: e.target.value }))
                  }
                  placeholder={groqConfigured ? 'Leave blank to keep existing key' : 'gsk_...'}
                  className="mt-1 w-full rounded-xl border border-stone-300 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
                />
              </div>
            </div>

            {health?.available_models?.length > 0 && (
              <div className="rounded-xl bg-stone-50 p-3 text-xs text-stone-600">
                <span className="font-semibold text-stone-800">Available models: </span>
                {health.available_models.join(', ')}
              </div>
            )}

            {message && (
              <p className="rounded-xl bg-indigo-50 px-3 py-2 text-xs font-semibold text-indigo-800">
                {message}
              </p>
            )}

            <button
              type="submit"
              disabled={saving || !backendOnline}
              className="rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white transition hover:bg-indigo-700 disabled:opacity-50"
            >
              {saving ? 'Saving...' : 'Save & Test Provider'}
            </button>
          </form>
        )}
      </div>
    </div>
  )
}
