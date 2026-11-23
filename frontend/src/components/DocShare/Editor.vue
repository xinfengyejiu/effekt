<template>
  <div class="page-wrap">
    <page-section :title="postId ? '编辑文档' : '写文档'">
      <template slot="extra">
        <el-button size="small" @click="$router.back()">返回</el-button>
        <el-button size="small" :loading="saving" @click="onSave(false)">保存草稿</el-button>
        <el-button type="primary" size="small" :loading="saving" @click="onSave(true)">保存并发布</el-button>
      </template>

      <el-form label-width="80px" size="small">
        <el-form-item label="标题" required>
          <el-input v-model="form.title" maxlength="256" show-word-limit placeholder="文档标题" />
        </el-form-item>
        <el-form-item label="摘要">
          <el-input v-model="form.summary" type="textarea" :rows="2" maxlength="512" show-word-limit placeholder="列表摘要" />
        </el-form-item>
        <el-form-item label="分类">
          <el-select v-model="form.category_id" clearable placeholder="选择分类" style="width:220px;">
            <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="标签">
          <el-input v-model="tagsText" placeholder="逗号分隔，如：演示,接口自动化" />
        </el-form-item>
        <el-form-item label="封面">
          <el-input v-model="form.cover_url" placeholder="封面图 URL，可上传后粘贴" style="width:60%;" />
          <el-upload
            action=""
            :show-file-list="false"
            :http-request="onUploadCover"
            accept="image/*"
            style="display:inline-block;margin-left:8px;"
          >
            <el-button size="mini">上传封面</el-button>
          </el-upload>
        </el-form-item>
        <el-form-item label="正文">
          <div class="editor-toolbar">
            <el-upload action="" :show-file-list="false" :http-request="onUploadInline" accept="image/*">
              <el-button size="mini">插入图片</el-button>
            </el-upload>
            <span class="tip">支持 Markdown：标题、列表、代码块、链接、图片</span>
          </div>
          <div class="editor-pane">
            <el-input
              v-model="form.content_md"
              type="textarea"
              :rows="22"
              class="md-input"
              placeholder="在此编写 Markdown..."
            />
            <div class="md-preview" v-html="previewHtml"></div>
          </div>
        </el-form-item>
      </el-form>
    </page-section>
  </div>
</template>

<script>
import PageSection from '@/components/TestPlatform/common/PageSection'
import { renderMarkdown } from '@/utils/simpleMarkdown'
import {
  getDocShareCategories,
  getDocSharePost,
  createDocSharePost,
  updateDocSharePost,
  publishDocSharePost,
  uploadDocShareImage
} from '@/api/docShareApi'

export default {
  name: 'DocShareEditor',
  components: { PageSection },
  data () {
    return {
      saving: false,
      postId: null,
      categories: [],
      tagsText: '',
      form: {
        title: '',
        summary: '',
        category_id: '',
        cover_url: '',
        content_md: ''
      }
    }
  },
  computed: {
    previewHtml () {
      return renderMarkdown(this.form.content_md || '')
    }
  },
  created () {
    const id = this.$route.params.id
    this.postId = id ? Number(id) : null
    this.loadCategories()
    if (this.postId) this.loadPost()
  },
  methods: {
    dataOf (res) { return (res && res.data) || res || {} },
    loadCategories () {
      getDocShareCategories().then(res => {
        const d = this.dataOf(res)
        this.categories = Array.isArray(d) ? d : (d.items || [])
      }).catch(() => {})
    },
    loadPost () {
      getDocSharePost(this.postId, { inc_view: 0 }).then(res => {
        const d = this.dataOf(res)
        this.form.title = d.title || ''
        this.form.summary = d.summary || ''
        this.form.category_id = d.category_id || ''
        this.form.cover_url = d.cover_url || ''
        this.form.content_md = d.content_md || ''
        this.tagsText = Array.isArray(d.tags) ? d.tags.join(',') : ''
      })
    },
    buildPayload () {
      return {
        title: this.form.title,
        summary: this.form.summary,
        category_id: this.form.category_id || null,
        cover_url: this.form.cover_url,
        content_md: this.form.content_md,
        tags: this.tagsText
      }
    },
    onSave (andPublish) {
      if (!this.form.title || !this.form.title.trim()) {
        this.$message.warning('请填写标题')
        return
      }
      this.saving = true
      const payload = this.buildPayload()
      const req = this.postId
        ? updateDocSharePost(this.postId, payload)
        : createDocSharePost(Object.assign({}, payload, { status: 'draft' }))
      req.then(res => {
        const d = this.dataOf(res)
        const id = this.postId || (d && d.id)
        this.postId = id
        if (andPublish) {
          return publishDocSharePost(id).then(() => {
            this.$message.success('已发布')
            this.$router.replace('/doc-share/post/' + id)
          })
        }
        this.$message.success('已保存')
        if (!this.$route.params.id) {
          this.$router.replace('/doc-share/edit/' + id)
        }
      }).finally(() => { this.saving = false })
    },
    insertAtCursor (text) {
      const cur = this.form.content_md || ''
      this.form.content_md = cur + (cur && !cur.endsWith('\n') ? '\n' : '') + text + '\n'
    },
    onUploadCover (req) {
      uploadDocShareImage(req.file).then(res => {
        const d = this.dataOf(res)
        this.form.cover_url = d.url
        this.$message.success('封面已上传')
      })
    },
    onUploadInline (req) {
      uploadDocShareImage(req.file).then(res => {
        const d = this.dataOf(res)
        this.insertAtCursor('![](' + d.url + ')')
        this.$message.success('图片已插入')
      })
    }
  }
}
</script>

<style scoped>
.editor-toolbar { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; }
.tip { color: #909399; font-size: 12px; }
.editor-pane {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  min-height: 480px;
}
.md-preview {
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  padding: 12px 14px;
  overflow: auto;
  background: #fafafa;
  line-height: 1.7;
  max-height: 640px;
}
.md-preview >>> pre {
  background: #2d2d2d;
  color: #f8f8f2;
  padding: 10px;
  border-radius: 4px;
  overflow: auto;
}
.md-preview >>> code {
  background: rgba(0,0,0,.06);
  padding: 1px 4px;
  border-radius: 3px;
}
@media (max-width: 960px) {
  .editor-pane { grid-template-columns: 1fr; }
}
</style>
