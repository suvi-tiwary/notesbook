const API_BASE = '/api'

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options)
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const data = await res.json()
      if (data?.detail) detail = data.detail
    } catch {
      // ignore non-json error
    }
    throw new Error(detail)
  }
  return res.json()
}

export const api = {
  health: (model) =>
    request(model ? `/health?model=${encodeURIComponent(model)}` : '/health'),

  listNotebooks: () => request('/notebooks'),

  createNotebook: (payload) =>
    request('/notebooks', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  deleteNotebook: (id) => request(`/notebooks/${id}`, { method: 'DELETE' }),

  uploadSyllabus: (notebookId, file, model) => {
    const form = new FormData()
    form.append('file', file)
    const q = model ? `?model=${encodeURIComponent(model)}` : ''
    return request(`/notebooks/${notebookId}/syllabus/upload${q}`, {
      method: 'POST',
      body: form,
    })
  },

  loadSampleSyllabus: (notebookId) =>
    request(`/notebooks/${notebookId}/syllabus/sample`, { method: 'POST' }),

  manualSyllabus: (notebookId, payload) =>
    request(`/notebooks/${notebookId}/syllabus/manual`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  addUnit: (notebookId, title) =>
    request(`/notebooks/${notebookId}/units`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title }),
    }),

  addTopic: (unitId, title) =>
    request(`/units/${unitId}/topics`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title }),
    }),

  renameTopic: (topicId, title) =>
    request(`/topics/${topicId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title }),
    }),

  deleteTopic: (topicId) => request(`/topics/${topicId}`, { method: 'DELETE' }),

  saveTopicNotes: (topicId, markdown_notes) =>
    request(`/topics/${topicId}/notes`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ markdown_notes }),
    }),

  exportMkdocs: (notebookId) => request(`/notebooks/${notebookId}/export/mkdocs`),

  async streamTopicNotes(topicId, { mode = 'easy', model, onEvent }) {
    const params = new URLSearchParams({ mode })
    if (model) params.set('model', model)
    const res = await fetch(`${API_BASE}/topics/${topicId}/stream?${params.toString()}`, {
      method: 'POST',
    })
    if (!res.ok || !res.body) {
      throw new Error(`Streaming failed (${res.status})`)
    }

    const reader = res.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n\n')
      buffer = lines.pop() || ''

      for (const block of lines) {
        for (const line of block.split('\n')) {
          if (!line.startsWith('data: ')) continue
          try {
            const payload = JSON.parse(line.slice(6))
            onEvent(payload)
          } catch {
            // ignore malformed sse chunk
          }
        }
      }
    }
  },
}
