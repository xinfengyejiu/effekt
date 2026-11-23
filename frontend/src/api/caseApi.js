import request from '@/utils/request'

export function getModuleTree(params) {
  return request({
    url: '/module/tree',
    method: 'get',
    params
  })
}

export function createModule(data) {
  return request({
    url: '/module/create',
    method: 'post',
    data
  })
}

export function updateModule(data) {
  return request({
    url: '/module/update',
    method: 'post',
    data
  })
}

export function deleteModule(data) {
  return request({
    url: '/module/delete',
    method: 'post',
    data
  })
}

export function getCaseList(projectId, params) {
  const query = Object.assign({}, params || {})
  if (projectId !== undefined && projectId !== null && projectId !== '') {
    query.projectId = projectId
  }
  return request({
    url: '/case/list',
    method: 'get',
    params: query
  })
}

export function getCaseDetail(projectId, caseId) {
  return request({
    url: '/case/detail',
    method: 'get',
    params: {
      projectId,
      caseId
    }
  })
}

export function createCase(projectId, data) {
  return request({
    url: '/case/create',
    method: 'post',
    data: Object.assign({ projectId }, data)
  })
}

export function updateCase(projectId, caseId, data) {
  return request({
    url: '/case/update',
    method: 'post',
    data: Object.assign({ projectId, caseId }, data)
  })
}

export function deleteCase(projectId, caseId) {
  return request({
    url: '/case/delete',
    method: 'post',
    data: {
      projectId,
      caseId
    }
  })
}

/** 复制用例 */
export function copyCase(projectId, caseId) {
  return request({
    url: '/case/copy',
    method: 'post',
    data: {
      projectId,
      caseId
    }
  })
}

/** 恢复状态为 0 的用例为正常（1），POST body: { caseIds: number[] } */
export function restoreCases(caseIds) {
  const raw = Array.isArray(caseIds) ? caseIds : [caseIds]
  const caseIdsNorm = raw
    .map(id => Number(id))
    .filter(id => Number.isFinite(id) && id > 0)
  return request({
    url: '/case/restore',
    method: 'post',
    data: { caseIds: caseIdsNorm }
  })
}

/**
 * 根据手工用例生成 UI / 接口自动化脚本（字段均为驼峰）。
 * UI 类型返回 studio 跳转信息。
 */
export function generateCaseAutomation(data) {
  return request({
    url: '/case/generate-automation',
    method: 'post',
    data
  })
}

export function createApiAutoSession(data) {
  return request({ url: '/case/api-auto/session/create', method: 'post', data, timeout: 120000 })
}

export function getApiAutoSessionDetail(params) {
  return request({ url: '/case/api-auto/session/detail', method: 'get', params })
}

export function listApiAutoMockDocuments(params) {
  return request({ url: '/case/api-auto/mock-documents', method: 'get', params })
}

export function importApiAutoDoc(data) {
  return request({ url: '/case/api-auto/session/import-doc', method: 'post', data, timeout: 120000 })
}

export function listApiAutoOperations(params) {
  return request({ url: '/case/api-auto/session/operations', method: 'get', params })
}

export function addApiAutoStepsFromOperations(data) {
  return request({ url: '/case/api-auto/session/steps/from-operations', method: 'post', data })
}

export function addApiAutoStep(data) {
  return request({ url: '/case/api-auto/session/step/add', method: 'post', data })
}

export function updateApiAutoStep(data) {
  return request({ url: '/case/api-auto/session/step/update', method: 'post', data })
}

export function deleteApiAutoStep(data) {
  return request({ url: '/case/api-auto/session/step/delete', method: 'post', data })
}

export function moveApiAutoStep(data) {
  return request({ url: '/case/api-auto/session/step/move', method: 'post', data })
}

export function updateApiAutoSession(data) {
  return request({ url: '/case/api-auto/session/update', method: 'post', data })
}

export function debugApiAutoRequest(data) {
  return request({ url: '/case/api-auto/session/debug', method: 'post', data, timeout: 90000 })
}

export function previewApiAutoScript(params) {
  return request({ url: '/case/api-auto/session/script-preview', method: 'get', params })
}

export function saveApiAutoAsset(data) {
  return request({ url: '/case/api-auto/session/save-asset', method: 'post', data, timeout: 120000 })
}

export function createUiRecordSession(data) {
  return request({ url: '/case/ui-record/session/create', method: 'post', data, timeout: 120000 })
}

export function getUiRecordSessionDetail(params) {
  return request({ url: '/case/ui-record/session/detail', method: 'get', params })
}

export function getUiRecordFrame(params) {
  return request({ url: '/case/ui-record/session/frame', method: 'get', params, timeout: 30000 })
}

export function startUiRecordSession(data) {
  return request({ url: '/case/ui-record/session/start', method: 'post', data })
}

export function stopUiRecordSession(data) {
  return request({ url: '/case/ui-record/session/stop', method: 'post', data })
}

export function closeUiRecordSession(data) {
  return request({ url: '/case/ui-record/session/close', method: 'post', data })
}

export function inputUiRecordSession(data) {
  return request({ url: '/case/ui-record/session/input', method: 'post', data, timeout: 60000 })
}

export function getUiRecordSteps(params) {
  return request({ url: '/case/ui-record/session/steps', method: 'get', params })
}

export function putUiRecordSteps(data) {
  return request({ url: '/case/ui-record/session/steps', method: 'put', data })
}

export function assertUiRecordSession(data) {
  return request({ url: '/case/ui-record/session/assert', method: 'post', data })
}

export function deleteUiRecordStep(data) {
  return request({ url: '/case/ui-record/session/step/delete', method: 'post', data })
}

export function addUiRecordStep(data) {
  return request({ url: '/case/ui-record/session/step/add', method: 'post', data })
}

export function updateUiRecordStep(data) {
  return request({ url: '/case/ui-record/session/step/update', method: 'post', data })
}

export function moveUiRecordStep(data) {
  return request({ url: '/case/ui-record/session/step/move', method: 'post', data })
}

export function aiRefineUiRecordSession(data) {
  return request({ url: '/case/ui-record/session/ai-refine', method: 'post', data, timeout: 180000 })
}

export function replayUiRecordSession(data) {
  // prepare / step 单步较快；all 仍可能较长
  const mode = data && data.mode
  const timeout = mode === 'step' || mode === 'prepare' ? 90000 : 180000
  return request({ url: '/case/ui-record/session/replay', method: 'post', data, timeout })
}

export function saveUiRecordSession(data) {
  return request({ url: '/case/ui-record/session/save', method: 'post', data, timeout: 120000 })
}

export function exportUiRecordSession(data) {
  return request({ url: '/case/ui-record/session/export', method: 'post', data, timeout: 120000 })
}

export function getUiAutoAsset(params) {
  return request({ url: '/case/ui-record/asset', method: 'get', params })
}

export function createCaseSnapshot(projectId, caseId) {
  return request({
    url: '/case/snapshot/create',
    method: 'post',
    data: {
      project_id: projectId,
      case_id: caseId
    }
  })
}

export function getCaseSnapshotList(projectId, params) {
  return request({
    url: '/case/snapshot/list',
    method: 'get',
    params: Object.assign({ project_id: projectId, pageNo: 1, pageSize: 10 }, params || {})
  })
}

export function submitCaseReview(projectId, caseId, data) {
  return request({
    url: '/case/review/create',
    method: 'post',
    data: Object.assign({ project_id: projectId, case_id: caseId }, data)
  })
}

export function updateCaseReview(data) {
  return request({
    url: '/case/review/update',
    method: 'post',
    data
  })
}

export function getCaseReviewList(projectId, params) {
  return request({
    url: '/case/review/list',
    method: 'get',
    params: Object.assign({ project_id: projectId, pageNo: 1, pageSize: 10 }, params || {})
  })
}

// 用例导入
export function downloadCaseImportTemplate() {
  return request({
    url: '/import/template',
    method: 'get',
    responseType: 'blob'
  })
}

export function exportCaseExcel(productId, projectId, onDownloadProgress) {
  return request({
    url: '/case/export',
    method: 'get',
    params: { productId, projectId },
    responseType: 'blob',
    timeout: 180000,
    onDownloadProgress
  })
}

export function importCaseExcel(productId, projectId, file) {
  if (file === undefined) {
    file = projectId
    projectId = productId
    productId = ''
  }
  const formData = new FormData()
  // 后端从 request.form 读取产品与项目，保留旧调用兼容。
  if (productId) {
    formData.append('productId', productId)
  }
  formData.append('projectId', projectId)
  formData.append('file', file)
  return request({
    url: '/case/import',
    method: 'post',
    data: formData
  })
}
