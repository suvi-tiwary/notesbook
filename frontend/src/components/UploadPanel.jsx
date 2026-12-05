import { useEffect, useRef, useState } from 'react'

const ALLOWED_EXTENSIONS = ['.pdf', '.docx', '.txt', '.png', '.jpg', '.jpeg', '.webp']

export default function UploadPanel({
  activeNotebook,
  selectedModel,
  busy,
  onUploadFile,
  onLoadSample,
  onManualSubmit,
  onClose,
}) {
  const fileRef = useRef(null)
  const [isDragging, setIsDragging] = useState(false)
  const [previewUrl, setPreviewUrl] = useState('')
  const [error, setError] = useState('')
  const [showManual, setShowManual] = useState(false)
  const [manualSubject, setManualSubject] = useState(
    activeNotebook?.subject || 'Database Management System',
  )
  const [manualText, setManualText] = useState(
    'Unit 1: Introduction to DBMS\nDatabase Fundamentals, Database Architecture, Data Models, ER Model',
  )

  useEffect(() => {
    function handlePaste(e) {
      const items = e.clipboardData?.items
      if (!items) return
      for (const item of items) {
        if (item.type.startsWith('image/')) {
          const blob = item.getAsFile()
          if (blob) {
            const file = new File([blob], `pasted-syllabus-${Date.now()}.png`, {
              type: blob.type || 'image/png',
            })
            handleSelectedFile(file)
            break
          }
        }
      }
    }
    window.addEventListener('paste', handlePaste)
    return () => window.removeEventListener('paste', handlePaste)
  })

  function handleSelectedFile(file) {
    const lower = file.name.toLowerCase()
    const valid = ALLOWED_EXTENSIONS.some((ext) => lower.endsWith(ext))
    if (!valid) {
      setError('Unsupported file. Upload PDF, DOCX, TXT, or an image (PNG, JPG, WEBP).')
      return
    }
    setError('')
    if (file.type.startsWith('image/') || /\.(png|jpe?g|webp)$/i.test(lower)) {
      const url = URL.createObjectURL(file)
      setPreviewUrl(url)
    } else {
      setPreviewUrl('')
    }
    onUploadFile(file)
  }

  return (
    <div className="rounded-2xl border border-stone-200 bg-white p-6 shadow-sm">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700">
            PDF • DOCX • TXT • Screenshot Image ({selectedModel})
          </span>
          <h2 className="mt-2 text-lg font-bold text-stone-900">
            Upload Syllabus PDF or Unit Screenshot
          </h2>
          <p className="mt-1 text-xs text-stone-500">
            Want notes for just Unit 1? Upload or paste (<kbd className="rounded border px-1">Ctrl+V</kbd>)
            a screenshot of your syllabus, or upload a full syllabus PDF.
          </p>
        </div>
        {onClose && (
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg border border-stone-200 px-2.5 py-1 text-xs font-semibold text-stone-600 hover:bg-stone-50"
          >
            Close
          </button>
        )}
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
          if (f) handleSelectedFile(f)
        }}
        className={`mt-4 rounded-2xl border-2 border-dashed p-6 text-center transition ${
          isDragging
            ? 'border-indigo-500 bg-indigo-50/70'
            : 'border-stone-300 bg-stone-50/70 hover:border-indigo-400'
        }`}
      >
        <input
          ref={fileRef}
          type="file"
          accept=".pdf,.docx,.txt,.png,.jpg,.jpeg,.webp,image/*,application/pdf"
          onChange={(e) => {
            const f = e.target.files?.[0]
            if (f) handleSelectedFile(f)
            e.target.value = ''
          }}
          className="hidden"
        />

        {previewUrl && (
          <img
            src={previewUrl}
            alt="Uploaded syllabus screenshot"
            className="mx-auto mb-3 max-h-40 rounded-xl border border-stone-200 object-contain shadow-2xs"
          />
        )}

        <p className="text-sm font-semibold text-stone-800">
          {busy
            ? 'Extracting units and topics...'
            : 'Drop PDF / Screenshot here, click to browse, or press Ctrl+V to paste image'}
        </p>
        <p className="mt-1 text-xs text-stone-500">
          Screenshots are read directly using your local Ollama {selectedModel} vision model.
        </p>

        <div className="mt-4 flex flex-wrap items-center justify-center gap-2.5">
          <button
            type="button"
            disabled={busy}
            onClick={() => fileRef.current?.click()}
            className="rounded-xl bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
          >
            Choose PDF or Image
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={onLoadSample}
            className="rounded-xl border border-indigo-200 bg-white px-4 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-50 disabled:opacity-50"
          >
            Load Unit 1 Sample (DBMS)
          </button>
          <button
            type="button"
            disabled={busy}
            onClick={() => setShowManual((v) => !v)}
            className="rounded-xl border border-stone-300 bg-white px-4 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
          >
            {showManual ? 'Hide Text Input' : 'Paste Syllabus Text'}
          </button>
        </div>
      </div>

      {showManual && (
        <div className="mt-4 space-y-3 rounded-xl border border-stone-200 bg-stone-50 p-4">
          <input
            type="text"
            value={manualSubject}
            onChange={(e) => setManualSubject(e.target.value)}
            placeholder="Subject Name"
            className="w-full rounded-lg border border-stone-300 bg-white px-3 py-1.5 text-sm focus:border-indigo-500 focus:outline-none"
          />
          <textarea
            rows={4}
            value={manualText}
            onChange={(e) => setManualText(e.target.value)}
            className="w-full rounded-lg border border-stone-300 bg-white px-3 py-2 font-mono text-xs focus:border-indigo-500 focus:outline-none"
          />
          <button
            type="button"
            disabled={busy}
            onClick={() => onManualSubmit(manualSubject, manualText)}
            className="rounded-lg bg-stone-900 px-4 py-2 text-xs font-semibold text-white hover:bg-stone-800"
          >
            Extract Units &amp; Topics
          </button>
        </div>
      )}

      {error && (
        <p className="mt-3 rounded-xl bg-rose-50 px-3 py-2 text-xs font-semibold text-rose-700">
          {error}
        </p>
      )}
    </div>
  )
}
