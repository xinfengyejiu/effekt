<template>
  <div class="page-wrap">
    <page-section title="项目详情">
      <el-tabs v-model="activeTab" @tab-click="onTabClick">
        <el-tab-pane label="基本信息" name="info">
          <key-value-descriptions :items="descriptionItems"></key-value-descriptions>
        </el-tab-pane>
        <el-tab-pane label="质量驾驶舱" name="quality">
          <div class="dash-toolbar">
            <el-radio-group v-model="timeRange" size="mini" @change="loadQuality">
              <el-radio-button label="today">今天</el-radio-button>
              <el-radio-button label="last_24h">近 24h</el-radio-button>
              <el-radio-button label="last_7d">近 7 天</el-radio-button>
            </el-radio-group>
            <el-button size="mini" type="primary" :loading="qualityLoading" @click="loadQuality">刷新</el-button>
            <el-button size="mini" @click="activeTab = 'checklist'; loadChecklist()">生成提测检查单</el-button>
            <el-button size="mini" @click="goFlowStudio">工作流 Studio</el-button>
          </div>
          <div v-loading="qualityLoading" class="dash-body">
            <div class="health-banner" :class="'health-' + (metrics.healthLevel || 'yellow')">
              <div class="health-score">{{ metrics.healthScore != null ? metrics.healthScore : '-' }}</div>
              <div>
                <div class="health-title">健康分</div>
                <div class="muted">{{ metrics.generatedAt || '' }} · {{ metrics.timeRangeLabel || '' }}</div>
              </div>
            </div>
            <div class="card-grid">
              <div
                v-for="card in cardList"
                :key="card.key"
                class="q-card"
                :class="'level-' + (card.level || 'info')"
                @click="go(card.route)">
                <div class="q-card-title">{{ card.title }}</div>
                <div class="q-card-summary">{{ card.summary }}</div>
              </div>
            </div>
          </div>
        </el-tab-pane>
        <el-tab-pane label="提测检查单" name="checklist">
          <div class="dash-toolbar">
            <el-button size="mini" type="primary" :loading="checklistLoading" @click="loadChecklist">重新生成</el-button>
            <el-button size="mini" @click="copyChecklist">复制摘要</el-button>
            <el-button size="mini" @click="activeTab = 'quality'">返回驾驶舱</el-button>
          </div>
          <div v-loading="checklistLoading">
            <div v-if="checklist.conclusion" class="conclusion" :class="'level-' + (checklist.conclusionLevel || 'ok')">
              结论：{{ checklist.conclusion }}
              <span class="muted">（健康分 {{ checklistData.healthScore }}）</span>
            </div>
            <p>{{ checklist.summaryText }}</p>
            <div class="evidence-list">
              <div
                v-for="(ev, idx) in (checklist.evidence || [])"
                :key="idx"
                class="evidence-item"
                :class="'level-' + (ev.level || 'info')"
                @click="go(ev.route)">
                <div class="ev-title">{{ ev.title }}</div>
                <div class="ev-summary">{{ ev.summary }}</div>
              </div>
            </div>
            <div v-if="(checklist.blockers || []).length" class="list-block">
              <div class="list-head bad">阻断</div>
              <ul><li v-for="(x, i) in checklist.blockers" :key="'b'+i">{{ x }}</li></ul>
            </div>
            <div v-if="(checklist.warnings || []).length" class="list-block">
              <div class="list-head warn">风险</div>
              <ul><li v-for="(x, i) in checklist.warnings" :key="'w'+i">{{ x }}</li></ul>
            </div>
            <div v-if="(checklist.passed || []).length" class="list-block">
              <div class="list-head ok">通过</div>
              <ul><li v-for="(x, i) in checklist.passed" :key="'p'+i">{{ x }}</li></ul>
            </div>
          </div>
        </el-tab-pane>
      </el-tabs>
    </page-section>
  </div>
</template>

<script>
import PageSection from '@/components/TestPlatform/common/PageSection'
import KeyValueDescriptions from '@/components/TestPlatform/common/KeyValueDescriptions'
import {
  getProjectDetail,
  getProjectQualityDashboard,
  getProjectReleaseChecklist
} from '@/api/projectApi'

export default {
  name: 'ProjectDetail',
  components: { PageSection, KeyValueDescriptions },
  data() {
    return {
      detail: {},
      activeTab: 'info',
      timeRange: 'last_24h',
      qualityLoading: false,
      checklistLoading: false,
      metrics: {},
      checklistData: {},
      checklist: {}
    }
  },
  computed: {
    projectId() {
      return this.$route.query.projectId || this.detail.id || 1
    },
    descriptionItems() {
      return [
        { label: '项目ID', value: this.detail.id },
        { label: '项目标识', value: this.detail.key },
        { label: '项目名称', value: this.detail.name },
        { label: '部门', value: this.detail.department },
        { label: '状态', value: this.detail.status === 0 ? '禁用' : '启用' },
        { label: '描述', value: this.detail.description },
        { label: '扩展配置', value: this.detail.config }
      ]
    },
    cardList() {
      const cards = this.metrics.cards || {}
      const order = ['cases', 'plans', 'bugs', 'contract', 'inspection', 'precise']
      return order.map(k => cards[k]).filter(Boolean)
    }
  },
  methods: {
    onTabClick() {
      if (this.activeTab === 'quality') this.loadQuality()
      if (this.activeTab === 'checklist') this.loadChecklist()
    },
    fetchDetail() {
      const projectId = this.$route.query.projectId || 1
      getProjectDetail(projectId).then(res => {
        this.detail = (res && res.data) || res || {}
      }).catch(() => {
        this.detail = {}
      })
    },
    loadQuality() {
      this.qualityLoading = true
      getProjectQualityDashboard(this.projectId, { timeRange: this.timeRange })
        .then(res => {
          this.metrics = (res && res.data) || {}
        })
        .catch(() => {
          this.metrics = {}
        })
        .finally(() => {
          this.qualityLoading = false
        })
    },
    loadChecklist() {
      this.checklistLoading = true
      getProjectReleaseChecklist(this.projectId, { timeRange: this.timeRange })
        .then(res => {
          this.checklistData = (res && res.data) || {}
          this.checklist = this.checklistData.checklist || {}
        })
        .catch(() => {
          this.checklistData = {}
          this.checklist = {}
        })
        .finally(() => {
          this.checklistLoading = false
        })
    },
    copyChecklist() {
      const lines = [
        this.checklist.summaryText || '',
        '结论：' + (this.checklist.conclusion || '-'),
        '健康分：' + (this.checklistData.healthScore != null ? this.checklistData.healthScore : '-')
      ]
      ;(this.checklist.blockers || []).forEach(x => lines.push('阻断：' + x))
      ;(this.checklist.warnings || []).forEach(x => lines.push('风险：' + x))
      ;(this.checklist.passed || []).forEach(x => lines.push('通过：' + x))
      const text = lines.filter(Boolean).join('\n')
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(() => {
          this.$message.success('已复制摘要')
        }).catch(() => {
          this.$message.info(text)
        })
      } else {
        this.$message.info(text)
      }
    },
    go(route) {
      if (!route) return
      this.$router.push(route).catch(() => {})
    },
    goFlowStudio() {
      this.$router.push({
        path: '/test-platform/ai-platform/flow-studio',
        query: { projectId: this.projectId }
      }).catch(() => {})
    }
  },
  created() {
    const tab = this.$route.query.tab
    if (tab === 'quality' || tab === 'checklist') this.activeTab = tab
    this.fetchDetail()
    if (this.activeTab === 'quality') this.loadQuality()
    if (this.activeTab === 'checklist') this.loadChecklist()
  },
  watch: {
    '$route.query.tab'(v) {
      if (v === 'quality' || v === 'checklist' || v === 'info') {
        this.activeTab = v || 'info'
        this.onTabClick()
      }
    }
  }
}
</script>

<style scoped>
.page-wrap { padding: 20px; }
.dash-toolbar { display: flex; gap: 8px; align-items: center; margin-bottom: 12px; flex-wrap: wrap; }
.health-banner {
  display: flex;
  gap: 16px;
  align-items: center;
  padding: 16px;
  border-radius: 8px;
  margin-bottom: 12px;
  background: #f8fafc;
  border: 1px solid #e5e7eb;
}
.health-score { font-size: 40px; font-weight: 700; min-width: 72px; }
.health-green { border-color: #86efac; background: #f0fdf4; }
.health-yellow { border-color: #fde68a; background: #fffbeb; }
.health-red { border-color: #fca5a5; background: #fef2f2; }
.health-title { font-weight: 600; }
.card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(220px, 1fr));
  gap: 10px;
}
.q-card {
  border: 1px solid #e5e7eb;
  border-radius: 8px;
  padding: 12px;
  cursor: pointer;
  background: #fff;
}
.q-card:hover { border-color: #93c5fd; }
.q-card-title { font-weight: 600; margin-bottom: 6px; }
.q-card-summary { font-size: 13px; color: #4b5563; }
.level-block { border-left: 3px solid #dc2626; }
.level-warn { border-left: 3px solid #d97706; }
.level-ok { border-left: 3px solid #059669; }
.level-info { border-left: 3px solid #64748b; }
.conclusion { font-size: 18px; font-weight: 700; margin-bottom: 8px; }
.evidence-list { display: flex; flex-direction: column; gap: 8px; margin: 12px 0; }
.evidence-item {
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  padding: 10px;
  cursor: pointer;
  background: #fff;
}
.ev-title { font-weight: 600; }
.ev-summary { font-size: 13px; color: #4b5563; margin-top: 4px; }
.list-block { margin-top: 12px; }
.list-head { font-weight: 600; margin-bottom: 4px; }
.bad { color: #dc2626; }
.warn { color: #d97706; }
.ok { color: #059669; }
.muted { color: #9ca3af; font-size: 12px; }
</style>
