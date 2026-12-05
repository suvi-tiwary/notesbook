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
      body: JSON.stringify({
        name: payload.name,
        semester: payload.semester || 'Sem 5',
        subject: payload.subject || payload.name,
      }),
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

  generateTopic: (topicId, model) => {
    const q = model ? `?model=${encodeURIComponent(model)}` : ''
    return request(`/topics/${topicId}/generate${q}`, { method: 'POST' })
  },

  buildDocs: (notebookId, { unitId = null, force = false, model } = {}) => {
    const params = new URLSearchParams()
    if (unitId !== null) params.set('unit_id', String(unitId))
    if (force) params.set('force', 'true')
    if (model) params.set('model', model)
    const q = params.toString()
    return request(`/notebooks/${notebookId}/build-docs${q ? `?${q}` : ''}`, {
      method: 'POST',
    })
  },
}
