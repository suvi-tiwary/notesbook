import { useState } from 'react'
import { slugifyHeading } from '../services/markdownUtils'

function renderInline(text) {
  const tokens = []
  const pattern = /(\*\*[^*]+\*\*|`[^`]+`|\*[^*]+\*)/g
  let lastIndex = 0
  let match

  while ((match = pattern.exec(text)) !== null) {
    if (match.index > lastIndex) {
      tokens.push(text.slice(lastIndex, match.index))
    }
    const token = match[0]
    if (token.startsWith('**')) {
      tokens.push(
        <strong key={match.index} className="font-semibold text-stone-900">
          {token.slice(2, -2)}
        </strong>,
      )
    } else if (token.startsWith('`')) {
      tokens.push(
        <code
          key={match.index}
          className="rounded bg-stone-100 px-1.5 py-0.5 font-mono text-[0.85em] text-indigo-700"
        >
          {token.slice(1, -1)}
        </code>,
      )
    } else if (token.startsWith('*')) {
      tokens.push(
        <em key={match.index} className="italic">
          {token.slice(1, -1)}
        </em>,
      )
    }
    lastIndex = pattern.lastIndex
  }

  if (lastIndex < text.length) {
    tokens.push(text.slice(lastIndex))
  }
  return tokens
}

function parseFlowNodes(code) {
  const edges = []
  const nodeLabels = {}

  for (const rawLine of code.split('\n')) {
    const line = rawLine.trim()
    if (!line || line.startsWith('flowchart') || line.startsWith('graph')) continue

    const arrowMatch = line.match(
      /^([A-Za-z0-9_]+)(?:\["?([^"\]]+)"?\])?\s*(?:-->|---)\s*([A-Za-z0-9_]+)(?:\["?([^"\]]+)"?\])?/,
    )
    if (arrowMatch) {
      const [, fromId, fromLabel, toId, toLabel] = arrowMatch
      if (fromLabel) nodeLabels[fromId] = fromLabel
      if (toLabel) nodeLabels[toId] = toLabel
      edges.push({
        from: nodeLabels[fromId] || fromId,
        to: nodeLabels[toId] || toId,
      })
    }
  }
  return edges
}

function MermaidDiagramBlock({ code }) {
  const [showSource, setShowSource] = useState(false)
  const firstLine = code.split('\n')[0]?.trim() || 'diagram'
  const isVertical = firstLine.includes('TD') || firstLine.includes('TB')
  const edges = parseFlowNodes(code)

  return (
    <div className="my-4 rounded-xl border border-indigo-200 bg-indigo-50/40 p-4">
      <div className="mb-3 flex items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-indigo-700">
          <span className="h-2 w-2 rounded-full bg-indigo-600" />
          Diagram ({firstLine})
        </span>
        <button
          type="button"
          onClick={() => setShowSource((v) => !v)}
          className="rounded-md border border-indigo-200 bg-white px-2 py-0.5 text-[11px] font-medium text-indigo-700 hover:bg-indigo-50"
        >
          {showSource ? 'Visual Preview' : 'Mermaid Source'}
        </button>
      </div>

      {showSource || edges.length === 0 ? (
        <pre className="overflow-x-auto rounded-lg bg-stone-900 p-3 font-mono text-xs leading-relaxed text-stone-100">
          {code}
        </pre>
      ) : (
        <div
          className={`flex flex-wrap items-center gap-2 ${
            isVertical ? 'flex-col items-stretch' : 'flex-row'
          }`}
        >
          {edges.map((edge, idx) => (
            <div
              key={`${edge.from}-${edge.to}-${idx}`}
              className={`flex items-center gap-2 ${isVertical ? 'flex-col' : 'flex-row'}`}
            >
              <div className="rounded-lg border border-indigo-200 bg-white px-3 py-2 text-center text-xs font-semibold text-stone-800 shadow-2xs">
                {edge.from}
              </div>
              <span className="font-mono text-xs font-bold text-indigo-600">
                {isVertical ? '↓' : '→'}
              </span>
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 px-3 py-2 text-center text-xs font-semibold text-emerald-900 shadow-2xs">
                {edge.to}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}

export default function MarkdownRenderer({ content }) {
  const lines = (content || '').replace(/\r\n?/g, '\n').split('\n')
  const blocks = []
  let i = 0

  while (i < lines.length) {
    const trimmed = lines[i].trim()
    if (!trimmed) {
      i += 1
      continue
    }

    if (trimmed.startsWith('```')) {
      const lang = trimmed.slice(3).trim().toLowerCase()
      const codeLines = []
      i += 1
      while (i < lines.length && !lines[i].trim().startsWith('```')) {
        codeLines.push(lines[i])
        i += 1
      }
      i += 1
      const codeText = codeLines.join('\n').trim()
      if (lang === 'mermaid') {
        blocks.push(<MermaidDiagramBlock key={`m-${i}`} code={codeText} />)
      } else {
        blocks.push(
          <pre
            key={`c-${i}`}
            className="my-3 overflow-x-auto rounded-xl bg-stone-900 p-4 font-mono text-xs leading-relaxed text-stone-100"
          >
            {codeText}
          </pre>,
        )
      }
      continue
    }

    if (trimmed.startsWith('|') && i + 1 < lines.length && lines[i + 1].includes('---')) {
      const parseRow = (row) =>
        row
          .split('|')
          .slice(1, -1)
          .map((cell) => cell.trim())
      const headers = parseRow(trimmed)
      i += 2
      const rows = []
      while (i < lines.length && lines[i].trim().startsWith('|')) {
        rows.push(parseRow(lines[i].trim()))
        i += 1
      }
      blocks.push(
        <div key={`tbl-${i}`} className="my-4 overflow-x-auto rounded-xl border border-stone-200">
          <table className="min-w-full divide-y divide-stone-200 text-left text-xs">
            <thead className="bg-stone-100 font-semibold text-stone-800">
              <tr>
                {headers.map((h, hIdx) => (
                  <th key={hIdx} className="px-3 py-2">
                    {renderInline(h)}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-stone-100 bg-white text-stone-700">
              {rows.map((row, rIdx) => (
                <tr key={rIdx}>
                  {row.map((cell, cIdx) => (
                    <td key={cIdx} className="px-3 py-2 align-top">
                      {renderInline(cell)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>,
      )
      continue
    }

    if (trimmed.startsWith('## ')) {
      const title = trimmed.slice(3).trim()
      blocks.push(
        <h2
          key={`h2-${i}`}
          id={slugifyHeading(title.replace(/\*\*/g, ''))}
          className="mt-7 mb-2.5 scroll-mt-24 border-b border-stone-200 pb-1.5 text-lg font-bold tracking-tight text-stone-900"
        >
          {renderInline(title)}
        </h2>,
      )
      i += 1
      continue
    }

    if (trimmed.startsWith('### ')) {
      const title = trimmed.slice(4).trim()
      blocks.push(
        <h3
          key={`h3-${i}`}
          id={slugifyHeading(title.replace(/\*\*/g, ''))}
          className="mt-5 mb-2 scroll-mt-24 text-base font-bold text-stone-900"
        >
          {renderInline(title)}
        </h3>,
      )
      i += 1
      continue
    }

    if (trimmed.startsWith('#### ')) {
      blocks.push(
        <h4 key={`h4-${i}`} className="mt-3 mb-1 text-sm font-bold text-stone-900">
          {renderInline(trimmed.slice(5))}
        </h4>,
      )
      i += 1
      continue
    }

    if (/^[-*]\s+/.test(trimmed)) {
      const items = []
      while (i < lines.length && /^[-*]\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^[-*]\s+/, ''))
        i += 1
      }
      blocks.push(
        <ul key={`ul-${i}`} className="my-2.5 list-disc space-y-1.5 pl-5 text-sm text-stone-700">
          {items.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ul>,
      )
      continue
    }

    if (/^\d+\.\s+/.test(trimmed)) {
      const items = []
      while (i < lines.length && /^\d+\.\s+/.test(lines[i].trim())) {
        items.push(lines[i].trim().replace(/^\d+\.\s+/, ''))
        i += 1
      }
      blocks.push(
        <ol key={`ol-${i}`} className="my-2.5 list-decimal space-y-1.5 pl-5 text-sm text-stone-700">
          {items.map((item, idx) => (
            <li key={idx}>{renderInline(item)}</li>
          ))}
        </ol>,
      )
      continue
    }

    if (trimmed.startsWith('> ')) {
      blocks.push(
        <blockquote
          key={`bq-${i}`}
          className="my-3 rounded-r-lg border-l-4 border-indigo-500 bg-indigo-50/50 px-4 py-2.5 text-sm text-stone-700"
        >
          {renderInline(trimmed.slice(2))}
        </blockquote>,
      )
      i += 1
      continue
    }

    const paraLines = []
    while (
      i < lines.length &&
      lines[i].trim() &&
      !lines[i].trim().startsWith('#') &&
      !lines[i].trim().startsWith('```') &&
      !lines[i].trim().startsWith('|') &&
      !/^[-*]\s+/.test(lines[i].trim()) &&
      !/^\d+\.\s+/.test(lines[i].trim())
    ) {
      paraLines.push(lines[i].trim())
      i += 1
    }
    blocks.push(
      <p key={`p-${i}`} className="my-2.5 text-[15px] leading-relaxed text-stone-700">
        {renderInline(paraLines.join(' '))}
      </p>,
    )
  }

  return <div className="space-y-1">{blocks}</div>
}
