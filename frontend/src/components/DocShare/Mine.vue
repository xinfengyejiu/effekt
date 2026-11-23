<template>
  <div class="page-wrap">
    <page-section title="我的文档">
      <template slot="extra">
        <el-button type="primary" size="small" @click="$router.push('/doc-share/edit')">写文档</el-button>
        <el-upload
          action=""
          :show-file-list="false"
          :http-request="onImportMd"
          accept=".md,.markdown,.txt"
          style="display:inline-block;margin:0 8px;"
        >
          <el-button size="small">导入 Markdown</el-button>
        </el-upload>
        <el-button size="small" @click="tab='favorites'; fetchList()">我的收藏</el-button>
        <el-button size="small" @click="$router.push('/doc-share/feed')">返回广场</el-button>
      </template>

      <el-radio-group v-model="tab" size="small" style="margin-bottom:12px;" @change="reload">
        <el-radio-button label="mine">我的文章</el-radio-button>
        <el-radio-button label="favorites">我的收藏</el-radio-button>
      </el-radio-group>

      <el-form v-if="tab==='mine'" :inline="true" size="small">
        <el-form-item label="状态">
          <el-select v-model="status" clearable placeholder="全部" style="width:140px;" @change="reload">
            <el-option label="草稿" value="draft" />
            <el-option label="已发布" value="published" />
            <el-option label="已下架" value="archived" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-input v-model="keyword" clearable placeholder="标题" style="width:200px;" @keyup.enter.native="reload" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="reload">查询</el-button>
        </el-form-item>
      </el-form>

      <el-table v-loading="loading" :data="rows" border>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="title" label="标题" min-width="200" show-overflow-tooltip />
        <el-table-column label="状态" width="100">
          <template slot-scope="scope">
            <el-tag v-if="scope.row.status==='published'" type="success" size="mini">已发布</el-tag>
            <el-tag v-else-if="scope.row.status==='archived'" type="info" size="mini">已下架</el-tag>
            <el-tag v-else size="mini">草稿</el-tag>
          </template>
        </el-table-column>
        <el-table-column prop="view_count" label="浏览" width="80" />
        <el-table-column prop="updated_time" label="更新时间" width="170" />
        <el-table-column label="操作" width="280" fixed="right">
          <template slot-scope="scope">
            <el-button type="text" @click="goDetail(scope.row.id)">查看</el-button>
            <el-button v-if="tab==='mine'" type="text" @click="goEdit(scope.row.id)">编辑</el-button>
            <el-button v-if="tab==='mine' && scope.row.status!=='published'" type="text" @click="onPublish(scope.row)">发布</el-button>
            <el-button v-if="tab==='mine' && scope.row.status==='published'" type="text" @click="onArchive(scope.row)">下架</el-button>
            <el-button v-if="tab==='mine'" type="text" style="color:#f56c6c;" @click="onDelete(scope.row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pager">
        <el-pagination
          background
          layout="total, prev, pager, next"
          :current-page="pageNo"
          :page-size="pageSize"
          :total="total"
          @current-change="p => { pageNo = p; fetchList() }"
        />
      </div>
    </page-section>
  </div>
</template>

<script>
import PageSection from '@/components/TestPlatform/common/PageSection'
import {
  getDocShareMine,
  getDocShareFavorites,
  publishDocSharePost,
  archiveDocSharePost,
  deleteDocSharePost,
  importDocShareMarkdown
} from '@/api/docShareApi'

export default {
  name: 'DocShareMine',
  components: { PageSection },
  data () {
    return {
      loading: false,
      tab: 'mine',
      rows: [],
      total: 0,
      pageNo: 1,
      pageSize: 20,
      status: '',
      keyword: ''
    }
  },
  created () {
    if (this.$route.query.tab === 'favorites') this.tab = 'favorites'
    this.fetchList()
  },
  methods: {
    dataOf (res) { return (res && res.data) || res || {} },
    reload () {
      this.pageNo = 1
      this.fetchList()
    },
    fetchList () {
      this.loading = true
      const req = this.tab === 'favorites'
        ? getDocShareFavorites({ page_no: this.pageNo, page_size: this.pageSize })
        : getDocShareMine({
          page_no: this.pageNo,
          page_size: this.pageSize,
          status: this.status || undefined,
          keyword: this.keyword || undefined
        })
      req.then(res => {
        const d = this.dataOf(res)
        this.rows = d.items || []
        this.total = d.total || 0
      }).finally(() => { this.loading = false })
    },
    goDetail (id) { this.$router.push('/doc-share/post/' + id) },
    goEdit (id) { this.$router.push('/doc-share/edit/' + id) },
    onPublish (row) {
      publishDocSharePost(row.id).then(() => {
        this.$message.success('已发布')
        this.fetchList()
      })
    },
    onArchive (row) {
      this.$confirm('确认下架该文档？', '提示').then(() => {
        return archiveDocSharePost(row.id)
      }).then(() => {
        this.$message.success('已下架')
        this.fetchList()
      }).catch(() => {})
    },
    onDelete (row) {
      this.$confirm('确认删除该文档？', '提示', { type: 'warning' }).then(() => {
        return deleteDocSharePost(row.id)
      }).then(() => {
        this.$message.success('已删除')
        this.fetchList()
      }).catch(() => {})
    },
    onImportMd (req) {
      const file = req.file
      const reader = new FileReader()
      reader.onload = () => {
        importDocShareMarkdown({
          filename: file.name,
          content_md: reader.result
        }).then(res => {
          const d = this.dataOf(res)
          this.$message.success('导入成功，已存为草稿')
          if (d && d.id) this.$router.push('/doc-share/edit/' + d.id)
          else this.fetchList()
        })
      }
      reader.readAsText(file, 'utf-8')
    }
  }
}
</script>

<style scoped>
.pager { margin-top: 16px; text-align: right; }
</style>
