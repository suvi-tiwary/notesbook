export function slugifyHeading(text) {
  return (
    text
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, '-')
      .replace(/^-+|-+$/g, '') || 'section'
  )
}

export function extractMarkdownHeadings(markdown) {
  const headings = []
  for (const line of (markdown || '').split('\n')) {
    const match = line.trim().match(/^(#{2,3})\s+(.+)$/)
    if (match) {
      const level = match[1].length
      const title = match[2].replace(/\*\*/g, '').trim()
      headings.push({ level, title, id: slugifyHeading(title) })
    }
  }
  return headings
}
