<template>
  <div class="page-wrap performance-page">
    <page-section title="监控源管理">
      <template slot="extra">
        <el-button size="small" type="primary" :disabled="!selectedProjectId" @click="openCreate">新增监控源</el-button>
      </template>
      <el-form :inline="true" :model="queryForm" size="small" @submit.native.prevent>
        <el-form-item label="产品">
          <el-select v-model="selectedProductId" clearable filterable placeholder="请选择产品" style="width:180px;" @change="handleProductChange">
            <el-option v-for="item in productOptions" :key="item.id" :label="item.name" :value="String(item.id)" />
          </el-select>
        </el-form-item>
        <el-form-item label="项目">
          <el-select v-model="selectedProjectId" clearable filterable :disabled="!selectedProductId" placeholder="请选择项目" style="width:200px;" @change="handleProjectChange">
            <el-option v-for="item in projectOptions" :key="item.id" :label="item.name" :value="String(item.id)" />
          </el-select>
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="queryForm.sourceType" clearable placeholder="全部" style="width:140px;">
            <el-option label="服务器 Agent" value="server_agent" />
            <el-option label="Redis 缓存" value="redis" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model.trim="queryForm.keyword" clearable placeholder="监控源名称" @keyup.enter.native="fetchList" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :disabled="!selectedProjectId" @click="fetchList">查询</el-button>
          <el-button @click="resetQuery">重置</el-button>
        </el-form-item>
      </el-form>

      <el-alert
        title="监控源是被测侧观测对象（应用机 / Redis），与「测试机资源池」施压机不同。服务器源 endpoint 指向 Agent 根地址或完整 /info URL。"
        type="info"
        :closable="false"
        show-icon
        style="margin-top: 8px;"
      />

      <el-table v-loading="loading" :data="rows" border style="width:100%; margin-top:12px;">
        <el-table-column prop="name" label="名称" min-width="140" />
        <el-table-column label="类型" width="120">
          <template slot-scope="scope">{{ typeText(scope.row) }}</template>
        </el-table-column>
        <el-table-column label="环境" width="90">
          <template slot-scope="scope">{{ scope.row.env_code || scope.row.envCode || '-' }}</template>
        </el-table-column>
        <el-table-column prop="endpoint" label="Endpoint" min-width="220" show-overflow-tooltip />
        <el-table-column label="启用" width="80">
          <template slot-scope="scope">
            <el-tag size="mini" :type="Number(scope.row.enabled) === 1 ? 'success' : 'info'">{{ Number(scope.row.enabled) === 1 ? '是' : '否' }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="更新时间" min-width="160">
          <template slot-scope="scope">{{ scope.row.updated_time || scope.row.updatedTime || '-' }}</template>
        </el-table-column>
        <el-table-column label="操作" width="160" fixed="right">
          <template slot-scope="scope">
            <el-button type="text" @click="openEdit(scope.row)">编辑</el-button>
            <el-button type="text" class="danger-text" @click="deleteRow(scope.row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
      <div class="pager-wrap">
        <el-pagination background layout="total, sizes, prev, pager, next, jumper" :current-page="pageNo" :page-size="pageSize" :page-sizes="[10,20,50,100]" :total="total" @size-change="handleSizeChange" @current-change="handleCurrentChange" />
      </div>
    </page-section>

    <el-dialog :title="dialogMode === 'create' ? '新增监控源' : '编辑监控源'" :visible.sync="dialogVisible" width="620px" @close="resetForm">
      <el-form ref="form" :model="form" :rules="rules" label-width="110px" size="small">
        <el-form-item label="名称" prop="name"><el-input v-model.trim="form.name" maxlength="128" /></el-form-item>
        <el-form-item label="类型" prop="sourceType">
          <el-select v-model="form.sourceType" style="width:100%;" :disabled="dialogMode === 'edit'">
            <el-option label="服务器 Agent" value="server_agent" />
            <el-option label="Redis 缓存" value="redis" />
          </el-select>
        </el-form-item>
        <el-form-item label="环境编码"><el-input v-model.trim="form.envCode" maxlength="32" placeholder="dev/st/pre/prod" /></el-form-item>
        <el-form-item label="Endpoint" prop="endpoint">
          <el-input v-model.trim="form.endpoint" maxlength="512" :placeholder="endpointPlaceholder" />
        </el-form-item>
        <template v-if="form.sourceType === 'server_agent'">
          <el-form-item label="Agent Token"><el-input v-model.trim="form.token" maxlength="256" show-password placeholder="可选 Bearer Token" /></el-form-item>
        </template>
        <template v-else>
          <el-form-item label="Redis Host"><el-input v-model.trim="form.redisHost" maxlength="128" placeholder="也可只填 Endpoint" /></el-form-item>
          <el-form-item label="端口"><el-input-number v-model="form.redisPort" :min="1" :max="65535" /></el-form-item>
          <el-form-item label="DB"><el-input-number v-model="form.redisDb" :min="0" :max="255" /></el-form-item>
          <el-form-item label="密码"><el-input v-model.trim="form.redisPassword" maxlength="256" show-password placeholder="留空表示不修改/无密码" /></el-form-item>
        </template>
        <el-form-item label="超时(秒)"><el-input-number v-model="form.timeout" :min="1" :max="60" /></el-form-item>
        <el-form-item label="启用"><el-switch v-model="form.enabled" :active-value="1" :inactive-value="0" /></el-form-item>
      </el-form>
      <span slot="footer">
        <el-button size="small" @click="dialogVisible = false">取消</el-button>
        <el-button size="small" type="primary" :loading="submitting" @click="submitForm">确定</el-button>
      </span>
    </el-dialog>
  </div>
</template>

<script>
import PageSection from '@/components/TestPlatform/common/PageSection'
import { getProductList } from '@/api/productApi'
import { getProjectList } from '@/api/projectApi'
import {
  createPerformanceMonitorSource,
  deletePerformanceMonitorSource,
  getPerformanceMonitorSourceList,
  updatePerformanceMonitorSource
} from '@/api/performanceApi'

const defaultForm = () => ({
  id: '',
  name: '',
  sourceType: 'server_agent',
  envCode: 'st',
  endpoint: '',
  token: '',
  redisHost: '',
  redisPort: 6379,
  redisDb: 0,
  redisPassword: '',
  timeout: 5,
  enabled: 1
})

export default {
  name: 'PerformanceMonitorSourceList',
  components: { PageSection },
  data() {
    return {
      loading: false,
      submitting: false,
      dialogVisible: false,
      dialogMode: 'create',
      rows: [],
      total: 0,
      pageNo: 1,
      pageSize: 20,
      productOptions: [],
      projectOptions: [],
      selectedProductId: '',
      selectedProjectId: '',
      queryForm: { sourceType: '', keyword: '' },
      form: defaultForm(),
      rules: {
        name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
        sourceType: [{ required: true, message: '请选择类型', trigger: 'change' }],
        endpoint: [{ required: true, message: '请输入 Endpoint', trigger: 'blur' }]
      }
    }
  },
  computed: {
    endpointPlaceholder() {
      if (this.form.sourceType === 'redis') return 'redis://host:6379/0 或 host:6379'
      return 'http://host:port 或完整 .../monitor-agent/info'
    }
  },
  created() {
    this.loadProductOptions()
  },
  methods: {
    listOf(res) {
      const d = res && res.data ? res.data : res || {}
      return { rows: d.items || d.list || d.data || [], total: d.total || d.totalCount || 0 }
    },
    typeText(row) {
      const t = row.source_type || row.sourceType
      if (t === 'server_agent') return '服务器 Agent'
      if (t === 'redis') return 'Redis'
      return t || '-'
    },
    loadProductOptions() {
      return getProductList({ pageNo: 1, pageSize: 1000, status: 1 }).then(res => {
        const d = res && res.data ? res.data : res || {}
        this.productOptions = d.items || d.list || d.data || []
      }).catch(() => { this.productOptions = [] })
    },
    loadProjectOptions(productId) {
      if (!productId) {
        this.projectOptions = []
        return Promise.resolve()
      }
      return getProjectList({ pageNo: 1, pageSize: 1000, status: 1, productId }).then(res => {
        const d = res && res.data ? res.data : res || {}
        this.projectOptions = d.items || d.list || d.data || []
      }).catch(() => { this.projectOptions = [] })
    },
    handleProductChange(val) {
      this.selectedProjectId = ''
      this.rows = []
      this.total = 0
      this.loadProjectOptions(val)
    },
    handleProjectChange() {
      this.pageNo = 1
      this.fetchList()
    },
    fetchList() {
      if (!this.selectedProjectId) {
        this.rows = []
        this.total = 0
        return
      }
      this.loading = true
      getPerformanceMonitorSourceList({
        projectId: Number(this.selectedProjectId),
        productId: this.selectedProductId ? Number(this.selectedProductId) : undefined,
        sourceType: this.queryForm.sourceType || undefined,
        keyword: this.queryForm.keyword || undefined,
        pageNo: this.pageNo,
        pageSize: this.pageSize
      }).then(res => {
        const d = this.listOf(res)
        this.rows = d.rows
        this.total = d.total || this.rows.length
      }).catch(() => {
        this.rows = []
        this.total = 0
      }).finally(() => { this.loading = false })
    },
    resetQuery() {
      this.queryForm = { sourceType: '', keyword: '' }
      this.pageNo = 1
      this.fetchList()
    },
    handleSizeChange(v) { this.pageSize = v; this.pageNo = 1; this.fetchList() },
    handleCurrentChange(v) { this.pageNo = v; this.fetchList() },
    openCreate() {
      if (!this.selectedProjectId) {
        this.$message.warning('请先选择项目')
        return
      }
      this.dialogMode = 'create'
      this.form = defaultForm()
      this.dialogVisible = true
    },
    openEdit(row) {
      const auth = row.auth_config_json || row.authConfigJson || {}
      const query = row.query_config_json || row.queryConfigJson || {}
      this.dialogMode = 'edit'
      this.form = Object.assign(defaultForm(), {
        id: row.id,
        name: row.name,
        sourceType: row.source_type || row.sourceType,
        envCode: row.env_code || row.envCode || '',
        endpoint: row.endpoint || '',
        token: '',
        redisHost: auth.host || '',
        redisPort: Number(auth.port || 6379),
        redisDb: Number(auth.db || 0),
        redisPassword: '',
        timeout: Number(query.timeout || 5),
        enabled: Number(row.enabled) === 0 ? 0 : 1
      })
      this.dialogVisible = true
    },
    resetForm() {
      this.form = defaultForm()
      this.submitting = false
      if (this.$refs.form) this.$refs.form.resetFields()
    },
    buildPayload() {
      const auth = {}
      const query = { timeout: this.form.timeout }
      if (this.form.sourceType === 'server_agent') {
        if (this.form.token) auth.token = this.form.token
      } else {
        if (this.form.redisHost) auth.host = this.form.redisHost
        auth.port = this.form.redisPort
        auth.db = this.form.redisDb
        if (this.form.redisPassword) auth.password = this.form.redisPassword
      }
      const payload = {
        name: this.form.name,
        sourceType: this.form.sourceType,
        projectId: Number(this.selectedProjectId),
        productId: this.selectedProductId ? Number(this.selectedProductId) : undefined,
        envCode: this.form.envCode,
        endpoint: this.form.endpoint,
        authConfigJson: auth,
        queryConfigJson: query,
        enabled: this.form.enabled
      }
      if (this.dialogMode === 'edit' && !this.form.token && this.form.sourceType === 'server_agent') {
        // 不传 token 时避免覆盖：编辑侧仍传空对象，后端若需保留原值可后续增强；此处要求用户重填 token
      }
      return payload
    },
    deleteRow(row) {
      const id = row.id
      if (!id) return
      this.$confirm('确认删除该监控源？', '提示').then(() => {
        return deletePerformanceMonitorSource(id)
      }).then(() => {
        this.$message.success('删除成功')
        this.fetchList()
      }).catch(() => {})
    },
    submitForm() {
      this.$refs.form.validate(valid => {
        if (!valid) return
        this.submitting = true
        const payload = this.buildPayload()
        const req = this.dialogMode === 'create'
          ? createPerformanceMonitorSource(payload)
          : updatePerformanceMonitorSource(this.form.id, payload)
        req.then(() => {
          this.$message.success('保存成功')
          this.dialogVisible = false
          this.fetchList()
        }).finally(() => { this.submitting = false })
      })
    }
  }
}
</script>

<style scoped>
.pager-wrap { margin-top: 16px; text-align: right; }
.danger-text { color: #F56C6C; }
</style>
