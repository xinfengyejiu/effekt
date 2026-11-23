<template>
  <div class="page-wrap performance-page">
    <page-section title="缓存监控">
      <template slot="extra">
        <el-button size="small" :loading="loading" :disabled="!sourceId" @click="fetchInfo">刷新</el-button>
      </template>
      <el-form :inline="true" size="small" @submit.native.prevent>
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
        <el-form-item label="Redis 源">
          <el-select v-model="sourceId" clearable filterable :disabled="!selectedProjectId" placeholder="选择 redis 源" style="width:260px;" @change="onSourceChange">
            <el-option v-for="item in sources" :key="item.id" :label="item.name" :value="item.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="自动刷新">
          <el-select v-model="refreshSeconds" style="width:110px;" @change="restartTimer">
            <el-option label="关闭" :value="0" />
            <el-option label="5 秒" :value="5" />
            <el-option label="10 秒" :value="10" />
            <el-option label="30 秒" :value="30" />
          </el-select>
        </el-form-item>
      </el-form>

      <el-alert title="只读监控：不支持删除 Key / 清空缓存。" type="warning" :closable="false" show-icon style="margin-bottom:12px;" />
      <el-alert v-if="errorMsg" :title="errorMsg" type="error" show-icon :closable="false" style="margin-bottom:12px;" />

      <el-card shadow="hover" v-loading="loading">
        <div slot="header" class="card-head">Redis 监控信息</div>
        <el-descriptions :column="3" size="small" border>
          <el-descriptions-item label="Redis版本">{{ info.redis_version || '-' }}</el-descriptions-item>
          <el-descriptions-item label="运行模式">{{ info.redis_mode === 'standalone' ? '单机' : (info.redis_mode || '-') }}</el-descriptions-item>
          <el-descriptions-item label="端口">{{ info.tcp_port || '-' }}</el-descriptions-item>
          <el-descriptions-item label="客户端数">{{ info.connected_clients || 0 }}</el-descriptions-item>
          <el-descriptions-item label="运行时间(天)">{{ info.uptime_in_days || 0 }}</el-descriptions-item>
          <el-descriptions-item label="使用内存">{{ info.used_memory_human || '-' }}</el-descriptions-item>
          <el-descriptions-item label="使用CPU">{{ info.used_cpu_user_children != null ? Number(info.used_cpu_user_children).toFixed(2) : '-' }}</el-descriptions-item>
          <el-descriptions-item label="内存配置">{{ info.maxmemory_human || '-' }}</el-descriptions-item>
          <el-descriptions-item label="AOF">{{ String(info.aof_enabled) === '0' ? '关闭' : (info.aof_enabled != null ? '开启' : '-') }}</el-descriptions-item>
          <el-descriptions-item label="RDB状态">{{ info.rdb_last_bgsave_status || '-' }}</el-descriptions-item>
          <el-descriptions-item label="Key数量">{{ dbSize }}</el-descriptions-item>
          <el-descriptions-item label="网络IO">{{ info.instantaneous_input_kbps || 0 }}kps / {{ info.instantaneous_output_kbps || 0 }}kps</el-descriptions-item>
        </el-descriptions>
      </el-card>

      <el-row :gutter="16" style="margin-top:16px;">
        <el-col :xs="24" :sm="12">
          <el-card shadow="hover">
            <div slot="header" class="card-head">命令统计</div>
            <div ref="commandChart" class="chart-box" />
            <el-table v-if="!(commandStats || []).length" :data="[]" empty-text="暂无命令统计" size="small" />
            <el-table v-else :data="commandStats.slice(0, 12)" size="small" max-height="280" style="margin-top:8px;">
              <el-table-column prop="name" label="命令" />
              <el-table-column prop="value" label="调用次数" width="120" />
            </el-table>
          </el-card>
        </el-col>
        <el-col :xs="24" :sm="12">
          <el-card shadow="hover">
            <div slot="header" class="card-head">逻辑库</div>
            <el-table :data="databases" size="small" max-height="320" empty-text="暂无数据">
              <el-table-column prop="db" label="DB" width="80" />
              <el-table-column prop="keys" label="Keys" />
              <el-table-column prop="expires" label="Expires" />
            </el-table>
          </el-card>
        </el-col>
      </el-row>

      <el-card shadow="hover" style="margin-top:16px;">
        <div slot="header" class="card-head">Key 浏览（只读）</div>
        <el-form :inline="true" size="small" @submit.native.prevent>
          <el-form-item label="DB">
            <el-input-number v-model="browseDb" :min="0" :max="255" />
          </el-form-item>
          <el-form-item label="Pattern">
            <el-input v-model.trim="browsePattern" clearable style="width:200px;" placeholder="*" />
          </el-form-item>
          <el-form-item>
            <el-button type="primary" :disabled="!sourceId" :loading="browseLoading" @click="scanKeys(true)">扫描</el-button>
            <el-button :disabled="!sourceId || Number(browseCursor) === 0" :loading="browseLoading" @click="scanKeys(false)">下一页</el-button>
          </el-form-item>
        </el-form>
        <el-table :data="browseKeys" size="small" border empty-text="暂无 Key">
          <el-table-column prop="key" label="Key" min-width="220" show-overflow-tooltip />
          <el-table-column prop="type" label="类型" width="100" />
          <el-table-column prop="ttl" label="TTL" width="100" />
          <el-table-column label="操作" width="100">
            <template slot-scope="scope">
              <el-button type="text" @click="viewValue(scope.row)">查看</el-button>
            </template>
          </el-table-column>
        </el-table>
        <pre v-if="valuePreview" class="value-preview">{{ valuePreview }}</pre>
      </el-card>
    </page-section>
  </div>
</template>

<script>
import PageSection from '@/components/TestPlatform/common/PageSection'
import { getProductList } from '@/api/productApi'
import { getProjectList } from '@/api/projectApi'
import {
  getPerformanceMonitorCacheDatabases,
  getPerformanceMonitorCacheInfo,
  getPerformanceMonitorCacheKeys,
  getPerformanceMonitorCacheValue,
  getPerformanceMonitorSourceList
} from '@/api/performanceApi'

export default {
  name: 'PerformanceCacheMonitor',
  components: { PageSection },
  data() {
    return {
      loading: false,
      browseLoading: false,
      productOptions: [],
      projectOptions: [],
      sources: [],
      selectedProductId: '',
      selectedProjectId: '',
      sourceId: '',
      refreshSeconds: 10,
      timer: null,
      info: {},
      dbSize: 0,
      commandStats: [],
      databases: [],
      browseDb: 0,
      browsePattern: '*',
      browseCursor: 0,
      browseKeys: [],
      valuePreview: '',
      errorMsg: ''
    }
  },
  created() {
    this.loadProductOptions()
  },
  beforeDestroy() {
    this.clearTimer()
  },
  methods: {
    loadProductOptions() {
      getProductList({ pageNo: 1, pageSize: 1000, status: 1 }).then(res => {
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
      this.sourceId = ''
      this.sources = []
      this.resetData()
      this.clearTimer()
      this.loadProjectOptions(val)
    },
    handleProjectChange() {
      this.sourceId = ''
      this.resetData()
      this.fetchSources()
    },
    resetData() {
      this.info = {}
      this.dbSize = 0
      this.commandStats = []
      this.databases = []
      this.browseKeys = []
      this.browseCursor = 0
      this.valuePreview = ''
      this.errorMsg = ''
    },
    fetchSources() {
      if (!this.selectedProjectId) {
        this.sources = []
        return
      }
      getPerformanceMonitorSourceList({
        projectId: Number(this.selectedProjectId),
        sourceType: 'redis',
        enabled: 1,
        pageNo: 1,
        pageSize: 200
      }).then(res => {
        const d = res && res.data ? res.data : res || {}
        this.sources = d.items || d.list || d.data || []
        if (this.sources.length === 1) {
          this.sourceId = this.sources[0].id
          this.onSourceChange()
        }
      }).catch(() => { this.sources = [] })
    },
    onSourceChange() {
      this.fetchInfo()
      this.restartTimer()
    },
    fetchInfo() {
      if (!this.sourceId) return
      this.loading = true
      this.errorMsg = ''
      const base = { sourceId: this.sourceId, projectId: Number(this.selectedProjectId) }
      Promise.all([
        getPerformanceMonitorCacheInfo(base),
        getPerformanceMonitorCacheDatabases(base)
      ]).then(([infoRes, dbRes]) => {
        const infoData = infoRes && infoRes.data ? infoRes.data : infoRes || {}
        this.info = infoData.info || {}
        this.dbSize = infoData.db_size || infoData.dbSize || 0
        this.commandStats = infoData.command_stats || infoData.commandStats || []
        const dbData = dbRes && dbRes.data ? dbRes.data : dbRes || []
        this.databases = Array.isArray(dbData) ? dbData : (dbData.list || [])
      }).catch(err => {
        this.errorMsg = (err && err.message) || '获取缓存监控失败'
        this.resetData()
      }).finally(() => { this.loading = false })
    },
    scanKeys(reset) {
      if (!this.sourceId) return
      if (reset) this.browseCursor = 0
      this.browseLoading = true
      getPerformanceMonitorCacheKeys({
        sourceId: this.sourceId,
        projectId: Number(this.selectedProjectId),
        db: this.browseDb,
        pattern: this.browsePattern || '*',
        cursor: this.browseCursor,
        count: 50
      }).then(res => {
        const d = res && res.data ? res.data : res || {}
        this.browseCursor = d.cursor || 0
        this.browseKeys = d.keys || []
      }).catch(err => {
        this.$message.error((err && err.message) || '扫描失败')
      }).finally(() => { this.browseLoading = false })
    },
    viewValue(row) {
      getPerformanceMonitorCacheValue({
        sourceId: this.sourceId,
        projectId: Number(this.selectedProjectId),
        db: this.browseDb,
        key: row.key
      }).then(res => {
        const d = res && res.data ? res.data : res || {}
        this.valuePreview = JSON.stringify(d, null, 2)
      }).catch(err => {
        this.$message.error((err && err.message) || '读取失败')
      })
    },
    clearTimer() {
      if (this.timer) {
        clearInterval(this.timer)
        this.timer = null
      }
    },
    restartTimer() {
      this.clearTimer()
      if (!this.refreshSeconds || !this.sourceId) return
      this.timer = setInterval(() => this.fetchInfo(), this.refreshSeconds * 1000)
    }
  }
}
</script>

<style scoped>
.card-head { font-weight: 600; color: #303133; }
.chart-box { min-height: 8px; }
.value-preview {
  margin-top: 12px;
  padding: 12px;
  background: #f5f7fa;
  border-radius: 4px;
  max-height: 280px;
  overflow: auto;
  font-size: 12px;
  line-height: 1.5;
}
</style>
