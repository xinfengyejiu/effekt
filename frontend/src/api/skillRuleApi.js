import request from '@/utils/request'

/** Skill */
export function getSkillList(params) {
  return request({ url: '/skill/list', method: 'get', params: params || {} })
}

export function getSkillTree(params) {
  return request({ url: '/skill/tree', method: 'get', params: Object.assign({ scope: 'global' }, params || {}) })
}

/** 上传全局 Skill 包：zip 或文件夹（webkitdirectory）；默认 scope=global */
export function uploadSkillPackage({ projectId, moduleId, scope, zipFile, files, relativePaths }) {
  const form = new FormData()
  form.append('scope', scope || 'global')
  if (projectId != null && projectId !== '' && (scope === 'project' || scope === 'all')) {
    form.append('projectId', projectId)
  }
  if (moduleId != null && moduleId !== '') form.append('moduleId', moduleId)
  if (zipFile) form.append('zip', zipFile)
  if (files && files.length) {
    files.forEach(f => form.append('files', f))
    form.append('relativePaths', JSON.stringify(relativePaths || files.map(f => f.webkitRelativePath || f.name)))
  }
  return request({
    url: '/skill/upload-package',
    method: 'post',
    data: form,
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}

export function getSkillDetail(skillId) {
  return request({ url: '/skill/detail', method: 'get', params: { skillId } })
}

export function createSkill(data) {
  return request({ url: '/skill/create', method: 'post', data })
}

export function updateSkill(data) {
  return request({ url: '/skill/update', method: 'post', data })
}

export function deleteSkill(skillId) {
  return request({ url: '/skill/delete', method: 'post', data: { skillId } })
}

/** Business rule */
export function getBusinessRuleList(params) {
  return request({ url: '/business-rule/list', method: 'get', params: params || {} })
}

export function getBusinessRuleDetail(ruleId) {
  return request({ url: '/business-rule/detail', method: 'get', params: { ruleId } })
}

export function createBusinessRule(data) {
  return request({ url: '/business-rule/create', method: 'post', data })
}

export function updateBusinessRule(data) {
  return request({ url: '/business-rule/update', method: 'post', data })
}

export function deleteBusinessRule(ruleId) {
  return request({ url: '/business-rule/delete', method: 'post', data: { ruleId } })
}
