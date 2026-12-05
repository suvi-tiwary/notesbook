const API_BASE = '/api'

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, options)
  if (!res.ok) {
    let detail = `Request failed (${res.status})`
    try {
      const data = await res.json()
      if (data?.detail) detail = data.detail
    } catch {
      // ignore non-json error body
    }
    throw new Error(detail)
  }
  return res.json()
}

export const api = {
  health: () => request('/health'),

  // Notebooks
  listNotebooks: () => request('/notebooks'),
  createNotebook: (payload) =>
    request('/notebooks', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  getNotebook: (id) => request(`/notebooks/${id}`),
  updateNotebook: (id, payload) =>
    request(`/notebooks/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  exportMkdocs: (id) => request(`/notebooks/${id}/export/mkdocs`),
  deleteNotebook: (id) =>
    request(`/notebooks/${id}`, {
      method: 'DELETE',
    }),

  // Syllabus
  uploadSyllabus: (notebookId, file, defaultSubject = 'Database Management System') => {
    const form = new FormData()
    form.append('file', file)
    return request(
      `/notebooks/${notebookId}/syllabus/upload?default_subject=${encodeURIComponent(defaultSubject)}`,
      { method: 'POST', body: form },
    )
  },
  loadSampleSyllabus: (notebookId) =>
    request(`/notebooks/${notebookId}/syllabus/sample`, { method: 'POST' }),
  createManualSyllabus: (notebookId, payload) =>
    request(`/notebooks/${notebookId}/syllabus/manual`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  regenerateSyllabus: (notebookId) =>
    request(`/notebooks/${notebookId}/syllabus/regenerate`, { method: 'POST' }),

  // Hierarchy edits
  addSubject: (notebookId, title) =>
    request(`/notebooks/${notebookId}/subjects`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title }),
    }),
  addUnit: (notebookId, subjectId, title) =>
    request(`/notebooks/${notebookId}/subjects/${subjectId}/units`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title }),
    }),
  addTopic: (notebookId, unitId, title) =>
    request(`/notebooks/${notebookId}/units/${unitId}/topics`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title }),
    }),
  renameTopic: (notebookId, topicId, title) =>
    request(`/notebooks/${notebookId}/topics/${topicId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title }),
    }),
  deleteTopic: (notebookId, topicId) =>
    request(`/notebooks/${notebookId}/topics/${topicId}`, { method: 'DELETE' }),
  deleteUnit: (notebookId, unitId) =>
    request(`/notebooks/${notebookId}/units/${unitId}`, { method: 'DELETE' }),

  // Notes generation & section editing
  generateNotes: (notebookId, topicId) =>
    request(`/notebooks/${notebookId}/topics/${topicId}/notes/generate`, {
      method: 'POST',
    }),
  saveNotes: (notebookId, topicId, sections) =>
    request(`/notebooks/${notebookId}/topics/${topicId}/notes`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ sections }),
    }),
  regenerateSection: (notebookId, topicId, sectionKey, action) =>
    request(
      `/notebooks/${notebookId}/topics/${topicId}/notes/sections/${sectionKey}/regenerate`,
      {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ action }),
      },
    ),

  // Practice & Revision
  generatePractice: (notebookId, topicId) =>
    request(`/notebooks/${notebookId}/topics/${topicId}/practice/generate`, {
      method: 'POST',
    }),
  generateRevision: (notebookId, topicId) =>
    request(`/notebooks/${notebookId}/topics/${topicId}/revision/generate`, {
      method: 'POST',
    }),

  // PYQs
  uploadPyqs: (notebookId, file) => {
    const form = new FormData()
    form.append('file', file)
    return request(`/notebooks/${notebookId}/pyqs/upload`, {
      method: 'POST',
      body: form,
    })
  },
  addPyqManual: (notebookId, payload) =>
    request(`/notebooks/${notebookId}/pyqs`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
  solvePyq: (pyqId) =>
    request(`/pyqs/${pyqId}/solve`, { method: 'POST' }),

  // Search, Activity & Settings
  search: (q) => request(`/search?q=${encodeURIComponent(q)}`),
  getActivity: () => request('/activity'),
  getLlmSettings: () => request('/settings/llm'),
  updateLlmSettings: (payload) =>
    request('/settings/llm', {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),
}
