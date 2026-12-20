// 防 XSS 安全 Markdown 渲染：全链路 HTML 实体转义 + URL 协议白名单 + 代码/链接占位隔离
const SAFE_LINK_RE = /^(?:https?:\/\/|mailto:|\/(?![/\\])|#)/i
const SAFE_LANG_RE = /^[a-zA-Z0-9_+#.-]{1,24}$/
const CONTROL_CHAR_RE = /[\u0000-\u001f\u007f]/

const INLINE_CODE_STYLE =
  'padding:1px 6px;border-radius:0px;background-color:rgba(15,75,169,0.07);border:1px solid rgba(15,75,169,0.18);font-family:var(--font-mono,monospace);font-size:0.88em;color:var(--ink-primary,#0B192C);'

const CODE_BLOCK_WRAP_STYLE =
  'margin:16px 0;border-radius:0px;background-color:var(--stage-dark,#081B36);color:var(--stage-ink,#F5F8FF);border:1px solid var(--hairline-strong,#0B192C);border-left:2px solid var(--accent,#7A0C35);overflow:hidden;'

const CODE_BLOCK_HEADER_STYLE =
  'padding:6px 14px;border-bottom:1px solid var(--stage-hairline,rgba(192,212,239,0.16));background-color:var(--stage-dark-2,#0E2952);font-family:var(--font-mono,monospace);font-size:11px;letter-spacing:0.06em;text-transform:uppercase;color:var(--stage-muted,#9AB0CC);border-radius:0px;'

const CODE_BLOCK_PRE_STYLE =
  'margin:0;padding:14px 16px;overflow-x:auto;font-family:var(--font-mono,monospace);font-size:12.5px;line-height:1.65;color:var(--stage-ink,#F5F8FF);background:transparent;border-radius:0px;'

export function escapeHtml(str) {
  if (str === null || str === undefined) return ''
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function sanitizeLinkUrl(escapedUrl) {
  const trimmed = String(escapedUrl || '').trim()
  if (!trimmed || CONTROL_CHAR_RE.test(trimmed) || !SAFE_LINK_RE.test(trimmed)) return null
  return trimmed
}

function formatInlineStyles(text) {
  return text
    .replace(/\*\*([^*\n]+?)\*\*/g, '<strong>$1</strong>')
    .replace(/~~([^~\n]+?)~~/g, '<del>$1</del>')
    .replace(/(^|[^\w*])\*([^*\s][^*\n]*?[^*\s]|[^*\s])\*(?!\*)/g, '$1<em>$2</em>')
}

export function formatInlineMarkdown(raw, options = {}) {
  if (raw === null || raw === undefined) return ''
  const cleanedRaw = String(raw).replace(/\u0000/g, '')
  const escaped = options.alreadyEscaped ? cleanedRaw : escapeHtml(cleanedRaw)
  if (!escaped) return ''

  // 先提取行内代码与安全链接占位，防止后续内联样式正则破坏代码体或 href 属性
  const codeTokens = []
  let text = escaped.replace(/`([^`\n]+)`/g, (_, codeBody) => {
    const idx = codeTokens.length
    codeTokens.push(`<code class="inline-term md-inline-code" style="${INLINE_CODE_STYLE}">${codeBody}</code>`)
    return `\u0000CODE_${idx}\u0000`
  })

  const linkTokens = []
  text = text.replace(/\[([^\]\n]+)\]\(((?:[^()\n]|\([^()\n]*\))+)\)/g, (_, label, url) => {
    const safeUrl = sanitizeLinkUrl(url)
    if (!safeUrl) return label
    const targetAttr = /^https?:\/\//i.test(safeUrl) ? ' target="_blank" rel="noopener noreferrer"' : ''
    const idx = linkTokens.length
    linkTokens.push(`<a class="md-link" href="${safeUrl}"${targetAttr}>${formatInlineStyles(label)}</a>`)
    return `\u0000LINK_${idx}\u0000`
  })

  text = formatInlineStyles(text)
  text = text.replace(/\u0000LINK_(\d+)\u0000/g, (_, idx) => linkTokens[Number(idx)] || '')
  return text.replace(/\u0000CODE_(\d+)\u0000/g, (_, idx) => codeTokens[Number(idx)] || '')
}

function splitTableRow(line) {
  let trimmed = line.trim()
  if (trimmed.startsWith('|')) trimmed = trimmed.slice(1)
  if (trimmed.endsWith('|')) trimmed = trimmed.slice(0, -1)
  return trimmed.split('|').map((cell) => cell.trim())
}

function parseTableAlignments(separatorLine) {
  return splitTableRow(separatorLine).map((cell) => {
    const c = cell.replace(/\s+/g, '')
    if (c.startsWith(':') && c.endsWith(':')) return 'center'
    return c.endsWith(':') ? 'right' : 'left'
  })
}

function buildCellAttr(align) {
  if (align === 'right') return ' class="num-col"'
  if (align === 'center') return ' style="text-align:center;"'
  return ''
}

function renderCodeBlock(codeLines, rawLang) {
  const token = String(rawLang || '').trim().split(/\s+/)[0] || ''
  const safeLang = SAFE_LANG_RE.test(token) ? escapeHtml(token) : ''
  const headerHtml = safeLang
    ? `<div class="md-code-header" style="${CODE_BLOCK_HEADER_STYLE}">${safeLang}</div>`
    : ''
  const langClass = safeLang ? ` class="language-${safeLang.toLowerCase()}"` : ''
  const bodyHtml = escapeHtml(codeLines.join('\n'))
  return (
    `<div class="md-code-block" style="${CODE_BLOCK_WRAP_STYLE}">` +
    headerHtml +
    `<pre class="md-code-pre" style="${CODE_BLOCK_PRE_STYLE}"><code${langClass}>${bodyHtml}</code></pre>` +
    `</div>`
  )
}

function collectListBlock(lines, startIndex, itemRe, tag) {
  const items = []
  let i = startIndex
  while (i < lines.length && itemRe.test(lines[i].trim())) {
    items.push(`<li>${formatInlineMarkdown(lines[i].trim().replace(itemRe, ''))}</li>`)
    i += 1
  }
  return { html: `<${tag} class="md-list">${items.join('')}</${tag}>`, nextIndex: i }
}

export function renderEditorialMarkdown(raw) {
  if (raw === null || raw === undefined) return ''
  const normalized = String(raw).replace(/\r\n?/g, '\n')
  if (!normalized.trim()) return ''

  const lines = normalized.split('\n')
  const blocks = []
  let i = 0

  while (i < lines.length) {
    const line = lines[i].trim()
    if (!line) {
      i += 1
      continue
    }

    const fenceMatch = line.match(/^(`{3,}|~{3,})(.*)$/)
    if (fenceMatch) {
      const closeRe = new RegExp(`^${fenceMatch[1][0]}{${fenceMatch[1].length},}\\s*$`)
      const codeLines = []
      i += 1
      while (i < lines.length && !closeRe.test(lines[i].trim())) {
        codeLines.push(lines[i])
        i += 1
      }
      if (i < lines.length) i += 1
      blocks.push(renderCodeBlock(codeLines, fenceMatch[2].trim()))
      continue
    }

    if (
      line.includes('|') &&
      i + 1 < lines.length &&
      /^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$/.test(lines[i + 1].trim())
    ) {
      const headers = splitTableRow(line)
      const aligns = parseTableAlignments(lines[i + 1])
      i += 2

      const rows = []
      while (i < lines.length) {
        const rowTrimmed = lines[i].trim()
        if (!rowTrimmed || !rowTrimmed.includes('|')) break
        rows.push(splitTableRow(rowTrimmed))
        i += 1
      }

      const thead = headers
        .map((h, colIdx) => `<th${buildCellAttr(aligns[colIdx])}>${formatInlineMarkdown(h)}</th>`)
        .join('')
      const tbody = rows
        .map(
          (cols) =>
            `<tr>${headers
              .map((_, colIdx) => `<td${buildCellAttr(aligns[colIdx])}>${formatInlineMarkdown(cols[colIdx] ?? '')}</td>`)
              .join('')}</tr>`,
        )
        .join('')

      blocks.push(
        `<div class="ed-table-wrap md-table-wrap"><table class="ed-table"><thead><tr>${thead}</tr></thead><tbody>${tbody}</tbody></table></div>`,
      )
      continue
    }

    if (/^(?:---+|\*\*\*+|___+)$/.test(line)) {
      blocks.push('<hr class="md-hr divider" />')
      i += 1
      continue
    }

    if (/^>(?:\s|$)/.test(line)) {
      const quotes = []
      while (i < lines.length && /^>(?:\s|$)/.test(lines[i].trim())) {
        quotes.push(formatInlineMarkdown(lines[i].trim().replace(/^>\s?/, '')))
        i += 1
      }
      blocks.push(`<blockquote class="md-quote">${quotes.join('<br/>')}</blockquote>`)
      continue
    }

    const headingMatch = line.match(/^(#{1,4})\s+(.+)$/)
    if (headingMatch) {
      const level = headingMatch[1].length
      blocks.push(`<h${level + 1} class="md-h${level}">${formatInlineMarkdown(headingMatch[2])}</h${level + 1}>`)
      i += 1
      continue
    }

    if (/^[-*+]\s+/.test(line)) {
      const res = collectListBlock(lines, i, /^[-*+]\s+/, 'ul')
      blocks.push(res.html)
      i = res.nextIndex
      continue
    }

    if (/^\d+\.\s+/.test(line)) {
      const res = collectListBlock(lines, i, /^\d+\.\s+/, 'ol')
      blocks.push(res.html)
      i = res.nextIndex
      continue
    }

    blocks.push(`<p class="md-p">${formatInlineMarkdown(line)}</p>`)
    i += 1
  }

  return blocks.join('')
}

export default renderEditorialMarkdown
