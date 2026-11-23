/**
 * 轻量 Markdown → HTML（避免引入 marked 导致旧 webpack/babel 构建失败）
 * 转义 HTML，禁用 raw HTML，降低 XSS 风险。
 */
function escapeHtml (text) {
  return String(text == null ? '' : text)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function inlineFormat (text) {
  let s = escapeHtml(text)
  s = s.replace(/!\[([^\]]*)\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g, function (_, alt, url) {
    const safe = String(url).replace(/"/g, '')
    if (!/^(https?:\/\/|\/)/i.test(safe)) return alt
    return '<img src="' + safe + '" alt="' + alt + '" style="max-width:100%;" />'
  })
  s = s.replace(/\[([^\]]+)\]\(([^)\s]+)(?:\s+"[^"]*")?\)/g, function (_, label, url) {
    const safe = String(url).replace(/"/g, '')
    if (!/^(https?:\/\/|\/|#|mailto:)/i.test(safe)) return label
    return '<a href="' + safe + '" target="_blank" rel="noopener noreferrer">' + label + '</a>'
  })
  s = s.replace(/`([^`]+)`/g, '<code>$1</code>')
  s = s.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>')
  s = s.replace(/\*([^*]+)\*/g, '<em>$1</em>')
  return s
}

export function renderMarkdown (md) {
  const src = String(md == null ? '' : md).replace(/\r\n/g, '\n')
  const lines = src.split('\n')
  const html = []
  let inCode = false
  let codeBuf = []
  let inUl = false
  let inOl = false
  let para = []

  function closeLists () {
    if (inUl) { html.push('</ul>'); inUl = false }
    if (inOl) { html.push('</ol>'); inOl = false }
  }

  function flushPara () {
    if (!para.length) return
    html.push('<p>' + inlineFormat(para.join(' ')) + '</p>')
    para = []
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i]
    const fence = line.match(/^```/)
    if (fence) {
      flushPara()
      closeLists()
      if (inCode) {
        html.push('<pre><code>' + escapeHtml(codeBuf.join('\n')) + '</code></pre>')
        codeBuf = []
        inCode = false
      } else {
        inCode = true
      }
      continue
    }
    if (inCode) {
      codeBuf.push(line)
      continue
    }
    if (!line.trim()) {
      flushPara()
      closeLists()
      continue
    }
    const heading = line.match(/^(#{1,6})\s+(.+)$/)
    if (heading) {
      flushPara()
      closeLists()
      const level = heading[1].length
      html.push('<h' + level + '>' + inlineFormat(heading[2]) + '</h' + level + '>')
      continue
    }
    const hr = line.match(/^(-{3,}|\*{3,}|_{3,})$/)
    if (hr) {
      flushPara()
      closeLists()
      html.push('<hr/>')
      continue
    }
    const quote = line.match(/^>\s?(.*)$/)
    if (quote) {
      flushPara()
      closeLists()
      html.push('<blockquote><p>' + inlineFormat(quote[1]) + '</p></blockquote>')
      continue
    }
    const ul = line.match(/^[-*+]\s+(.+)$/)
    if (ul) {
      flushPara()
      if (inOl) { html.push('</ol>'); inOl = false }
      if (!inUl) { html.push('<ul>'); inUl = true }
      html.push('<li>' + inlineFormat(ul[1]) + '</li>')
      continue
    }
    const ol = line.match(/^\d+\.\s+(.+)$/)
    if (ol) {
      flushPara()
      if (inUl) { html.push('</ul>'); inUl = false }
      if (!inOl) { html.push('<ol>'); inOl = true }
      html.push('<li>' + inlineFormat(ol[1]) + '</li>')
      continue
    }
    closeLists()
    para.push(line.trim())
  }
  if (inCode) {
    html.push('<pre><code>' + escapeHtml(codeBuf.join('\n')) + '</code></pre>')
  }
  flushPara()
  closeLists()
  return html.join('\n')
}
