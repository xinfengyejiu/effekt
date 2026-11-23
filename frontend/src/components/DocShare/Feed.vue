<template>
  <div class="page-wrap">
    <page-section title="分享广场">
      <template slot="extra">
        <el-button type="primary" size="small" @click="$router.push('/doc-share/edit')">写文档</el-button>
        <el-button size="small" @click="$router.push('/doc-share/mine')">我的文档</el-button>
        <el-button size="small" @click="fetchList">刷新</el-button>
      </template>

      <div class="demo-banner">
        <div class="demo-title">演示怎么走（30 秒）</div>
        <ol class="demo-steps">
          <li>点下方任意「【演示】」文档进入详情</li>
          <li>点「生成外链」→「复制」</li>
          <li>用无痕窗口打开外链（未登录也能看）</li>
        </ol>
        <div class="demo-actions">
          <el-button type="primary" size="mini" :disabled="!firstDemoId" @click="goDetail(firstDemoId)">打开演示文档</el-button>
          <el-button size="mini" :disabled="!publicDemoUrl" @click="openPublicDemo">打开匿名外链</el-button>
          <el-button size="mini" @click="$router.push('/doc-share/edit')">自己写一篇</el-button>
        </div>
        <div v-if="publicDemoUrl" class="demo-link">外链：{{ publicDemoUrl }}</div>
      </div>

      <el-form :inline="true" size="small" class="filter-form">
        <el-form-item label="分类">
          <el-select v-model="query.category_id" clearable placeholder="全部分类" style="width:160px;" @change="reload">
            <el-option v-for="c in categories" :key="c.id" :label="c.name" :value="c.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="标签">
          <el-input v-model="query.tag" clearable placeholder="标签" style="width:140px;" @keyup.enter.native="reload" />
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="query.keyword" clearable placeholder="标题/摘要" style="width:200px;" @keyup.enter.native="reload" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="reload">查询</el-button>
        </el-form-item>
      </el-form>

      <div v-loading="loading" class="card-list">
        <div v-if="!rows.length && !loading" class="empty">暂无已发布文档</div>
        <div v-for="row in rows" :key="row.id" class="post-card" @click="goDetail(row.id)">
          <div class="meta">
            <el-tag v-if="row.is_pinned" size="mini" type="danger">置顶</el-tag>
            <el-tag v-if="row.is_featured" size="mini" type="warning">精华</el-tag>
            <el-tag v-if="row.category_name" size="mini">{{ row.category_name }}</el-tag>
            <span class="author">{{ row.author_name || '匿名' }}</span>
            <span class="time">{{ row.published_at || row.created_time }}</span>
          </div>
          <h3 class="title">{{ row.title }}</h3>
          <p class="summary">{{ row.summary || '暂无摘要' }}</p>
          <div class="footer">
            <span>浏览 {{ row.view_count || 0 }}</span>
            <span>点赞 {{ row.like_count || 0 }}</span>
            <span v-if="row.tags && row.tags.length">标签：{{ (row.tags || []).join('、') }}</span>
          </div>
        </div>
      </div>

      <div class="pager">
        <el-pagination
          background
          layout="total, prev, pager, next"
          :current-page="pageNo"
          :page-size="pageSize"
          :total="total"
          @current-change="onPage"
        />
      </div>
    </page-section>
  </div>
</template>

<script>
import PageSection from '@/components/TestPlatform/common/PageSection'
import { getDocShareCategories, getDocShareFeed, getDocSharePost, enableDocShareLink } from '@/api/docShareApi'

export default {
  name: 'DocShareFeed',
  components: { PageSection },
  data () {
    return {
      loading: false,
      rows: [],
      total: 0,
      pageNo: 1,
      pageSize: 12,
      categories: [],
      query: { category_id: '', tag: '', keyword: '' },
      firstDemoId: null,
      publicDemoUrl: ''
    }
  },
  created () {
    this.loadCategories()
    this.fetchList()
  },
  methods: {
    dataOf (res) { return (res && res.data) || res || {} },
    loadCategories () {
      getDocShareCategories().then(res => {
        const d = this.dataOf(res)
        this.categories = Array.isArray(d) ? d : (d.items || [])
      }).catch(() => {})
    },
    reload () {
      this.pageNo = 1
      this.fetchList()
    },
    onPage (p) {
      this.pageNo = p
      this.fetchList()
    },
    fetchList () {
      this.loading = true
      getDocShareFeed({
        page_no: this.pageNo,
        page_size: this.pageSize,
        category_id: this.query.category_id || undefined,
        tag: this.query.tag || undefined,
        keyword: this.query.keyword || undefined
      }).then(res => {
        const d = this.dataOf(res)
        this.rows = d.items || []
        this.total = d.total || 0
        const demo = (this.rows || []).find(r => String(r.title || '').indexOf('【演示】') === 0) || this.rows[0]
        this.firstDemoId = demo ? demo.id : null
        if (this.firstDemoId) this.ensurePublicDemo(this.firstDemoId)
      }).finally(() => { this.loading = false })
    },
    ensurePublicDemo (id) {
      getDocSharePost(id, { inc_view: 0 }).then(res => {
        const d = this.dataOf(res)
        if (d.share_enabled && d.share_token) {
          this.publicDemoUrl = window.location.origin + '/share/p/' + d.share_token
          return null
        }
        if (!d.can_edit) return null
        return enableDocShareLink(id, { refresh: false })
      }).then(res => {
        if (!res) return
        const d = this.dataOf(res)
        if (d && d.share_token) {
          this.publicDemoUrl = window.location.origin + (d.share_path || ('/share/p/' + d.share_token))
        }
      }).catch(() => {})
    },
    openPublicDemo () {
      if (!this.publicDemoUrl) return
      window.open(this.publicDemoUrl, '_blank')
    },
    goDetail (id) {
      if (!id) return
      this.$router.push({ path: '/doc-share/post/' + id })
    }
  }
}
</script>

<style scoped>
.demo-banner {
  margin-bottom: 14px;
  padding: 14px 16px;
  border-radius: 8px;
  background: linear-gradient(135deg, #eff6ff 0%, #f8fafc 100%);
  border: 1px solid #dbeafe;
}
.demo-title { font-weight: 600; color: #1e40af; margin-bottom: 6px; }
.demo-steps { margin: 0 0 10px 18px; color: #334155; font-size: 13px; line-height: 1.7; }
.demo-actions { display: flex; gap: 8px; flex-wrap: wrap; }
.demo-link { margin-top: 8px; font-size: 12px; color: #64748b; word-break: break-all; }
.filter-form { margin-bottom: 8px; }
.card-list { min-height: 200px; }
.empty { color: #909399; padding: 40px 0; text-align: center; }
.post-card {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 14px 16px;
  margin-bottom: 12px;
  cursor: pointer;
  background: #fff;
  transition: box-shadow .15s;
}
.post-card:hover { box-shadow: 0 2px 10px rgba(0,0,0,.06); }
.meta { display: flex; gap: 8px; align-items: center; flex-wrap: wrap; font-size: 12px; color: #909399; }
.title { margin: 8px 0 6px; font-size: 18px; color: #303133; }
.summary { margin: 0; color: #606266; font-size: 14px; line-height: 1.6; }
.footer { margin-top: 10px; display: flex; gap: 16px; font-size: 12px; color: #909399; }
.pager { margin-top: 16px; text-align: right; }
</style>
