<template>
  <div class="page-wrap performance-page">
    <page-section title="服务器监控">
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
        <el-form-item label="服务器源">
          <el-select v-model="sourceId" clearable filterable :disabled="!selectedProjectId" placeholder="选择 server_agent 源" style="width:260px;" @change="onSourceChange">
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

      <el-alert v-if="errorMsg" :title="errorMsg" type="error" show-icon :closable="false" style="margin-bottom:12px;" />

      <el-row :gutter="16" v-loading="loading">
        <el-col :xs="24" :sm="12">
          <el-card shadow="hover" class="monitor-card">
            <div slot="header" class="card-head">CPU 使用情况</div>
            <div class="gauge-row">
              <el-progress type="circle" :percentage="cpuUsed" :status="gaugeStatus(cpuUsed)">
                <span class="gauge-text">{{ cpuUsed.toFixed(1) }}%</span>
              </el-progress>
              <el-descriptions :column="2" size="small" border>
                <el-descriptions-item label="核心数">{{ server.cpu && server.cpu.cpu_num || 0 }}</el-descriptions-item>
                <el-descriptions-item label="已用核心">{{ Math.floor((cpuUsed * (server.cpu && server.cpu.cpu_num || 0)) / 100) }}</el-descriptions-item>
                <el-descriptions-item label="用户使用率">{{ cpuUsed.toFixed(1) }}%</el-descriptions-item>
                <el-descriptions-item label="系统使用率">{{ Number((server.cpu && server.cpu.sys) || 0).toFixed(1) }}%</el-descriptions-item>
              </el-descriptions>
            </div>
            <div class="legend">
              <span><i class="ok" />正常 &lt;60%</span>
              <span><i class="warn" />警告 60–80%</span>
              <span><i class="danger" />危险 &gt;80%</span>
            </div>
          </el-card>
        </el-col>
        <el-col :xs="24" :sm="12">
          <el-card shadow="hover" class="monitor-card">
            <div slot="header" class="card-head">内存使用情况</div>
            <div class="gauge-row">
              <el-progress type="circle" :percentage="memUsage" :status="gaugeStatus(memUsage)">
                <span class="gauge-text">{{ memUsage.toFixed(1) }}%</span>
              </el-progress>
              <el-descriptions :column="2" size="small" border>
                <el-descriptions-item label="总内存">{{ server.mem && server.mem.total || '-' }}</el-descriptions-item>
                <el-descriptions-item label="已用内存">{{ server.mem && server.mem.used || '-' }}</el-descriptions-item>
                <el-descriptions-item label="空闲内存">{{ server.mem && server.mem.free || '-' }}</el-descriptions-item>
                <el-descriptions-item label="Python内存">{{ server.py && server.py.memory_usage != null ? Number(server.py.memory_usage).toFixed(1) + '%' : '-' }}</el-descriptions-item>
              </el-descriptions>
            </div>
            <div class="legend">
              <span><i class="ok" />正常 &lt;60%</span>
              <span><i class="warn" />警告 60–80%</span>
              <span><i class="danger" />危险 &gt;80%</span>
            </div>
          </el-card>
        </el-col>
      </el-row>

      <el-row :gutter="16" style="margin-top:16px;">
        <el-col :xs="24" :sm="12">
          <el-card shadow="hover" class="monitor-card">
            <div slot="header" class="card-head">服务器基本信息</div>
            <el-descriptions :column="1" size="small" border>
              <el-descriptions-item label="服务器名称">{{ server.sys && server.sys.computer_name || '-' }}</el-descriptions-item>
              <el-descriptions-item label="操作系统">{{ server.sys && server.sys.os_name || '-' }}</el-descriptions-item>
              <el-descriptions-item label="服务器IP">{{ server.sys && server.sys.computer_ip || '-' }}</el-descriptions-item>
              <el-descriptions-item label="系统架构">{{ server.sys && server.sys.os_arch || '-' }}</el-descriptions-item>
            </el-descriptions>
          </el-card>
        </el-col>
        <el-col :xs="24" :sm="12">
          <el-card shadow="hover" class="monitor-card">
            <div slot="header" class="card-head">Python 运行环境</div>
            <el-descriptions :column="2" size="small" border>
              <el-descriptions-item label="名称">{{ server.py && server.py.name || '-' }}</el-descriptions-item>
              <el-descriptions-item label="版本">{{ server.py && server.py.version || '-' }}</el-descriptions-item>
              <el-descriptions-item label="启动时间">{{ server.py && server.py.start_time || '-' }}</el-descriptions-item>
              <el-descriptions-item label="运行时长">{{ server.py && server.py.run_time || '-' }}</el-descriptions-item>
              <el-descriptions-item label="安装路径" :span="2">{{ server.py && server.py.home || '-' }}</el-descriptions-item>
              <el-descriptions-item label="项目路径" :span="2">{{ server.sys && server.sys.user_dir || '-' }}</el-descriptions-item>
            </el-descriptions>
          </el-card>
        </el-col>
      </el-row>

      <el-card shadow="hover" class="monitor-card" style="margin-top:16px;">
        <div slot="header" class="card-head">磁盘使用情况</div>
        <el-table :data="server.disks || []" border size="small">
          <el-table-column prop="dir_name" label="路径" min-width="180" show-overflow-tooltip />
          <el-table-column prop="sys_type_name" label="文件系统" width="120" />
          <el-table-column label="使用率" min-width="180">
            <template slot-scope="scope">
              <el-progress :percentage="Number(scope.row.usage || 0)" :status="gaugeStatus(Number(scope.row.usage || 0))" />
            </template>
          </el-table-column>
          <el-table-column prop="total" label="总量" width="100" />
          <el-table-column prop="used" label="已用" width="100" />
          <el-table-column prop="free" label="可用" width="100" />
        </el-table>
      </el-card>
    </page-section>
  </div>
</template>

<script>
import PageSection from '@/components/TestPlatform/common/PageSection'
import { getProductList } from '@/api/productApi'
import { getProjectList } from '@/api/projectApi'
import { getPerformanceMonitorServerInfo, getPerformanceMonitorSourceList } from '@/api/performanceApi'

export default {
  name: 'PerformanceServerMonitor',
  components: { PageSection },
  data() {
    return {
      loading: false,
      productOptions: [],
      projectOptions: [],
      sources: [],
      selectedProductId: '',
      selectedProjectId: '',
      sourceId: '',
      refreshSeconds: 10,
      timer: null,
      server: { cpu: {}, mem: {}, sys: {}, py: {}, disks: [] },
      errorMsg: ''
    }
  },
  computed: {
    cpuUsed() { return Number((this.server.cpu && this.server.cpu.used) || 0) },
    memUsage() { return Number((this.server.mem && this.server.mem.usage) || 0) }
  },
  created() {
    this.loadProductOptions()
  },
  beforeDestroy() {
    this.clearTimer()
  },
  methods: {
    gaugeStatus(v) {
      if (v > 80) return 'exception'
      if (v > 60) return 'warning'
      return 'success'
    },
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
      this.server = { cpu: {}, mem: {}, sys: {}, py: {}, disks: [] }
      this.errorMsg = ''
      this.clearTimer()
      this.loadProjectOptions(val)
    },
    handleProjectChange() {
      this.sourceId = ''
      this.server = { cpu: {}, mem: {}, sys: {}, py: {}, disks: [] }
      this.errorMsg = ''
      this.fetchSources()
    },
    fetchSources() {
      if (!this.selectedProjectId) {
        this.sources = []
        return
      }
      getPerformanceMonitorSourceList({
        projectId: Number(this.selectedProjectId),
        sourceType: 'server_agent',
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
      getPerformanceMonitorServerInfo({
        sourceId: this.sourceId,
        projectId: Number(this.selectedProjectId)
      }).then(res => {
        const d = res && res.data ? res.data : res || {}
        this.server = Object.assign({ cpu: {}, mem: {}, sys: {}, py: {}, disks: [] }, d)
      }).catch(err => {
        this.errorMsg = (err && err.message) || '获取服务器监控失败'
        this.server = { cpu: {}, mem: {}, sys: {}, py: {}, disks: [] }
      }).finally(() => { this.loading = false })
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
.monitor-card { margin-bottom: 0; }
.card-head { font-weight: 600; color: #303133; }
.gauge-row { display: flex; align-items: center; gap: 20px; flex-wrap: wrap; }
.gauge-text { font-size: 13px; }
.legend { margin-top: 12px; display: flex; gap: 16px; color: #909399; font-size: 12px; }
.legend i { display: inline-block; width: 8px; height: 8px; border-radius: 50%; margin-right: 6px; }
.legend .ok { background: #67C23A; }
.legend .warn { background: #E6A23C; }
.legend .danger { background: #F56C6C; }
</style>
