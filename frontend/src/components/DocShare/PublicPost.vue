<template>
  <div class="public-wrap">
    <div class="public-card" v-loading="loading">
      <div v-if="error" class="error">
        <h2>无法打开分享</h2>
        <p>{{ error }}</p>
        <el-button type="primary" size="small" @click="goHome">进入效能平台</el-button>
      </div>
      <div v-else>
        <div class="brand">效能平台 · 文档分享</div>
        <h1 class="title">{{ post.title }}</h1>
        <div class="meta">
          <span>{{ post.author_name }}</span>
          <span>{{ post.published_at || post.created_time }}</span>
          <span v-if="post.category_name">{{ post.category_name }}</span>
          <span>浏览 {{ post.view_count || 0 }}</span>
        </div>
        <p v-if="post.summary" class="summary">{{ post.summary }}</p>
        <div class="content md-body" v-html="contentHtml"></div>
        <div class="footer">只读演示外链 · 登录平台可评论与收藏</div>
      </div>
    </div>
  </div>
</template>

<script>
import { renderMarkdown } from '@/utils/simpleMarkdown'
import { getPublicDocSharePost } from '@/api/docShareApi'

export default {
  name: 'DocSharePublicPost',
  data () {
    return {
      loading: false,
      post: {},
      error: ''
    }
  },
  computed: {
    contentHtml () {
      return renderMarkdown(this.post.content_md || '')
    }
  },
  created () {
    this.load()
  },
  methods: {
    load () {
      const token = this.$route.params.token
      if (!token) {
        this.error = '无效链接'
        return
      }
      this.loading = true
      getPublicDocSharePost(token).then(res => {
        this.post = (res && res.data) || {}
        document.title = (this.post.title || '文档分享') + ' · 效能平台'
      }).catch(err => {
        this.error = (err && err.message) || '分享不存在或已关闭'
      }).finally(() => { this.loading = false })
    },
    goHome () {
      this.$router.push('/Login')
    }
  }
}
</script>

<style scoped>
.public-wrap {
  min-height: 100vh;
  background: linear-gradient(180deg, #f3f6fb 0%, #eef2f7 100%);
  padding: 32px 16px 48px;
}
.public-card {
  max-width: 860px;
  margin: 0 auto;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 8px 28px rgba(15, 23, 42, .08);
  padding: 28px 28px 36px;
}
.brand { color: #64748b; font-size: 13px; margin-bottom: 8px; }
.title { margin: 0 0 12px; font-size: 28px; line-height: 1.35; color: #0f172a; }
.meta { display: flex; gap: 12px; flex-wrap: wrap; color: #94a3b8; font-size: 13px; margin-bottom: 14px; }
.summary {
  background: #f8fafc;
  border-left: 3px solid #3b82f6;
  padding: 10px 12px;
  color: #475569;
  margin-bottom: 18px;
}
.content { line-height: 1.8; color: #1e293b; min-height: 120px; }
.md-body >>> pre {
  background: #0f172a;
  color: #e2e8f0;
  padding: 12px;
  border-radius: 6px;
  overflow: auto;
}
.md-body >>> img { max-width: 100%; border-radius: 6px; }
.footer { margin-top: 28px; padding-top: 14px; border-top: 1px solid #e2e8f0; color: #94a3b8; font-size: 12px; }
.error { text-align: center; padding: 48px 12px; color: #64748b; }
</style>
