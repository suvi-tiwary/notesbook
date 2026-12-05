import { useRef, useState } from 'react'
import {
  CORE_JOURNEY_STEPS,
  SAMPLE_EXTRACTION_PREVIEW,
  SAMPLE_SYLLABUS_FILE,
  TRACK_OPTIONS,
} from '../data/prdContent'

const ACCEPTED_EXTENSIONS = ['.pdf', '.docx', '.txt']

function formatBytes(bytes) {
  if (!Number.isFinite(bytes) || bytes <= 0) return '0 KB'
  if (bytes < 1024) return `${bytes} B`
  const kb = bytes / 1024
  if (kb < 1024) return `${Math.round(kb)} KB`
  return `${(kb / 1024).toFixed(1)} MB`
}

function getFileExtension(name) {
  const idx = name.lastIndexOf('.')
  return idx >= 0 ? name.slice(idx).toLowerCase() : ''
}

export default function JourneyWorkspace({
  notebooks,
  activeNotebook,
  activeNotebookId,
  draftForm,
  onDraftChange,
  onCreateNotebook,
  onSelectNotebook,
  onRenameNotebook,
  onDeleteNotebook,
  onAttachSyllabus,
  onRemoveSyllabus,
}) {
  const fileInputRef = useRef(null)
  const [formError, setFormError] = useState('')
  const [uploadError, setUploadError] = useState('')
  const [isDragging, setIsDragging] = useState(false)
  const [editingId, setEditingId] = useState(null)
  const [editingName, setEditingName] = useState('')

  const step1Done = true // Student opened Notebook
  const step2Done = notebooks.length > 0 && Boolean(activeNotebook)
  const attachedSyllabus = activeNotebook?.syllabus || activeNotebook?.latest_syllabus
  const step3Done = Boolean(attachedSyllabus)

  function handleFormSubmit(e) {
    e.preventDefault()
    const trimmedName = draftForm.name.trim()
    const trimmedSubject = draftForm.subject.trim()
    if (!trimmedName) {
      setFormError('Please enter a notebook name (e.g., AKTU B.Tech 3rd Year).')
      return
    }
    setFormError('')
    onCreateNotebook({
      name: trimmedName,
      track: draftForm.track,
      subject: trimmedSubject || 'Database Management System',
    })
  }

  async function processUploadedFile(file) {
    if (!activeNotebook) {
      setUploadError('Create or select a notebook in Step 2 before uploading a syllabus.')
      return
    }
    const ext = getFileExtension(file.name)
    if (!ACCEPTED_EXTENSIONS.includes(ext)) {
      setUploadError('Unsupported file format. Please upload a PDF, DOCX, or TXT syllabus.')
      return
    }
    if (file.size === 0) {
      setUploadError('The selected file appears to be empty.')
      return
    }

    setUploadError('')
    let textPreview = ''
    if (ext === '.txt') {
      try {
        const raw = await file.text()
        textPreview = raw.slice(0, 600).trim()
      } catch {
        textPreview = ''
      }
    }

    onAttachSyllabus(
      activeNotebook.id,
      {
        name: file.name,
        sizeLabel: formatBytes(file.size),
        format: ext.replace('.', '').toUpperCase(),
        uploadedAt: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        isSample: false,
        textPreview,
      },
      file,
    )
  }

  function handleFileChange(e) {
    const file = e.target.files?.[0]
    if (file) {
      processUploadedFile(file)
    }
    e.target.value = ''
  }

  function handleDrop(e) {
    e.preventDefault()
    setIsDragging(false)
    const file = e.dataTransfer.files?.[0]
    if (file) {
      processUploadedFile(file)
    }
  }

  function handleLoadSampleSyllabus() {
    if (!activeNotebook) {
      setUploadError('Create or select a notebook in Step 2 first.')
      return
    }
    setUploadError('')
    onAttachSyllabus(activeNotebook.id, {
      ...SAMPLE_SYLLABUS_FILE,
      uploadedAt: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      isSample: true,
      textPreview: '',
    })
  }

  function startRename(nb) {
    setEditingId(nb.id)
    setEditingName(nb.name)
  }

  function saveRename(id) {
    const trimmed = editingName.trim()
    if (trimmed) {
      onRenameNotebook(id, trimmed)
    }
    setEditingId(null)
    setEditingName('')
  }

  return (
    <section id="journey" className="bg-white py-14 sm:py-20">
      <div className="mx-auto max-w-6xl px-4 sm:px-6">
        {/* Section Heading + Stepper Progress (Levels 1-3) */}
        <div className="flex flex-col gap-6 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-indigo-600">
              3. Core User Journey — Executing Steps 1 to 3
            </p>
            <h2 className="mt-1 text-2xl font-bold tracking-tight text-stone-900 sm:text-3xl">
              Open Notebook, Create a Notebook &amp; Upload Syllabus
            </h2>
            <p className="mt-2 max-w-2xl text-sm text-stone-600">
              Complete the first three onboarding steps from the PRD below. Your notebooks
              and uploaded syllabus selection persist locally in your browser.
            </p>
          </div>

          {/* 3-Step Indicator Pills */}
          <div className="flex flex-wrap items-center gap-2">
            {[
              { num: 1, label: 'Open Notebook', done: step1Done },
              { num: 2, label: 'Create Notebook', done: step2Done },
              { num: 3, label: 'Upload Syllabus', done: step3Done },
            ].map((item) => (
              <div
                key={item.num}
                className={`inline-flex items-center gap-2 rounded-full border px-3 py-1.5 text-xs font-semibold ${
                  item.done
                    ? 'border-emerald-200 bg-emerald-50 text-emerald-800'
                    : 'border-stone-200 bg-stone-50 text-stone-600'
                }`}
              >
                <span
                  className={`flex h-4 w-4 items-center justify-center rounded-full text-[10px] font-bold ${
                    item.done ? 'bg-emerald-600 text-white' : 'bg-stone-300 text-stone-700'
                  }`}
                >
                  {item.done ? '✓' : item.num}
                </span>
                <span>{item.label}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Interactive Workspace Grid (Steps 1, 2, 3) */}
        <div className="mt-8 grid gap-6 lg:grid-cols-12">
          {/* Left Column: Step 1 (Open Notebook List) + Step 2 (Create Notebook Form) */}
          <div className="space-y-6 lg:col-span-5">
            {/* Step 1: Open Notebook */}
            <div className="rounded-2xl border border-stone-200 bg-stone-50/70 p-5">
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-emerald-700">
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-emerald-600 text-[11px] text-white">
                    1
                  </span>
                  Step 1 • Student Opens Notebook
                </span>
                <span className="text-xs font-medium text-stone-500">
                  {notebooks.length} saved
                </span>
              </div>

              {notebooks.length === 0 ? (
                <p className="mt-3 rounded-xl border border-dashed border-stone-300 bg-white p-4 text-xs leading-relaxed text-stone-600">
                  Your Notebook workspace is open and ready. Create your first notebook in
                  Step 2 below to organize a subject or semester syllabus.
                </p>
              ) : (
                <ul className="mt-3 space-y-2">
                  {notebooks.map((nb) => {
                    const isActive = nb.id === activeNotebookId
                    const isEditing = editingId === nb.id

                    return (
                      <li
                        key={nb.id}
                        className={`rounded-xl border p-3 transition ${
                          isActive
                            ? 'border-indigo-500 bg-white shadow-xs ring-2 ring-indigo-500/10'
                            : 'border-stone-200 bg-white/80 hover:border-stone-300'
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          {isEditing ? (
                            <div className="flex w-full items-center gap-2">
                              <input
                                type="text"
                                value={editingName}
                                onChange={(e) => setEditingName(e.target.value)}
                                onKeyDown={(e) => {
                                  if (e.key === 'Enter') saveRename(nb.id)
                                  if (e.key === 'Escape') setEditingId(null)
                                }}
                                className="w-full rounded-lg border border-indigo-300 px-2.5 py-1 text-sm text-stone-900 focus:outline-none"
                                autoFocus
                              />
                              <button
                                type="button"
                                onClick={() => saveRename(nb.id)}
                                className="rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white"
                              >
                                Save
                              </button>
                            </div>
                          ) : (
                            <button
                              type="button"
                              onClick={() => onSelectNotebook(nb.id)}
                              className="flex-1 text-left"
                            >
                              <div className="flex items-center gap-2">
                                <span className="text-sm font-semibold text-stone-900">
                                  {nb.name}
                                </span>
                                {(nb.syllabus || nb.latest_syllabus) && (
                                  <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-800">
                                    Syllabus Ready
                                  </span>
                                )}
                              </div>
                              <p className="mt-0.5 text-xs text-stone-500">
                                {nb.subjects?.[0]?.title || nb.subject || 'General'} • {nb.track}
                              </p>
                            </button>
                          )}

                          {!isEditing && (
                            <div className="flex shrink-0 items-center gap-1">
                              <button
                                type="button"
                                onClick={() => startRename(nb)}
                                title="Rename notebook"
                                className="rounded-md px-2 py-1 text-xs font-medium text-stone-500 hover:bg-stone-100 hover:text-stone-800"
                              >
                                Rename
                              </button>
                              <button
                                type="button"
                                onClick={() => onDeleteNotebook(nb.id)}
                                title="Delete notebook"
                                className="rounded-md px-2 py-1 text-xs font-medium text-rose-600 hover:bg-rose-50"
                              >
                                Delete
                              </button>
                            </div>
                          )}
                        </div>
                      </li>
                    )
                  })}
                </ul>
              )}
            </div>

            {/* Step 2: Create a New Notebook */}
            <form
              onSubmit={handleFormSubmit}
              className="rounded-2xl border border-stone-200 bg-white p-5 shadow-xs"
            >
              <div className="flex items-center justify-between">
                <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-indigo-700">
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-indigo-600 text-[11px] text-white">
                    2
                  </span>
                  Step 2 • Create a New Notebook
                </span>
              </div>

              <div className="mt-4 space-y-3.5">
                <div>
                  <label
                    htmlFor="notebook-name"
                    className="block text-xs font-semibold text-stone-700"
                  >
                    Notebook Name
                  </label>
                  <input
                    id="notebook-name"
                    type="text"
                    value={draftForm.name}
                    onChange={(e) => onDraftChange('name', e.target.value)}
                    placeholder="e.g., AKTU B.Tech 3rd Year — Sem 5"
                    className="mt-1 w-full rounded-xl border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900 placeholder:text-stone-400 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="notebook-subject"
                    className="block text-xs font-semibold text-stone-700"
                  >
                    Primary Subject
                  </label>
                  <input
                    id="notebook-subject"
                    type="text"
                    value={draftForm.subject}
                    onChange={(e) => onDraftChange('subject', e.target.value)}
                    placeholder="e.g., Database Management System"
                    className="mt-1 w-full rounded-xl border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900 placeholder:text-stone-400 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
                  />
                </div>

                <div>
                  <label
                    htmlFor="notebook-track"
                    className="block text-xs font-semibold text-stone-700"
                  >
                    Study Track / Target Examination
                  </label>
                  <select
                    id="notebook-track"
                    value={draftForm.track}
                    onChange={(e) => onDraftChange('track', e.target.value)}
                    className="mt-1 w-full rounded-xl border border-stone-300 bg-white px-3 py-2 text-sm text-stone-900 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
                  >
                    {TRACK_OPTIONS.map((option) => (
                      <option key={option} value={option}>
                        {option}
                      </option>
                    ))}
                  </select>
                </div>

                {formError && (
                  <p className="rounded-lg bg-rose-50 px-3 py-2 text-xs font-medium text-rose-700">
                    {formError}
                  </p>
                )}

                <button
                  type="submit"
                  className="inline-flex w-full items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700"
                >
                  + Create Notebook
                </button>
              </div>
            </form>
          </div>

          {/* Right Column: Step 3 (Upload a Syllabus PDF + PRD Example Output) */}
          <div className="lg:col-span-7">
            <div className="flex h-full flex-col justify-between rounded-2xl border border-stone-200 bg-stone-50/70 p-6">
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-indigo-700">
                    <span
                      className={`flex h-5 w-5 items-center justify-center rounded-full text-[11px] text-white ${
                        step3Done ? 'bg-emerald-600' : 'bg-indigo-600'
                      }`}
                    >
                      3
                    </span>
                    Step 3 • Upload a Syllabus PDF
                  </span>

                  {activeNotebook && (
                    <span className="rounded-full border border-stone-200 bg-white px-3 py-1 text-xs font-medium text-stone-700">
                      Active: <strong className="text-stone-900">{activeNotebook.name}</strong>
                    </span>
                  )}
                </div>

                {/* Upload Dropzone */}
                <div
                  onDragOver={(e) => {
                    e.preventDefault()
                    setIsDragging(true)
                  }}
                  onDragLeave={() => setIsDragging(false)}
                  onDrop={handleDrop}
                  className={`mt-4 rounded-2xl border-2 border-dashed p-6 text-center transition ${
                    isDragging
                      ? 'border-indigo-500 bg-indigo-50/70'
                      : 'border-stone-300 bg-white hover:border-indigo-400'
                  } ${!activeNotebook ? 'opacity-65' : ''}`}
                >
                  <input
                    ref={fileInputRef}
                    type="file"
                    accept=".pdf,.docx,.txt,application/pdf,text/plain"
                    onChange={handleFileChange}
                    className="hidden"
                  />

                  <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-indigo-50 text-indigo-600">
                    <svg
                      className="h-6 w-6"
                      viewBox="0 0 24 24"
                      fill="none"
                      stroke="currentColor"
                      strokeWidth="2"
                      strokeLinecap="round"
                      strokeLinejoin="round"
                      aria-hidden="true"
                    >
                      <path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4" />
                      <polyline points="17 8 12 3 7 8" />
                      <line x1="12" x2="12" y1="3" y2="15" />
                    </svg>
                  </div>

                  <h3 className="mt-3 text-base font-semibold text-stone-900">
                    {activeNotebook
                      ? 'Drop your syllabus PDF, DOCX, or TXT here'
                      : 'Create or select a notebook first (Step 2)'}
                  </h3>
                  <p className="mt-1 text-xs text-stone-500">
                    Supports university &amp; competitive exam syllabi in PDF, DOCX, or TXT format.
                  </p>

                  <div className="mt-5 flex flex-wrap items-center justify-center gap-3">
                    <button
                      type="button"
                      disabled={!activeNotebook}
                      onClick={() => fileInputRef.current?.click()}
                      className="rounded-xl bg-stone-900 px-4 py-2 text-xs font-semibold text-white transition hover:bg-stone-800 disabled:cursor-not-allowed disabled:bg-stone-300"
                    >
                      Choose Syllabus File
                    </button>
                    <button
                      type="button"
                      disabled={!activeNotebook}
                      onClick={handleLoadSampleSyllabus}
                      className="rounded-xl border border-indigo-200 bg-indigo-50 px-4 py-2 text-xs font-semibold text-indigo-700 transition hover:bg-indigo-100 disabled:cursor-not-allowed disabled:opacity-50"
                    >
                      Try PRD Sample (AKTU DBMS)
                    </button>
                  </div>
                </div>

                {uploadError && (
                  <p className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-medium text-rose-700">
                    {uploadError}
                  </p>
                )}

                {/* Uploaded Syllabus + PRD Section 3 Example Hierarchy */}
                {attachedSyllabus && (
                  <div className="mt-5 space-y-4">
                    <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50/70 px-4 py-3">
                      <div className="flex items-center gap-3">
                        <span className="rounded-lg bg-emerald-600 px-2 py-1 font-mono text-[11px] font-bold text-white">
                          {attachedSyllabus.format || attachedSyllabus.file_format}
                        </span>
                        <div>
                          <p className="text-sm font-semibold text-stone-900">
                            {attachedSyllabus.name || attachedSyllabus.filename}
                          </p>
                          <p className="text-xs text-stone-600">
                            {attachedSyllabus.sizeLabel ||
                              formatBytes(attachedSyllabus.size_bytes)}{' '}
                            • Uploaded{' '}
                            {attachedSyllabus.uploadedAt ||
                              (attachedSyllabus.uploaded_at
                                ? new Date(attachedSyllabus.uploaded_at).toLocaleTimeString([], {
                                    hour: '2-digit',
                                    minute: '2-digit',
                                  })
                                : '')}
                          </p>
                        </div>
                      </div>

                      {activeNotebook?.syllabus && (
                        <button
                          type="button"
                          onClick={() => onRemoveSyllabus(activeNotebook.id)}
                          className="rounded-lg border border-stone-300 bg-white px-2.5 py-1 text-xs font-medium text-stone-700 hover:bg-stone-100"
                        >
                          Remove
                        </button>
                      )}
                    </div>

                    {/* Section 3 Output Example Card */}
                    <div className="rounded-2xl border border-stone-200 bg-white p-5">
                      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-100 pb-3">
                        <div>
                          <span className="text-[11px] font-semibold uppercase tracking-wider text-indigo-600">
                            Section 3 Example Output • 3-Level Structure
                          </span>
                          <p className="mt-0.5 text-xs text-stone-500">
                            {attachedSyllabus.isSample
                              ? SAMPLE_SYLLABUS_FILE.inputLabel
                              : `Attached to ${activeNotebook.name}`}
                          </p>
                        </div>
                        <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700">
                          Each topic gets its own page
                        </span>
                      </div>

                      {attachedSyllabus.textPreview ? (
                        <pre className="mt-3 max-h-40 overflow-auto rounded-xl bg-stone-50 p-3 font-mono text-xs leading-relaxed text-stone-700">
                          {attachedSyllabus.textPreview}
                        </pre>
                      ) : (
                        <div className="mt-4 space-y-2 text-sm">
                          <div className="flex items-center gap-2 font-semibold text-stone-900">
                            <span className="rounded bg-stone-900 px-2 py-0.5 text-[11px] font-bold text-white">
                              Subject
                            </span>
                            <span>
                              {activeNotebook.subjects?.[0]?.title ||
                                (attachedSyllabus.isSample
                                  ? SAMPLE_EXTRACTION_PREVIEW.subject
                                  : activeNotebook.subject)}
                            </span>
                          </div>

                          <div className="ml-4 border-l-2 border-indigo-200 pl-4">
                            <div className="flex items-center gap-2 font-medium text-indigo-900">
                              <span className="rounded bg-indigo-100 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
                                Unit
                              </span>
                              <span>
                                {activeNotebook.subjects?.[0]?.units?.[0]?.title ||
                                  SAMPLE_EXTRACTION_PREVIEW.unit}
                              </span>
                            </div>

                            <ul className="mt-2.5 ml-3 grid gap-2 sm:grid-cols-2">
                              {(
                                activeNotebook.subjects?.[0]?.units?.[0]?.topics?.map(
                                  (t) => t.title,
                                ) || SAMPLE_EXTRACTION_PREVIEW.topics
                              ).map((topic) => (
                                <li
                                  key={topic}
                                  className="flex items-center gap-2 rounded-lg border border-stone-200 bg-stone-50 px-3 py-2 text-xs font-medium text-stone-800"
                                >
                                  <span className="h-1.5 w-1.5 rounded-full bg-emerald-600" />
                                  <span>{topic}</span>
                                </li>
                              ))}
                            </ul>
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                )}
              </div>

              {/* Compact 10-Step Core User Journey Map */}
              <div className="mt-6 border-t border-stone-200 pt-5">
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-stone-500">
                    Core User Journey (Steps 1–3 Active • Steps 4–10 Next)
                  </span>
                </div>
                <div className="mt-3 grid grid-cols-2 gap-2 sm:grid-cols-5">
                  {CORE_JOURNEY_STEPS.map((item) => (
                    <div
                      key={item.step}
                      className={`rounded-lg border px-2.5 py-2 text-[11px] leading-snug ${
                        item.activeInPhase
                          ? 'border-indigo-200 bg-indigo-50/70 font-semibold text-indigo-900'
                          : 'border-stone-200 bg-white text-stone-400'
                      }`}
                    >
                      <span className="block font-mono text-[10px]">
                        Step {item.step}
                      </span>
                      <span className="mt-0.5 block">{item.label}</span>
                    </div>
                  ))}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>
  )
}
