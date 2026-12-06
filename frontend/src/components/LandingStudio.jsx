import { useEffect, useRef, useState } from 'react'

const SEMESTERS = ['Sem 1', 'Sem 2', 'Sem 3', 'Sem 4', 'Sem 5', 'Sem 6', 'Sem 7', 'Sem 8']
const ALLOWED_EXTENSIONS = ['.pdf', '.docx', '.txt', '.png', '.jpg', '.jpeg', '.webp', '.bmp']

export default function LandingStudio({
  notebooks,
  ollamaInfo,
  provider,
  onSelectProvider,
  selectedModel,
  onSelectModel,
  busy,
  error,
  onCreateAndUpload,
  onCreateSample,
  onCreateManual,
  onOpenNotebook,
  onDeleteNotebook,
}) {
  const fileRef = useRef(null)
  const [semester, setSemester] = useState('Sem 5')
  const [courseInfo, setCourseInfo] = useState('AKTU B.Tech')
  const [subjectName, setSubjectName] = useState('Database Management System')
  const [selectedFile, setSelectedFile] = useState(null)
  const [previewUrl, setPreviewUrl] = useState('')
  const [isDragging, setIsDragging] = useState(false)
  const [localError, setLocalError] = useState('')
  const [showManual, setShowManual] = useState(false)
  const [manualText, setManualText] = useState(
    'Unit 1: Introduction to DBMS\nDatabase Fundamentals\nDatabase Architecture\nData Models\nER Model',
  )

  useEffect(() => {
    function handlePaste(e) {
      const items = e.clipboardData?.items
      if (!items) return
      for (const item of items) {
        if (item.type.startsWith('image/')) {
          const blob = item.getAsFile()
          if (blob) {
            const pasted = new File([blob], `syllabus-screenshot-${Date.now()}.png`, {
              type: blob.type || 'image/png',
            })
            acceptFile(pasted)
            break
          }
        }
      }
    }
    window.addEventListener('paste', handlePaste)
    return () => window.removeEventListener('paste', handlePaste)
  })

  function acceptFile(file) {
    const lower = file.name.toLowerCase()
    if (!ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext))) {
      setLocalError('Unsupported format. Upload PDF, DOCX, TXT, or an image (PNG, JPG, WEBP).')
      return
    }
    setLocalError('')
    setSelectedFile(file)
    if (file.type.startsWith('image/') || /\.(png|jpe?g|webp|bmp)$/i.test(lower)) {
      setPreviewUrl(URL.createObjectURL(file))
    } else {
      setPreviewUrl('')
    }
  }

  function handleGenerateDocs() {
    if (!subjectName.trim()) {
      setLocalError('Please enter your subject or notebook name.')
      return
    }
    if (!selectedFile) {
      setLocalError('Please upload a syllabus PDF or screenshot image first.')
      return
    }
    setLocalError('')
    onCreateAndUpload({
      semester,
      courseInfo: courseInfo.trim(),
      subject: subjectName.trim(),
      file: selectedFile,
    })
  }

  return (
    <div className="min-h-screen bg-stone-50 text-stone-900">
      {/* Top Bar */}
      <header className="sticky top-0 z-30 border-b border-stone-200/80 bg-white/90 backdrop-blur-md">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-2.5">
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
            <div>
              <p className="text-sm font-bold tracking-tight text-stone-900">NOTEBOOK</p>
              <p className="text-[11px] font-medium text-stone-500">
                Syllabus-to-MkDocs Textbook Builder
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 rounded-full border border-stone-200 bg-stone-50 px-3 py-1.5 text-xs font-semibold text-stone-700">
            <span
              className={`h-2 w-2 rounded-full ${
                provider === 'groq' || ollamaInfo.reachable ? 'bg-emerald-500' : 'bg-amber-500'
              }`}
            />
            <select
              value={provider}
              onChange={(e) => onSelectProvider(e.target.value)}
              className="bg-transparent text-xs font-bold text-stone-700 focus:outline-none"
            >
              <option value="ollama">Ollama</option>
              <option value="groq">Groq</option>
            </select>
            <span className="text-stone-300">|</span>
            {provider === 'ollama' && ollamaInfo.models?.length > 0 ? (
              <select
                value={selectedModel}
                onChange={(e) => onSelectModel(e.target.value)}
                className="bg-transparent font-mono text-xs font-semibold text-indigo-700 focus:outline-none"
              >
                {ollamaInfo.models.map((m) => (
                  <option key={m} value={m}>
                    {m}
                  </option>
                ))}
              </select>
            ) : (
              <span className="font-mono text-indigo-700">
                {provider === 'groq' ? 'llama-3.3-70b-versatile' : selectedModel}
              </span>
            )}
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-6xl px-4 py-10 sm:px-6 sm:py-14">
        {/* Hero */}
        <div className="mx-auto max-w-3xl text-center">
          <div className="inline-flex items-center gap-2 rounded-full border border-indigo-200 bg-indigo-50 px-3.5 py-1 text-xs font-semibold text-indigo-700">
            <span className="h-1.5 w-1.5 rounded-full bg-indigo-600" />
            PDF Syllabus &amp; Unit Screenshot OCR → Full-Screen MkDocs Site
          </div>
          <h1 className="mt-4 text-3xl font-bold tracking-tight text-stone-900 sm:text-5xl sm:leading-[1.12]">
            Turn any syllabus into{' '}
            <span className="text-indigo-600">clean MkDocs study docs</span>.
          </h1>
          <p className="mt-4 text-sm leading-relaxed text-stone-600 sm:text-base">
            Select your semester, upload a syllabus PDF or a Unit 1 screenshot, and
            generate an easy-to-read MkDocs Material documentation site powered by{' '}
            <code className="rounded bg-stone-200/70 px-1.5 py-0.5 font-mono text-xs text-indigo-800">
              {selectedModel}
            </code>
            .
          </p>
        </div>

        {/* 2-Card Studio */}
        <div className="mt-10 grid gap-6 lg:grid-cols-12">
          {/* Step 1: Semester & Subject */}
          <section className="rounded-2xl border border-stone-200 bg-white p-6 shadow-xs lg:col-span-5">
            <div className="flex items-center gap-2.5">
              <span className="flex h-6 w-6 items-center justify-center rounded-full bg-indigo-600 text-xs font-bold text-white">
                1
              </span>
              <h2 className="text-base font-bold text-stone-900">
                Choose Semester &amp; Subject
              </h2>
            </div>

            <div className="mt-5">
              <label className="block text-xs font-semibold uppercase tracking-wider text-stone-500">
                Semester
              </label>
              <div className="mt-2.5 grid grid-cols-4 gap-2">
                {SEMESTERS.map((sem) => {
                  const active = semester === sem
                  return (
                    <button
                      key={sem}
                      type="button"
                      onClick={() => setSemester(sem)}
                      className={`rounded-xl border px-2.5 py-2 text-xs font-semibold transition ${
                        active
                          ? 'border-indigo-600 bg-indigo-50 text-indigo-700 ring-2 ring-indigo-600/15'
                          : 'border-stone-200 bg-stone-50 text-stone-600 hover:border-stone-300 hover:text-stone-900'
                      }`}
                    >
                      {sem}
                    </button>
                  )
                })}
              </div>
            </div>

            <div className="mt-5">
              <label
                htmlFor="course-input"
                className="block text-xs font-semibold uppercase tracking-wider text-stone-500"
              >
                University / Course (Optional)
              </label>
              <input
                id="course-input"
                type="text"
                value={courseInfo}
                onChange={(e) => setCourseInfo(e.target.value)}
                placeholder="e.g., AKTU B.Tech"
                className="mt-2 w-full rounded-xl border border-stone-300 bg-white px-3.5 py-2 text-sm text-stone-900 placeholder:text-stone-400 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
              />
            </div>

            <div className="mt-4">
              <label
                htmlFor="subject-input"
                className="block text-xs font-semibold uppercase tracking-wider text-stone-500"
              >
                Subject / Notebook Name
              </label>
              <input
                id="subject-input"
                type="text"
                value={subjectName}
                onChange={(e) => setSubjectName(e.target.value)}
                placeholder="e.g., Database Management System"
                className="mt-2 w-full rounded-xl border border-stone-300 bg-white px-3.5 py-2.5 text-sm text-stone-900 placeholder:text-stone-400 focus:border-indigo-500 focus:ring-2 focus:ring-indigo-500/20 focus:outline-none"
              />
            </div>

            <div className="mt-6 rounded-xl border border-indigo-100 bg-indigo-50/70 p-4 text-xs leading-relaxed text-stone-700">
              <p className="font-semibold text-indigo-900">Only want Unit 1?</p>
              <p className="mt-1">
                Snap a screenshot of Unit 1 and upload or paste (
                <kbd className="rounded border border-indigo-200 bg-white px-1 py-0.5 text-[10px]">
                  Ctrl+V
                </kbd>
                ) it on the right—OCR extracts your topics in ~1 second.
              </p>
            </div>
          </section>

          {/* Step 2: Upload Dropzone */}
          <section className="flex flex-col justify-between rounded-2xl border border-stone-200 bg-white p-6 shadow-xs lg:col-span-7">
            <div>
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <span className="flex h-6 w-6 items-center justify-center rounded-full bg-indigo-600 text-xs font-bold text-white">
                    2
                  </span>
                  <h2 className="text-base font-bold text-stone-900">
                    Upload Syllabus PDF or Screenshot
                  </h2>
                </div>
                <span className="rounded-full bg-stone-100 px-2.5 py-1 font-mono text-[11px] font-medium text-stone-600">
                  PDF • DOCX • TXT • PNG/JPG
                </span>
              </div>

              <div
                onDragOver={(e) => {
                  e.preventDefault()
                  setIsDragging(true)
                }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={(e) => {
                  e.preventDefault()
                  setIsDragging(false)
                  const f = e.dataTransfer.files?.[0]
                  if (f) acceptFile(f)
                }}
                onClick={() => fileRef.current?.click()}
                className={`mt-4 cursor-pointer rounded-2xl border-2 border-dashed p-7 text-center transition ${
                  isDragging
                    ? 'border-indigo-500 bg-indigo-50/70'
                    : selectedFile
                      ? 'border-emerald-400 bg-emerald-50/40'
                      : 'border-stone-300 bg-stone-50/70 hover:border-indigo-400 hover:bg-white'
                }`}
              >
                <input
                  ref={fileRef}
                  type="file"
                  accept=".pdf,.docx,.txt,.png,.jpg,.jpeg,.webp,.bmp,image/*,application/pdf"
                  onChange={(e) => {
                    const f = e.target.files?.[0]
                    if (f) acceptFile(f)
                    e.target.value = ''
                  }}
                  className="hidden"
                />

                {previewUrl ? (
                  <img
                    src={previewUrl}
                    alt="Syllabus screenshot preview"
                    className="mx-auto mb-3 max-h-80 w-full max-w-lg rounded-xl border border-stone-200 bg-white object-contain shadow-xs"
                  />
                ) : (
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
                )}

                {selectedFile ? (
                  <div>
                    <p className="text-sm font-bold text-emerald-800">{selectedFile.name}</p>
                    <p className="mt-1 text-xs text-stone-500">
                      {(selectedFile.size / 1024).toFixed(1)} KB • Click to replace file
                    </p>
                  </div>
                ) : (
                  <div>
                    <p className="mt-3 text-sm font-semibold text-stone-900">
                      Drop PDF or Unit Screenshot here, or click to browse
                    </p>
                    <p className="mt-1 text-xs text-stone-500">
                      Or press <kbd className="rounded border border-stone-300 bg-white px-1.5 py-0.5">Ctrl+V</kbd> anywhere to paste a screenshot
                    </p>
                  </div>
                )}
              </div>

              {(localError || error) && (
                <p className="mt-3 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-semibold text-rose-700">
                  {localError || error}
                </p>
              )}

              {showManual && (
                <div className="mt-4 space-y-2.5 rounded-xl border border-stone-200 bg-stone-50 p-4">
                  <textarea
                    rows={4}
                    value={manualText}
                    onChange={(e) => setManualText(e.target.value)}
                    className="w-full rounded-xl border border-stone-300 bg-white p-3 font-mono text-xs text-stone-900 focus:border-indigo-500 focus:outline-none"
                  />
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() =>
                      onCreateManual({
                        semester,
                        courseInfo: courseInfo.trim(),
                        subject: subjectName.trim() || 'My Subject',
                        rawText: manualText,
                      })
                    }
                    className="rounded-xl bg-stone-900 px-4 py-2 text-xs font-semibold text-white hover:bg-stone-800"
                  >
                    Extract from Pasted Text →
                  </button>
                </div>
              )}
            </div>

            <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-stone-100 pt-4">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={busy}
                  onClick={() =>
                    onCreateSample({
                      semester,
                      courseInfo: courseInfo.trim(),
                      subject: subjectName.trim() || 'Database Management System',
                    })
                  }
                  className="rounded-xl border border-stone-300 bg-white px-3.5 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
                >
                  Try Unit 1 Sample
                </button>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => setShowManual((v) => !v)}
                  className="rounded-xl border border-stone-300 bg-white px-3.5 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
                >
                  {showManual ? 'Hide Text Box' : 'Paste Text'}
                </button>
              </div>

              <button
                type="button"
                disabled={busy}
                onClick={handleGenerateDocs}
                className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-5 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-indigo-700 disabled:opacity-50"
              >
                {busy ? 'Extracting Topics...' : 'Extract & Continue →'}
              </button>
            </div>
          </section>
        </div>

        {/* Saved Notebooks */}
        {notebooks.length > 0 && (
          <section className="mt-12">
            <h2 className="text-xs font-bold uppercase tracking-wider text-stone-500">
              Your Saved Notebooks ({notebooks.length})
            </h2>
            <div className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {notebooks.map((nb) => (
                <div
                  key={nb.id}
                  className="flex flex-col justify-between rounded-2xl border border-stone-200 bg-white p-5 shadow-2xs transition hover:border-indigo-300"
                >
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700">
                        {nb.semester || 'Sem'}
                      </span>
                      <span className="font-mono text-[11px] text-stone-400">
                        {nb.source_type || 'NEW'}
                      </span>
                    </div>
                    <h3 className="mt-3 text-base font-bold text-stone-900">
                      {nb.subject || nb.name}
                    </h3>
                    <p className="mt-1 text-xs text-stone-500">
                      {nb.stats?.units || 0} Units • {nb.stats?.topics || 0} Topics •{' '}
                      {nb.stats?.generated_topics || 0} Notes Ready
                    </p>
                  </div>

                  <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-stone-100 pt-3">
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => onOpenNotebook(nb.id)}
                        className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                      >
                        Manage
                      </button>
                      {nb.docs_url && (
                        <a
                          href={nb.docs_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="rounded-lg border border-amber-300 bg-amber-50 px-2.5 py-1.5 text-xs font-semibold text-amber-800 hover:bg-amber-100"
                        >
                          Open Docs ↗
                        </a>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => onDeleteNotebook(nb.id)}
                      className="text-xs font-medium text-rose-600 hover:text-rose-700"
                    >
                      Delete
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </section>
        )}
      </main>
    </div>
  )
}
