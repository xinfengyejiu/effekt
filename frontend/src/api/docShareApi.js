import request from '@/utils/request'
import axios from 'axios'

export function getDocShareCategories (params) {
  return request({ url: '/doc-share/categories', method: 'get', params: params || {} })
}

export function createDocShareCategory (data) {
  return request({ url: '/doc-share/categories', method: 'post', data })
}

export function updateDocShareCategory (id, data) {
  return request({ url: '/doc-share/categories/' + id, method: 'put', data })
}

export function deleteDocShareCategory (id) {
  return request({ url: '/doc-share/categories/' + id, method: 'delete' })
}

export function getDocShareFeed (params) {
  return request({
    url: '/doc-share/posts',
    method: 'get',
    params: Object.assign({ page_no: 1, page_size: 20 }, params || {})
  })
}

export function getDocShareMine (params) {
  return request({
    url: '/doc-share/posts/mine',
    method: 'get',
    params: Object.assign({ page_no: 1, page_size: 20 }, params || {})
  })
}

export function getDocShareFavorites (params) {
  return request({
    url: '/doc-share/posts/favorites',
    method: 'get',
    params: Object.assign({ page_no: 1, page_size: 20 }, params || {})
  })
}

export function getDocSharePost (id, params) {
  return request({
    url: '/doc-share/posts/' + id,
    method: 'get',
    params: Object.assign({ inc_view: 1 }, params || {})
  })
}

export function createDocSharePost (data) {
  return request({ url: '/doc-share/posts', method: 'post', data })
}

export function updateDocSharePost (id, data) {
  return request({ url: '/doc-share/posts/' + id, method: 'put', data })
}

export function publishDocSharePost (id) {
  return request({ url: '/doc-share/posts/' + id + '/publish', method: 'post' })
}

export function archiveDocSharePost (id) {
  return request({ url: '/doc-share/posts/' + id + '/archive', method: 'post' })
}

export function deleteDocSharePost (id) {
  return request({ url: '/doc-share/posts/' + id, method: 'delete' })
}

export function pinDocSharePost (id, pinned) {
  return request({ url: '/doc-share/posts/' + id + '/pin', method: 'post', data: { pinned: !!pinned } })
}

export function featureDocSharePost (id, featured) {
  return request({ url: '/doc-share/posts/' + id + '/feature', method: 'post', data: { featured: !!featured } })
}

export function enableDocShareLink (id, data) {
  return request({ url: '/doc-share/posts/' + id + '/share', method: 'post', data: data || {} })
}

export function disableDocShareLink (id) {
  return request({ url: '/doc-share/posts/' + id + '/share/disable', method: 'post' })
}

export function uploadDocShareImage (file) {
  const form = new FormData()
  form.append('file', file)
  return request({
    url: '/doc-share/upload',
    method: 'post',
    data: form,
    headers: { 'Content-Type': 'multipart/form-data' }
  })
}

export function importDocShareMarkdown (data) {
  return request({ url: '/doc-share/import-md', method: 'post', data })
}

export function getDocShareComments (postId) {
  return request({ url: '/doc-share/posts/' + postId + '/comments', method: 'get' })
}

export function addDocShareComment (postId, data) {
  return request({ url: '/doc-share/posts/' + postId + '/comments', method: 'post', data })
}

export function deleteDocShareComment (commentId) {
  return request({ url: '/doc-share/comments/' + commentId, method: 'delete' })
}

export function toggleDocShareLike (postId) {
  return request({ url: '/doc-share/posts/' + postId + '/like', method: 'post' })
}

export function toggleDocShareFavorite (postId) {
  return request({ url: '/doc-share/posts/' + postId + '/favorite', method: 'post' })
}

/** 匿名外链：不走带鉴权拦截器的 request，避免未登录被踢去登录页 */
export function getPublicDocSharePost (token) {
  return axios.get('/it/api/public/doc-share/' + encodeURIComponent(token)).then(res => {
    const data = (res && res.data) || {}
    if (data.success === false || (data.code !== undefined && data.code !== 20000)) {
      return Promise.reject(new Error(data.message || '分享不可用'))
    }
    return data
  })
}
