import request from '@/utils/request'

export function listWorkbenchSessions() {
  return request({ url: '/ai/workbench/sessions', method: 'get' })
}

export function createWorkbenchSession(data) {
  return request({ url: '/ai/workbench/sessions', method: 'post', data: data || {} })
}

export function updateWorkbenchSession(sessionId, data) {
  return request({ url: `/ai/workbench/sessions/${sessionId}`, method: 'patch', data: data || {} })
}

export function deleteWorkbenchSession(sessionId) {
  return request({ url: `/ai/workbench/sessions/${sessionId}`, method: 'delete' })
}

export function listWorkbenchMessages(sessionId) {
  return request({ url: `/ai/workbench/sessions/${sessionId}/messages`, method: 'get' })
}

export function postWorkbenchMessage(sessionId, data) {
  return request({
    url: `/ai/workbench/sessions/${sessionId}/messages`,
    method: 'post',
    data: data || {},
    timeout: 300000
  })
}

export function postWorkbenchMessageStream(sessionId, data, onEvent, onError, onDone) {
  const accessToken = localStorage.getItem('accessToken') || ''
  const url = `/it/api/ai/workbench/sessions/${sessionId}/messages/stream`
  const headers = {
    'Content-Type': 'application/json',
    accessToken: accessToken
  }
  const controller = new AbortController()
  let aborted = false
  let buffer = ''

  const promise = fetch(url, {
    method: 'POST',
    headers,
    body: JSON.stringify(data || {}),
    signal: controller.signal
  }).then(response => {
    if (!response.ok) {
      throw new Error('HTTP ' + response.status + ': ' + response.statusText)
    }
    const reader = response.body.getReader()
    const decoder = new TextDecoder()
    function read() {
      return reader.read().then(({ done, value }) => {
        if (done) {
          if (onDone) onDone()
          return
        }
        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''
        for (let i = 0; i < lines.length; i++) {
          const trimmed = (lines[i] || '').trim()
          if (!trimmed.startsWith('data: ')) continue
          try {
            const parsed = JSON.parse(trimmed.slice(6))
            if (onEvent) onEvent(parsed)
          } catch (e) {
            // ignore partial json
          }
        }
        return read()
      })
    }
    return read()
  }).catch(err => {
    if (aborted || (err && err.name === 'AbortError')) return
    if (onError) onError(err)
  })

  return {
    abort() {
      aborted = true
      controller.abort()
    },
    promise
  }
}

export function previewWorkbenchSummary(rangeKey, projectId) {
  return request({
    url: '/ai/workbench/summary/preview',
    method: 'get',
    params: {
      range: rangeKey || 'week',
      projectId: projectId || undefined
    }
  })
}

export function saveWorkbenchDocDraft(messageId, data) {
  return request({
    url: `/ai/workbench/messages/${messageId}/save-doc-draft`,
    method: 'post',
    data: data || {}
  })
}

export function exportWorkbenchMarkdown(sessionId) {
  return request({
    url: `/ai/workbench/sessions/${sessionId}/export-md`,
    method: 'get'
  })
}
