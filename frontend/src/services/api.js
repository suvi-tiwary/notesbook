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

  getLlmSettings: () => request('/settings/llm'),

  updateLlmSettings: (payload) =>
    request('/settings/llm', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  listNotebooks: () => request('/notebooks'),

  createNotebook: (payload) =>
    request('/notebooks', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        name: payload.name,
        semester: payload.semester || 'Sem 5',
        course_info: payload.course_info || '',
        subject: payload.subject || payload.name,
      }),
    }),

  deleteNotebook: (id) => request(`/notebooks/${id}`, { method: 'DELETE' }),

  uploadSyllabus: (notebookId, file, { provider, model } = {}) => {
    const form = new FormData()
    form.append('file', file)
    const params = new URLSearchParams()
    if (provider) params.set('provider', provider)
    if (model) params.set('model', model)
    const q = params.toString()
    return request(`/notebooks/${notebookId}/syllabus/upload${q ? `?${q}` : ''}`, {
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

  uploadMaterial: (notebookId, file, docType = 'reference') => {
    const form = new FormData()
    form.append('file', file)
    return request(
      `/notebooks/${notebookId}/materials/upload?doc_type=${encodeURIComponent(docType)}`,
      { method: 'POST', body: form },
    )
  },

  deleteMaterial: (notebookId, materialId) =>
    request(`/notebooks/${notebookId}/materials/${materialId}`, { method: 'DELETE' }),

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

  generateTopic: (topicId, { provider, model } = {}) => {
    const params = new URLSearchParams()
    if (provider) params.set('provider', provider)
    if (model) params.set('model', model)
    const q = params.toString()
    return request(`/topics/${topicId}/generate${q ? `?${q}` : ''}`, {
      method: 'POST',
    })
  },

  buildDocs: (notebookId, { unitId = null, force = false, provider, model } = {}) => {
    const params = new URLSearchParams()
    if (unitId !== null) params.set('unit_id', String(unitId))
    if (force) params.set('force', 'true')
    if (provider) params.set('provider', provider)
    if (model) params.set('model', model)
    const q = params.toString()
    return request(`/notebooks/${notebookId}/build-docs${q ? `?${q}` : ''}`, {
      method: 'POST',
    })
  },
}
