// 防 XSS 纵深安全 Markdown 渲染：输入全链路 HTML 转义 + URL 协议严格白名单 + 输出层标签/属性二次消毒
const SAFE_HTTP_URL_RE = /^https?:\/\/[^/?#\s]+(?:[/?#][^\s]*)?$/i
const SAFE_MAILTO_URL_RE = /^mailto:[^\s@]+@[^\s@]+(?:\?[^\s]*)?$/i
const SAFE_RELATIVE_URL_RE = /^\/(?![/\\])[^\s]*$/
const DANGEROUS_SCHEME_RE = /^(?:javascript|vbscript|data|file|blob|filesystem):/i
const SAFE_LANG_RE = /^[a-zA-Z0-9_+#.-]{1,24}$/
const CONTROL_OR_INVISIBLE_RE = /[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028\u2029\ufeff]/
const FORBIDDEN_URL_CHAR_RE = /[\s"'<>`\\]/

const INLINE_CODE_STYLE =
  'padding:1px 6px;border-radius:0px;background-color:rgba(15,75,169,0.07);border:1px solid rgba(15,75,169,0.18);font-family:var(--font-mono,monospace);font-size:0.88em;color:var(--ink-primary,#0B192C);'

const CODE_BLOCK_WRAP_STYLE =
  'margin:16px 0;border-radius:0px;background-color:var(--stage-dark,#081B36);color:var(--stage-ink,#F5F8FF);border:1px solid var(--hairline-strong,#0B192C);border-left:2px solid var(--accent,#7A0C35);overflow:hidden;'

const CODE_BLOCK_HEADER_STYLE =
  'padding:6px 14px;border-bottom:1px solid var(--stage-hairline,rgba(192,212,239,0.16));background-color:var(--stage-dark-2,#0E2952);font-family:var(--font-mono,monospace);font-size:11.5px;letter-spacing:0.06em;text-transform:uppercase;color:var(--stage-muted,#9AB0CC);border-radius:0px;'

const CODE_BLOCK_PRE_STYLE =
  'margin:0;padding:14px 16px;overflow-x:auto;font-family:var(--font-mono,monospace);font-size:12.5px;line-height:1.65;color:var(--stage-ink,#F5F8FF);background:transparent;border-radius:0px;'

const TABLE_CENTER_STYLE = 'text-align:center;'

const ALLOWED_STATIC_STYLES = new Set([
  INLINE_CODE_STYLE,
  CODE_BLOCK_WRAP_STYLE,
  CODE_BLOCK_HEADER_STYLE,
  CODE_BLOCK_PRE_STYLE,
  TABLE_CENTER_STYLE,
])

const ALLOWED_TAGS = new Set([
  'strong',
  'em',
  'del',
  'code',
  'a',
  'img',
  'pre',
  'div',
  'p',
  'h2',
  'h3',
  'h4',
  'h5',
  'ul',
  'ol',
  'li',
  'blockquote',
  'hr',
  'br',
  'table',
  'thead',
  'tbody',
  'tr',
  'th',
  'td',
])

const VOID_TAGS = new Set(['img', 'hr', 'br'])

const ALLOWED_ATTRS_BY_TAG = {
  a: new Set(['class', 'href', 'target', 'rel']),
  img: new Set(['class', 'src', 'alt', 'loading', 'decoding', 'referrerpolicy']),
  code: new Set(['class', 'style']),
  div: new Set(['class', 'style']),
  pre: new Set(['class', 'style']),
  th: new Set(['class', 'style']),
  td: new Set(['class', 'style']),
  default: new Set(['class']),
}

const NAMED_HTML_ENTITIES = {
  amp: '&',
  lt: '<',
  gt: '>',
  quot: '"',
  apos: "'",
  colon: ':',
  tab: '\t',
  newline: '\n',
  nbsp: ' ',
  sol: '/',
  bsol: '\\',
}

export function escapeHtml(str) {
  if (str === null || str === undefined) return ''
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function decodeHtmlEntitiesOnce(input) {
  return String(input || '')
    .replace(/&#x([0-9a-f]+);?/gi, (_, hex) => {
      const cp = parseInt(hex, 16)
      return Number.isFinite(cp) && cp >= 0 && cp <= 0x10ffff ? String.fromCodePoint(cp) : ''
    })
    .replace(/&#(\d+);?/g, (_, dec) => {
      const cp = parseInt(dec, 10)
      return Number.isFinite(cp) && cp >= 0 && cp <= 0x10ffff ? String.fromCodePoint(cp) : ''
    })
    .replace(/&([a-zA-Z]+);?/g, (match, name) => {
      const key = name.toLowerCase()
      return Object.prototype.hasOwnProperty.call(NAMED_HTML_ENTITIES, key)
        ? NAMED_HTML_ENTITIES[key]
        : match
    })
}

function decodeHtmlEntitiesDeep(input, maxPasses = 4) {
  let cur = String(input || '')
  for (let i = 0; i < maxPasses; i += 1) {
    const next = decodeHtmlEntitiesOnce(cur)
    if (next === cur) break
    cur = next
  }
  return cur
}

export function sanitizeUrl(rawOrEscapedUrl, { allowMailto = true } = {}) {
  const decoded = decodeHtmlEntitiesDeep(rawOrEscapedUrl).trim()
  if (!decoded) return null
  if (CONTROL_OR_INVISIBLE_RE.test(decoded) || FORBIDDEN_URL_CHAR_RE.test(decoded)) {
    return null
  }

  // 清除任何可能残留的不可见或空白字符后再做协议识别，阻断大小写/实体/空白混淆绕过
  const schemeProbe = decoded.replace(/[\u0000-\u0020\u007f-\u009f\u200b-\u200f\ufeff]+/g, '')
  if (!schemeProbe || DANGEROUS_SCHEME_RE.test(schemeProbe)) {
    return null
  }

  const isAllowed =
    SAFE_HTTP_URL_RE.test(schemeProbe) ||
    (allowMailto && SAFE_MAILTO_URL_RE.test(schemeProbe)) ||
    SAFE_RELATIVE_URL_RE.test(schemeProbe)

  if (!isAllowed) return null
  return escapeHtml(decoded)
}

function sanitizeRenderedHtml(html) {
  if (!html) return ''
  return String(html).replace(/<(\/?)([a-zA-Z][a-zA-Z0-9-]*)([^>]*)>/g, (fullMatch, slash, rawTag, rawAttrs) => {
    const tag = rawTag.toLowerCase()
    if (!ALLOWED_TAGS.has(tag)) {
      return escapeHtml(fullMatch)
    }
    if (slash) {
      return VOID_TAGS.has(tag) ? '' : `</${tag}>`
    }

    const allowedAttrs = ALLOWED_ATTRS_BY_TAG[tag] || ALLOWED_ATTRS_BY_TAG.default
    const safeAttrs = []
    const attrRe = /([a-zA-Z_:][-a-zA-Z0-9_:.]*)(?:\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/g
    let m = attrRe.exec(rawAttrs)
    while (m !== null) {
      const attrName = m[1].toLowerCase()
      const attrVal = m[2] ?? m[3] ?? m[4] ?? ''
      m = attrRe.exec(rawAttrs)

      // 彻底禁止所有 on* 事件属性与 srcdoc
      if (attrName.startsWith('on') || attrName === 'srcdoc' || !allowedAttrs.has(attrName)) {
        continue
      }

      if (attrName === 'href') {
        const checked = sanitizeUrl(attrVal, { allowMailto: true })
        if (!checked) continue
        safeAttrs.push(`href="${checked}"`)
        continue
      }

      if (attrName === 'src') {
        const checked = sanitizeUrl(attrVal, { allowMailto: false })
        if (!checked) continue
        safeAttrs.push(`src="${checked}"`)
        continue
      }

      if (attrName === 'style') {
        if (!ALLOWED_STATIC_STYLES.has(attrVal)) continue
        safeAttrs.push(`style="${attrVal}"`)
        continue
      }

      if (attrName === 'target') {
        if (attrVal === '_blank') safeAttrs.push('target="_blank"')
        continue
      }

      if (attrName === 'rel') {
        if (attrVal === 'noopener noreferrer') safeAttrs.push('rel="noopener noreferrer"')
        continue
      }

      if (attrName === 'class') {
        const cleanClass = attrVal.replace(/[^a-zA-Z0-9_\-\s]/g, '').trim()
        if (cleanClass) safeAttrs.push(`class="${cleanClass}"`)
        continue
      }

      safeAttrs.push(`${attrName}="${escapeHtml(decodeHtmlEntitiesOnce(attrVal))}"`)
    }

    const attrText = safeAttrs.length > 0 ? ` ${safeAttrs.join(' ')}` : ''
    return VOID_TAGS.has(tag) ? `<${tag}${attrText} />` : `<${tag}${attrText}>`
  })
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

  // 先提取行内代码、安全图片与安全链接占位，防止后续内联样式正则破坏代码体或 URL 属性
  const codeTokens = []
  let text = escaped.replace(/`([^`\n]+)`/g, (_, codeBody) => {
    const idx = codeTokens.length
    codeTokens.push(`<code class="inline-term md-inline-code" style="${INLINE_CODE_STYLE}">${codeBody}</code>`)
    return `\u0000CODE_${idx}\u0000`
  })

  const mediaTokens = []
  text = text.replace(/!\[([^\]\n]*)\]\(((?:[^()\n]|\([^()\n]*\))+)\)/g, (_, altText, url) => {
    const safeUrl = sanitizeUrl(url, { allowMailto: false })
    if (!safeUrl) return altText
    const idx = mediaTokens.length
    mediaTokens.push(
      `<img class="md-img" src="${safeUrl}" alt="${altText}" loading="lazy" decoding="async" referrerpolicy="no-referrer" />`,
    )
    return `\u0000IMG_${idx}\u0000`
  })

  const linkTokens = []
  text = text.replace(/\[([^\]\n]+)\]\(((?:[^()\n]|\([^()\n]*\))+)\)/g, (_, label, url) => {
    const safeUrl = sanitizeUrl(url, { allowMailto: true })
    if (!safeUrl) return formatInlineStyles(label)
    const targetAttr = /^https?:\/\//i.test(safeUrl) ? ' target="_blank" rel="noopener noreferrer"' : ''
    const idx = linkTokens.length
    linkTokens.push(`<a class="md-link" href="${safeUrl}"${targetAttr}>${formatInlineStyles(label)}</a>`)
    return `\u0000LINK_${idx}\u0000`
  })

  text = formatInlineStyles(text)
  text = text.replace(/\u0000LINK_(\d+)\u0000/g, (_, idx) => linkTokens[Number(idx)] || '')
  text = text.replace(/\u0000IMG_(\d+)\u0000/g, (_, idx) => mediaTokens[Number(idx)] || '')
  text = text.replace(/\u0000CODE_(\d+)\u0000/g, (_, idx) => codeTokens[Number(idx)] || '')
  return sanitizeRenderedHtml(text)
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
  if (align === 'center') return ` style="${TABLE_CENTER_STYLE}"`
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
  const normalized = String(raw).replace(/\u0000/g, '').replace(/\r\n?/g, '\n')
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
      blocks.push(`<blockquote class="md-quote">${quotes.join('<br />')}</blockquote>`)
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

  return sanitizeRenderedHtml(blocks.join(''))
}

export default renderEditorialMarkdown
