<template>
  <div class="page-wrap" v-loading="loading">
    <page-section :title="post.title || '文档详情'">
      <template slot="extra">
        <el-button size="small" @click="$router.push('/doc-share/feed')">广场</el-button>
        <el-button v-if="post.can_edit" size="small" @click="$router.push('/doc-share/edit/' + post.id)">编辑</el-button>
        <el-button v-if="post.can_edit && post.status==='published'" size="small" type="primary" @click="onShare">生成外链</el-button>
        <el-button v-if="post.can_edit && post.share_enabled" size="small" @click="onDisableShare">关闭外链</el-button>
        <el-button v-if="canModerate" size="small" @click="onPin">{{ post.is_pinned ? '取消置顶' : '置顶' }}</el-button>
        <el-button v-if="canModerate" size="small" @click="onFeature">{{ post.is_featured ? '取消精华' : '设为精华' }}</el-button>
      </template>

      <div class="meta">
        <el-tag v-if="post.status==='published'" size="mini" type="success">已发布</el-tag>
        <el-tag v-else-if="post.status==='archived'" size="mini" type="info">已下架</el-tag>
        <el-tag v-else size="mini">草稿</el-tag>
        <el-tag v-if="post.category_name" size="mini">{{ post.category_name }}</el-tag>
        <span>{{ post.author_name }}</span>
        <span>{{ post.published_at || post.created_time }}</span>
        <span>浏览 {{ post.view_count || 0 }}</span>
        <span>点赞 {{ post.like_count || 0 }}</span>
      </div>

      <p v-if="post.summary" class="summary">{{ post.summary }}</p>

      <div class="actions">
        <el-button size="mini" :type="post.liked ? 'primary' : 'default'" @click="onLike">{{ post.liked ? '已赞' : '点赞' }}</el-button>
        <el-button size="mini" :type="post.favorited ? 'warning' : 'default'" @click="onFavorite">{{ post.favorited ? '已收藏' : '收藏' }}</el-button>
        <el-input v-if="shareUrl" v-model="shareUrl" size="mini" style="width:420px;margin-left:8px;" readonly>
          <el-button slot="append" @click="copyShare">复制</el-button>
        </el-input>
      </div>

      <div class="content md-body" v-html="contentHtml"></div>

      <div class="comments">
        <h4>评论（{{ comments.length }}）</h4>
        <el-input
          v-model="commentText"
          type="textarea"
          :rows="3"
          maxlength="2000"
          show-word-limit
          placeholder="写下你的想法"
        />
        <div style="margin-top:8px;">
          <el-button type="primary" size="mini" :loading="commenting" @click="onComment">发表评论</el-button>
        </div>
        <div v-for="c in comments" :key="c.id" class="comment-item">
          <div class="c-meta">
            <strong>{{ c.user_name || '用户' }}</strong>
            <span>{{ c.created_time }}</span>
            <el-button type="text" style="color:#f56c6c;" @click="onDeleteComment(c)">删除</el-button>
          </div>
          <div class="c-body">{{ c.content }}</div>
        </div>
      </div>
    </page-section>
  </div>
</template>

<script>
import PageSection from '@/components/TestPlatform/common/PageSection'
import { renderMarkdown } from '@/utils/simpleMarkdown'
import {
  getDocSharePost,
  enableDocShareLink,
  disableDocShareLink,
  pinDocSharePost,
  featureDocSharePost,
  toggleDocShareLike,
  toggleDocShareFavorite,
  getDocShareComments,
  addDocShareComment,
  deleteDocShareComment
} from '@/api/docShareApi'

export default {
  name: 'DocSharePostDetail',
  components: { PageSection },
  data () {
    return {
      loading: false,
      post: {},
      shareUrl: '',
      comments: [],
      commentText: '',
      commenting: false,
      canModerate: false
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
    dataOf (res) { return (res && res.data) || res || {} },
    load () {
      const id = this.$route.params.id
      this.loading = true
      getDocSharePost(id).then(res => {
        this.post = this.dataOf(res) || {}
        if (this.post.share_enabled && this.post.share_token) {
          this.shareUrl = window.location.origin + '/share/p/' + this.post.share_token
        }
        this.loadComments()
      }).finally(() => { this.loading = false })
      try {
        const menus = JSON.parse(localStorage.getItem('userMenus') || '[]')
        // 简单：有分类管理菜单的角色通常也有 moderate；否则点按钮时后端校验
        this.canModerate = JSON.stringify(menus).indexOf('doc_share:post:moderate') >= 0 ||
          JSON.stringify(menus).indexOf('doc_share_categories') >= 0
      } catch (e) {
        this.canModerate = false
      }
    },
    loadComments () {
      if (!this.post.id) return
      getDocShareComments(this.post.id).then(res => {
        const d = this.dataOf(res)
        this.comments = d.items || []
      }).catch(() => {})
    },
    onShare () {
      enableDocShareLink(this.post.id, { refresh: false }).then(res => {
        const d = this.dataOf(res)
        this.post.share_enabled = 1
        this.post.share_token = d.share_token
        this.shareUrl = window.location.origin + (d.share_path || ('/share/p/' + d.share_token))
        this.$message.success('外链已生成')
      })
    },
    onDisableShare () {
      disableDocShareLink(this.post.id).then(() => {
        this.post.share_enabled = 0
        this.shareUrl = ''
        this.$message.success('已关闭外链')
      })
    },
    copyShare () {
      if (!this.shareUrl) return
      const input = document.createElement('input')
      input.value = this.shareUrl
      document.body.appendChild(input)
      input.select()
      document.execCommand('copy')
      document.body.removeChild(input)
      this.$message.success('已复制外链')
    },
    onLike () {
      toggleDocShareLike(this.post.id).then(res => {
        const d = this.dataOf(res)
        this.post.liked = d.liked
        this.post.like_count = d.like_count
      })
    },
    onFavorite () {
      toggleDocShareFavorite(this.post.id).then(res => {
        const d = this.dataOf(res)
        this.post.favorited = d.favorited
        this.$message.success(d.favorited ? '已收藏' : '已取消收藏')
      })
    },
    onPin () {
      pinDocSharePost(this.post.id, !this.post.is_pinned).then(res => {
        const d = this.dataOf(res)
        this.post.is_pinned = d.is_pinned
        this.$message.success('已更新置顶')
      })
    },
    onFeature () {
      featureDocSharePost(this.post.id, !this.post.is_featured).then(res => {
        const d = this.dataOf(res)
        this.post.is_featured = d.is_featured
        this.$message.success('已更新精华')
      })
    },
    onComment () {
      if (!this.commentText.trim()) {
        this.$message.warning('请输入评论')
        return
      }
      this.commenting = true
      addDocShareComment(this.post.id, { content: this.commentText }).then(() => {
        this.commentText = ''
        this.$message.success('已发表')
        this.loadComments()
      }).finally(() => { this.commenting = false })
    },
    onDeleteComment (c) {
      this.$confirm('删除该评论？', '提示').then(() => {
        return deleteDocShareComment(c.id)
      }).then(() => {
        this.$message.success('已删除')
        this.loadComments()
      }).catch(() => {})
    }
  }
}
</script>

<style scoped>
.meta { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; color: #909399; font-size: 13px; margin-bottom: 10px; }
.summary { color: #606266; background: #f5f7fa; padding: 10px 12px; border-radius: 6px; }
.actions { margin: 12px 0 18px; display: flex; align-items: center; flex-wrap: wrap; }
.content { line-height: 1.75; min-height: 120px; }
.md-body >>> pre {
  background: #2d2d2d;
  color: #f8f8f2;
  padding: 10px;
  border-radius: 4px;
  overflow: auto;
}
.md-body >>> img { max-width: 100%; }
.comments { margin-top: 28px; border-top: 1px solid #ebeef5; padding-top: 16px; }
.comment-item { padding: 12px 0; border-bottom: 1px dashed #ebeef5; }
.c-meta { display: flex; gap: 12px; align-items: center; font-size: 12px; color: #909399; }
.c-body { margin-top: 6px; white-space: pre-wrap; color: #303133; }
</style>
