<template>
  <div class="ui-record-studio" v-loading="bootLoading">
    <div class="studio-toolbar">
      <div class="toolbar-left">
        <el-button type="text" icon="el-icon-arrow-left" @click="goBack">返回用例</el-button>
        <span class="case-title">{{ caseTitle || 'UI 录制工作台' }}</span>
        <el-tag v-if="caseKey" size="mini" type="info">{{ caseKey }}</el-tag>
        <el-tag size="mini" :type="statusTagType">{{ statusLabel }}</el-tag>
      </div>
      <div class="toolbar-right">
        <el-select
          v-model="model"
          filterable
          allow-create
          default-first-option
          size="mini"
          placeholder="选择模型"
          style="width: 180px; margin-right: 8px;">
          <el-option v-for="item in modelOptions" :key="item.value" :label="item.label" :value="item.value" />
        </el-select>
        <el-button size="mini" type="success" :disabled="!sessionId || recording" :loading="actionLoading" @click="startRecording">开始录制</el-button>
        <el-button size="mini" type="warning" :disabled="!recording" :loading="actionLoading" @click="stopRecording">停止录制</el-button>
        <el-button size="mini" :disabled="!sessionId || !steps.length" :loading="replayLoading" @click="doReplay">回放</el-button>
        <el-button size="mini" :disabled="!sessionId || !steps.length" :loading="refineLoading" @click="doAiRefine">AI 润色</el-button>
        <el-button size="mini" type="primary" :disabled="!sessionId || !steps.length" :loading="saveLoading" @click="doSave">保存</el-button>
        <el-button size="mini" :disabled="!sessionId || !steps.length" :loading="exportLoading" @click="doExport">导出脚本</el-button>
      </div>
    </div>

    <div class="studio-setup" v-if="!sessionId">
      <el-form :model="setupForm" label-width="100px" size="small" style="max-width: 720px;">
        <el-form-item label="被测 URL" required>
          <el-input v-model="setupForm.baseUrl" placeholder="https://st.example.com/..." />
        </el-form-item>
        <el-form-item label="模型">
          <el-select v-model="setupForm.model" filterable allow-create default-first-option placeholder="选择或输入模型" style="width: 100%;">
            <el-option v-for="item in modelOptions" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="提示词">
          <el-input v-model="setupForm.prompt" type="textarea" :rows="3" maxlength="2000" show-word-limit placeholder="可选：生成/润色约束" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" :loading="bootLoading" @click="createSession">打开浏览器并进入录制</el-button>
        </el-form-item>
      </el-form>
      <el-alert
        title="在平台内嵌浏览器中按手工步骤操作；开启录制后，点击与输入会自动采集元素定位。"
        type="info"
        :closable="false"
        show-icon />
    </div>

    <div class="studio-body" v-else>
      <div class="panel left-panel">
        <div class="panel-title">手工用例对照</div>
        <div class="case-brief">
          <div class="brief-label">步骤</div>
          <pre>{{ caseStepsText || '暂无步骤' }}</pre>
          <div class="brief-label">预期</div>
          <pre>{{ expectedResults || '暂无预期' }}</pre>
        </div>
        <div class="panel-title" style="margin-top: 12px;">补充提示词</div>
        <el-input v-model="prompt" type="textarea" :rows="4" maxlength="2000" show-word-limit placeholder="用于 AI 润色" />
      </div>

      <div class="panel center-panel">
        <div class="url-bar">
          <el-input v-model="currentUrl" size="mini" @keyup.enter.native="navigateToUrl">
            <el-button slot="append" icon="el-icon-refresh" :loading="frameLoading" @click="refreshFrame" />
          </el-input>
          <el-button size="mini" style="margin-left: 8px;" @click="navigateToUrl">前往</el-button>
          <el-checkbox v-model="fillMode" style="margin-left: 12px;">输入模式</el-checkbox>
          <span class="fill-tip">点到输入框会自动弹出填写</span>
        </div>
        <div
          class="viewport-wrap"
          ref="viewportWrap"
          :class="{ busy: inputLoading }"
          @click="onViewportClick"
          @wheel.prevent="onViewportWheel">
          <img
            v-if="frameSrc"
            ref="frameImg"
            class="viewport-img"
            :src="frameSrc"
            alt="browser frame"
            draggable="false" />
          <div v-else class="viewport-empty">等待浏览器画面…</div>
          <div v-if="recording" class="rec-badge">REC</div>
        </div>
        <div class="viewport-hint">
          {{ recording ? (fillMode ? '输入模式：点击输入框后填写内容' : '录制中：点击画面采集元素；滚轮可滚动页面') : '未录制：可浏览（支持滚轮），开启录制后才会写入步骤' }}
        </div>
      </div>

      <div class="panel right-panel">
        <div class="panel-title step-panel-title">
          <span>
            录制步骤
            <span class="muted">({{ steps.length }})</span>
          </span>
          <el-button
            type="text"
            size="mini"
            :disabled="!sessionId"
            :loading="stepSaving"
            @click="openAddStep">
            添加步骤
          </el-button>
        </div>
        <div class="step-list">
          <div
            v-for="(step, index) in steps"
            :key="step.id || step.seq"
            class="step-item"
            :class="{ fail: replayFailSeq === step.seq }">
            <div class="step-head">
              <el-tag size="mini">{{ step.seq }}</el-tag>
              <el-tag size="mini" :type="actionTagType(step.action)">{{ step.action }}</el-tag>
              <el-tag size="mini" type="info">{{ step.source || 'record' }}</el-tag>
              <span class="step-actions">
                <el-button type="text" size="mini" :disabled="index === 0 || stepSaving" @click="moveStep(step, 'up')">上移</el-button>
                <el-button type="text" size="mini" :disabled="index === steps.length - 1 || stepSaving" @click="moveStep(step, 'down')">下移</el-button>
                <el-button type="text" size="mini" :disabled="stepSaving" @click="openEditStep(step)">编辑</el-button>
                <el-button type="text" size="mini" :disabled="stepSaving" @click="removeStep(step)">删除</el-button>
              </span>
            </div>
            <div class="step-body" v-if="primarySelector(step)">
              <code>{{ primarySelector(step) }}</code>
            </div>
            <div class="step-body" v-if="step.inputValue != null && step.inputValue !== ''">
              值：{{ step.inputValue }}
            </div>
            <div class="step-body" v-if="step.assertExpr">断言：{{ step.assertExpr }}</div>
          </div>
          <el-empty v-if="!steps.length" description="可点「添加步骤」手工编写，或开始录制自动采集" :image-size="64" />
        </div>
        <div class="replay-box" v-if="replayResults.length">
          <div class="panel-title">回放结果</div>
          <div v-for="r in replayResults" :key="'r-' + r.seq" class="replay-line" :class="{ ok: r.ok, bad: !r.ok }">
            #{{ r.seq }} {{ r.action }} — {{ r.message }}
          </div>
        </div>
      </div>
    </div>

    <el-dialog title="填写输入内容" :visible.sync="fillDialogVisible" width="420px" append-to-body>
      <el-form label-width="80px" size="small">
        <el-form-item label="内容">
          <el-input v-model="fillValue" type="textarea" :rows="3" placeholder="将输入到选中元素" />
        </el-form-item>
        <el-form-item label="敏感">
          <el-checkbox v-model="fillSecret">密码类（保存时脱敏）</el-checkbox>
        </el-form-item>
      </el-form>
      <span slot="footer">
        <el-button size="small" @click="fillDialogVisible = false">取消</el-button>
        <el-button type="primary" size="small" :loading="inputLoading" @click="confirmFill">确定</el-button>
      </span>
    </el-dialog>

    <el-dialog
      :title="stepEditMode === 'add' ? '添加步骤' : '编辑步骤'"
      :visible.sync="stepEditVisible"
      width="520px"
      append-to-body
      @close="resetStepEditForm">
      <el-form label-width="96px" size="small">
        <el-form-item label="动作" required>
          <el-select v-model="stepEditForm.action" placeholder="选择动作" style="width: 100%">
            <el-option label="navigate — 打开页面" value="navigate" />
            <el-option label="click — 点击" value="click" />
            <el-option label="fill — 输入" value="fill" />
            <el-option label="assert_visible — 断言可见" value="assert_visible" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="stepEditForm.action === 'navigate'" label="URL" required>
          <el-input v-model="stepEditForm.inputValue" placeholder="https://..." />
        </el-form-item>
        <template v-else>
          <el-form-item label="定位策略" required>
            <el-select v-model="stepEditForm.selectorStrategy" style="width: 100%">
              <el-option label="css" value="css" />
              <el-option label="text" value="text" />
              <el-option label="xpath" value="xpath" />
              <el-option label="role" value="role" />
            </el-select>
          </el-form-item>
          <el-form-item label="定位值" required>
            <el-input
              v-model="stepEditForm.selectorValue"
              type="textarea"
              :rows="2"
              :placeholder="stepEditForm.selectorStrategy === 'role' ? 'role||name，例如 button||登录' : '例如 input[placeholder=&quot;请输入邮箱地址&quot;]'"
            />
          </el-form-item>
          <el-form-item v-if="stepEditForm.action === 'fill'" label="输入值" required>
            <el-input v-model="stepEditForm.inputValue" type="textarea" :rows="2" placeholder="要填入的文本" />
          </el-form-item>
          <el-form-item v-if="stepEditForm.action === 'assert_visible'" label="断言">
            <el-input v-model="stepEditForm.assertExpr" placeholder="默认 visible" />
          </el-form-item>
        </template>
        <el-form-item v-if="stepEditMode === 'add'" label="插入位置">
          <el-select v-model="stepEditForm.insertAt" clearable placeholder="默认追加到末尾" style="width: 100%">
            <el-option
              v-for="opt in insertPositionOptions"
              :key="'ins-' + opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
        </el-form-item>
      </el-form>
      <span slot="footer">
        <el-button size="small" @click="stepEditVisible = false">取消</el-button>
        <el-button type="primary" size="small" :loading="stepSaving" @click="saveStepEdit">保存</el-button>
      </span>
    </el-dialog>
  </div>
</template>

<script>
import {
  createUiRecordSession,
  getUiRecordSessionDetail,
  getUiRecordFrame,
  startUiRecordSession,
  stopUiRecordSession,
  closeUiRecordSession,
  inputUiRecordSession,
  deleteUiRecordStep,
  addUiRecordStep,
  updateUiRecordStep,
  moveUiRecordStep,
  aiRefineUiRecordSession,
  replayUiRecordSession,
  saveUiRecordSession,
  exportUiRecordSession
} from '@/api/caseApi'
import { getUserAiModels, getUserAiPreference } from '@/api/userAiPreferenceApi'

export default {
  name: 'UiRecordStudio',
  data() {
    return {
      projectId: null,
      caseId: null,
      sessionId: null,
      wsToken: '',
      caseTitle: '',
      caseKey: '',
      caseStepsText: '',
      expectedResults: '',
      model: '',
      prompt: '',
      modelOptions: [],
      status: 'idle',
      currentUrl: '',
      frameB64: '',
      viewport: { width: 1280, height: 720 },
      steps: [],
      recording: false,
      fillMode: false,
      bootLoading: false,
      actionLoading: false,
      frameLoading: false,
      inputLoading: false,
      refineLoading: false,
      replayLoading: false,
      saveLoading: false,
      exportLoading: false,
      frameTimer: null,
      setupForm: {
        baseUrl: '',
        model: '',
        prompt: ''
      },
      fillDialogVisible: false,
      fillValue: '',
      fillSecret: false,
      pendingClick: null,
      replayResults: [],
      replayFailSeq: null,
      wheelPending: null,
      wheelTimer: null,
      wheelBusy: false,
      stepSaving: false,
      stepEditVisible: false,
      stepEditMode: 'add',
      stepEditId: null,
      stepEditForm: {
        action: 'click',
        selectorStrategy: 'css',
        selectorValue: '',
        inputValue: '',
        assertExpr: 'visible',
        insertAt: null
      }
    }
  },
  computed: {
    frameSrc() {
      return this.frameB64 ? 'data:image/jpeg;base64,' + this.frameB64 : ''
    },
    insertPositionOptions() {
      const opts = [{ value: 1, label: '插入到最前（第 1 步）' }]
      ;(this.steps || []).forEach((s, i) => {
        opts.push({
          value: i + 2,
          label: '插入到第 ' + (s.seq || i + 1) + ' 步之后'
        })
      })
      return opts
    },
    statusLabel() {
      if (!this.sessionId) return '未创建'
      if (this.recording) return '录制中'
      return this.status === 'closed' ? '已关闭' : '已连接'
    },
    statusTagType() {
      if (this.recording) return 'danger'
      if (this.sessionId) return 'success'
      return 'info'
    }
  },
  created() {
    this.projectId = this.$route.query.projectId
    this.caseId = this.$route.query.caseId
    this.setupForm.baseUrl = this.$route.query.baseUrl || ''
    this.setupForm.prompt = this.$route.query.prompt || ''
    this.setupForm.model = this.$route.query.model || ''
    this.prompt = this.setupForm.prompt
    this.model = this.setupForm.model
    this.loadModels()
    if (this.$route.query.sessionId) {
      this.sessionId = this.$route.query.sessionId
      this.loadDetail()
    }
  },
  beforeDestroy() {
    this.stopFrameLoop()
    if (this.wheelTimer) {
      clearTimeout(this.wheelTimer)
      this.wheelTimer = null
    }
    if (this.sessionId) {
      closeUiRecordSession({ sessionId: this.sessionId, projectId: this.projectId }).catch(() => {})
    }
  },
  methods: {
    goBack() {
      this.$router.push({
        path: '/test-platform/case',
        query: { projectId: this.projectId || undefined }
      })
    },
    loadModels() {
      Promise.all([getUserAiModels(), getUserAiPreference()])
        .then(([modelsRes, prefRes]) => {
          const models = (modelsRes && modelsRes.data) || {}
          const pref = (prefRes && prefRes.data) || {}
          this.modelOptions = models.list || []
          if (!this.setupForm.model) {
            this.setupForm.model = pref.model || models.defaultModel || ''
          }
          if (!this.model) {
            this.model = this.setupForm.model
          }
        })
        .catch(() => {})
    },
    createSession() {
      if (!this.projectId || !this.caseId) {
        this.$message.warning('缺少 projectId / caseId')
        return
      }
      if (!this.setupForm.baseUrl) {
        this.$message.warning('请填写被测 URL')
        return
      }
      this.bootLoading = true
      createUiRecordSession({
        projectId: this.projectId,
        caseId: this.caseId,
        baseUrl: this.setupForm.baseUrl,
        model: this.setupForm.model,
        prompt: this.setupForm.prompt
      })
        .then(res => {
          const d = (res && res.data) || {}
          this.applySessionPayload(d)
          this.$message.success('浏览器会话已创建')
          this.startFrameLoop()
        })
        .catch(() => {})
        .finally(() => {
          this.bootLoading = false
        })
    },
    applySessionPayload(d) {
      this.sessionId = d.sessionId
      this.wsToken = d.wsToken || ''
      this.caseTitle = d.caseTitle || this.caseTitle
      this.caseKey = d.caseKey || this.caseKey
      this.caseStepsText = this.formatSteps(d.caseSteps)
      this.expectedResults = d.expectedResults || ''
      this.model = d.model || this.model
      this.prompt = d.prompt != null ? d.prompt : this.prompt
      this.status = d.status || 'open'
      this.recording = this.status === 'recording'
      this.currentUrl = d.currentUrl || d.baseUrl || this.currentUrl
      this.frameB64 = d.frameB64 || this.frameB64
      this.viewport = d.viewport || this.viewport
      if (Array.isArray(d.steps)) {
        this.steps = d.steps
      }
    },
    formatSteps(steps) {
      if (!steps) return ''
      if (typeof steps === 'string') {
        try {
          const parsed = JSON.parse(steps)
          if (Array.isArray(parsed)) {
            return parsed.map((s, i) => {
              if (typeof s === 'string') return (i + 1) + '. ' + s
              return (i + 1) + '. ' + (s.content || s.description || JSON.stringify(s))
            }).join('\n')
          }
        } catch (e) {
          return steps
        }
        return steps
      }
      if (Array.isArray(steps)) {
        return steps.map((s, i) => (i + 1) + '. ' + (s.content || s.description || JSON.stringify(s))).join('\n')
      }
      return String(steps)
    },
    loadDetail() {
      if (!this.sessionId) return
      this.bootLoading = true
      getUiRecordSessionDetail({ sessionId: this.sessionId, projectId: this.projectId })
        .then(res => {
          this.applySessionPayload((res && res.data) || {})
          this.startFrameLoop()
        })
        .catch(() => {})
        .finally(() => {
          this.bootLoading = false
        })
    },
    startFrameLoop(intervalMs) {
      this.stopFrameLoop()
      const ms = intervalMs || 1200
      this.frameTimer = setInterval(() => {
        this.refreshFrame(true)
      }, ms)
    },
    stopFrameLoop() {
      if (this.frameTimer) {
        clearInterval(this.frameTimer)
        this.frameTimer = null
      }
    },
    refreshFrame(silent) {
      if (!this.sessionId) return
      if (!silent) this.frameLoading = true
      getUiRecordFrame({ sessionId: this.sessionId, projectId: this.projectId })
        .then(res => {
          const d = (res && res.data) || {}
          if (d.frameB64) this.frameB64 = d.frameB64
          if (d.currentUrl) this.currentUrl = d.currentUrl
          if (d.status) {
            this.status = d.status
            this.recording = d.status === 'recording'
          }
        })
        .catch(() => {})
        .finally(() => {
          this.frameLoading = false
        })
    },
    startRecording() {
      this.actionLoading = true
      startUiRecordSession({ sessionId: this.sessionId, projectId: this.projectId })
        .then(() => {
          this.recording = true
          this.status = 'recording'
          this.$message.success('已开始录制')
        })
        .catch(() => {})
        .finally(() => {
          this.actionLoading = false
        })
    },
    stopRecording() {
      this.actionLoading = true
      stopUiRecordSession({ sessionId: this.sessionId, projectId: this.projectId })
        .then(() => {
          this.recording = false
          this.status = 'open'
          this.$message.success('已停止录制')
        })
        .catch(() => {})
        .finally(() => {
          this.actionLoading = false
        })
    },
    onViewportClick(e) {
      const img = this.$refs.frameImg
      if (!img || !this.sessionId) return
      // 进行中不拦截坐标队列感，只忽略连点；不用全屏 loading 遮罩
      if (this.inputLoading) return
      const rect = img.getBoundingClientRect()
      const x = e.clientX - rect.left
      const y = e.clientY - rect.top
      if (x < 0 || y < 0 || x > rect.width || y > rect.height) return
      const clickPos = { x, y, displayWidth: rect.width, displayHeight: rect.height }
      if (this.fillMode) {
        this.pendingClick = clickPos
        this.fillValue = ''
        this.fillSecret = false
        this.fillDialogVisible = true
        return
      }
      this.sendInput(Object.assign({ type: 'click' }, clickPos), {
        onDone: (d) => {
          const el = (d && d.element) || {}
          const editable = !!(d && (d.editable || el.editable))
          if (editable) {
            this.pendingClick = clickPos
            this.fillValue = ''
            const typ = String(el.type || '').toLowerCase()
            this.fillSecret = typ === 'password'
            this.fillDialogVisible = true
          }
        }
      })
    },
    onViewportWheel(e) {
      const img = this.$refs.frameImg
      if (!img || !this.sessionId) return
      const rect = img.getBoundingClientRect()
      let x = e.clientX - rect.left
      let y = e.clientY - rect.top
      if (x < 0 || y < 0 || x > rect.width || y > rect.height) {
        x = rect.width / 2
        y = rect.height / 2
      }
      // 合并短时间内的滚轮，避免请求打爆
      if (!this.wheelPending) {
        this.wheelPending = {
          x,
          y,
          displayWidth: rect.width,
          displayHeight: rect.height,
          deltaX: 0,
          deltaY: 0
        }
      } else {
        this.wheelPending.x = x
        this.wheelPending.y = y
        this.wheelPending.displayWidth = rect.width
        this.wheelPending.displayHeight = rect.height
      }
      this.wheelPending.deltaX += e.deltaX || 0
      this.wheelPending.deltaY += e.deltaY || 0
      if (this.wheelTimer) clearTimeout(this.wheelTimer)
      this.wheelTimer = setTimeout(() => {
        this.flushWheel()
      }, 40)
    },
    flushWheel() {
      if (!this.wheelPending || this.wheelBusy) return
      const payload = Object.assign({ type: 'wheel' }, this.wheelPending)
      this.wheelPending = null
      this.wheelBusy = true
      inputUiRecordSession(Object.assign({
        sessionId: this.sessionId,
        projectId: this.projectId
      }, payload))
        .then(res => {
          const d = (res && res.data) || {}
          if (d.frameB64) this.frameB64 = d.frameB64
          if (d.currentUrl) this.currentUrl = d.currentUrl
        })
        .catch(() => {})
        .finally(() => {
          this.wheelBusy = false
          // 滚动期间又有新 delta，继续刷
          if (this.wheelPending) {
            this.flushWheel()
          }
        })
    },
    confirmFill() {
      if (!this.pendingClick) return
      const payload = Object.assign({
        type: 'fill',
        value: this.fillValue,
        secret: this.fillSecret
      }, this.pendingClick)
      this.fillDialogVisible = false
      this.pendingClick = null
      this.sendInput(payload)
    },
    sendInput(payload, options) {
      const opts = options || {}
      this.inputLoading = true
      inputUiRecordSession(Object.assign({
        sessionId: this.sessionId,
        projectId: this.projectId
      }, payload))
        .then(res => {
          const d = (res && res.data) || {}
          if (d.frameB64) this.frameB64 = d.frameB64
          if (d.currentUrl) this.currentUrl = d.currentUrl
          if (d.step) {
            this.steps = this.steps.concat([d.step])
          }
          if (typeof opts.onDone === 'function') {
            opts.onDone(d)
          }
        })
        .catch(() => {})
        .finally(() => {
          this.inputLoading = false
        })
    },
    navigateToUrl() {
      if (!this.sessionId || !this.currentUrl) return
      this.sendInput({ type: 'navigate', url: this.currentUrl })
    },
    primarySelector(step) {
      const list = (step && step.selectors) || []
      if (!list.length) {
        if (step.action === 'navigate') return step.inputValue || ''
        return ''
      }
      const first = list[0]
      return (first.strategy || 'css') + ': ' + (first.value || '')
    },
    actionTagType(action) {
      if (action === 'navigate') return ''
      if (action === 'fill') return 'warning'
      if (action === 'assert_visible') return 'success'
      return 'primary'
    },
    resetStepEditForm() {
      this.stepEditId = null
      this.stepEditForm = {
        action: 'click',
        selectorStrategy: 'css',
        selectorValue: '',
        inputValue: '',
        assertExpr: 'visible',
        insertAt: null
      }
    },
    openAddStep() {
      if (!this.sessionId) return
      this.stepEditMode = 'add'
      this.resetStepEditForm()
      this.stepEditVisible = true
    },
    openEditStep(step) {
      if (!step || !step.id) {
        this.$message.warning('该步骤无法编辑')
        return
      }
      const first = ((step.selectors || [])[0]) || {}
      this.stepEditMode = 'edit'
      this.stepEditId = step.id
      this.stepEditForm = {
        action: step.action || 'click',
        selectorStrategy: first.strategy || 'css',
        selectorValue: first.value || '',
        inputValue: step.inputValue != null ? String(step.inputValue) : '',
        assertExpr: step.assertExpr || 'visible',
        insertAt: null
      }
      this.stepEditVisible = true
    },
    validateStepEditForm() {
      const form = this.stepEditForm || {}
      if (!form.action) {
        this.$message.warning('请选择动作')
        return false
      }
      if (form.action === 'navigate') {
        if (!(form.inputValue || '').trim()) {
          this.$message.warning('请填写 URL')
          return false
        }
        return true
      }
      if (!(form.selectorValue || '').trim()) {
        this.$message.warning('请填写定位值')
        return false
      }
      if (form.action === 'fill' && form.inputValue == null) {
        this.$message.warning('请填写输入值')
        return false
      }
      return true
    },
    saveStepEdit() {
      if (!this.validateStepEditForm()) return
      const form = this.stepEditForm
      const payload = {
        sessionId: this.sessionId,
        projectId: this.projectId,
        action: form.action,
        selectorStrategy: form.selectorStrategy || 'css',
        selectorValue: (form.selectorValue || '').trim(),
        inputValue: form.inputValue,
        assertExpr: form.assertExpr || 'visible'
      }
      this.stepSaving = true
      const req = this.stepEditMode === 'add'
        ? addUiRecordStep(Object.assign({}, payload, {
          insertAt: form.insertAt || undefined
        }))
        : updateUiRecordStep(Object.assign({}, payload, {
          stepId: this.stepEditId
        }))
      const isAdd = this.stepEditMode === 'add'
      req
        .then(res => {
          const d = (res && res.data) || {}
          const done = () => {
            this.stepEditVisible = false
            this.$message.success(isAdd ? '已添加步骤' : '步骤已更新')
          }
          if (isAdd && d.step) {
            // 有插入位置时序号可能整体变化，重新拉详情更稳
            return getUiRecordSessionDetail({
              sessionId: this.sessionId,
              projectId: this.projectId
            }).then(detailRes => {
              const detail = (detailRes && detailRes.data) || {}
              if (Array.isArray(detail.steps)) this.steps = detail.steps
              else this.steps = this.steps.concat([d.step])
              done()
            })
          }
          if (d.step) {
            this.steps = this.steps.map(s => (s.id === d.step.id ? d.step : s))
          }
          done()
        })
        .catch(() => {})
        .finally(() => {
          this.stepSaving = false
        })
    },
    moveStep(step, direction) {
      if (!step || !step.id) return
      this.stepSaving = true
      moveUiRecordStep({
        sessionId: this.sessionId,
        projectId: this.projectId,
        stepId: step.id,
        direction
      })
        .then(res => {
          const d = (res && res.data) || {}
          if (Array.isArray(d.list)) this.steps = d.list
        })
        .catch(() => {})
        .finally(() => {
          this.stepSaving = false
        })
    },
    removeStep(step) {
      if (!step || !step.id) {
        this.$message.warning('该步骤无法删除')
        return
      }
      this.stepSaving = true
      deleteUiRecordStep({
        sessionId: this.sessionId,
        projectId: this.projectId,
        stepId: step.id
      })
        .then(() => {
          this.steps = this.steps.filter(s => s.id !== step.id)
        })
        .catch(() => {})
        .finally(() => {
          this.stepSaving = false
        })
    },
    doAiRefine() {
      this.refineLoading = true
      aiRefineUiRecordSession({
        sessionId: this.sessionId,
        projectId: this.projectId,
        model: this.model,
        prompt: this.prompt
      })
        .then(res => {
          const d = (res && res.data) || {}
          this.steps = d.list || []
          this.$message.success('AI 润色完成')
        })
        .catch(() => {})
        .finally(() => {
          this.refineLoading = false
        })
    },
    applyReplayFrame(d) {
      if (!d) return
      if (d.frameB64) this.frameB64 = d.frameB64
      if (d.currentUrl) this.currentUrl = d.currentUrl
    },
    async doReplay() {
      if (this.replayLoading) return
      this.replayLoading = true
      this.replayFailSeq = null
      this.replayResults = []
      // 逐步回放：每步刷新画面与结果，页面随流程流动
      this.startFrameLoop(600)
      this.$message.info('正在回放，请留意中间画面…')
      try {
        const prep = await replayUiRecordSession({
          sessionId: this.sessionId,
          projectId: this.projectId,
          mode: 'prepare'
        })
        this.applyReplayFrame((prep && prep.data) || {})
        const total = (this.steps && this.steps.length) || 0
        let allOk = true
        for (let i = 0; i < total; i++) {
          const res = await replayUiRecordSession({
            sessionId: this.sessionId,
            projectId: this.projectId,
            mode: 'step',
            stepIndex: i
          })
          const d = (res && res.data) || {}
          const items = d.results || []
          this.replayResults = this.replayResults.concat(items)
          this.applyReplayFrame(d)
          const failed = items.find(r => !r.ok)
          if (failed) {
            allOk = false
            this.replayFailSeq = failed.seq
            break
          }
        }
        if (allOk && total > 0) {
          this.$message.success('回放通过')
        } else if (total === 0) {
          this.$message.warning('暂无步骤可回放')
        } else {
          this.$message.warning('回放未全部通过，请查看右侧结果')
        }
      } catch (err) {
        const msg = (err && (err.message || err.msg)) || '回放请求失败或超时'
        this.$message.error(msg)
      } finally {
        this.replayLoading = false
        this.startFrameLoop()
        this.refreshFrame(true)
      }
    },
    doSave() {
      this.saveLoading = true
      saveUiRecordSession({
        sessionId: this.sessionId,
        projectId: this.projectId,
        exportScript: true
      })
        .then(res => {
          const d = (res && res.data) || {}
          this.$message.success('已保存自动化资产' + (d.scriptPath ? '，脚本：' + d.scriptPath : ''))
        })
        .catch(() => {})
        .finally(() => {
          this.saveLoading = false
        })
    },
    doExport() {
      this.exportLoading = true
      exportUiRecordSession({
        sessionId: this.sessionId,
        projectId: this.projectId
      })
        .then(res => {
          const d = (res && res.data) || {}
          this.$message.success(d.scriptPath ? ('已导出：' + d.scriptPath) : '导出完成')
        })
        .catch(() => {})
        .finally(() => {
          this.exportLoading = false
        })
    }
  }
}
</script>

<style scoped>
.ui-record-studio {
  height: calc(100vh - 110px);
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
  padding: 8px 12px 12px;
  box-sizing: border-box;
}
.studio-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  padding: 8px 12px;
  margin-bottom: 8px;
}
.toolbar-left {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}
.case-title {
  font-weight: 600;
  color: #111827;
  max-width: 360px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.toolbar-right {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
}
.studio-setup {
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  padding: 24px;
}
.studio-body {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 260px 1fr 300px;
  gap: 8px;
}
.panel {
  background: #fff;
  border: 1px solid #e5e7eb;
  border-radius: 6px;
  padding: 10px;
  min-height: 0;
  overflow: auto;
}
.panel-title {
  font-weight: 600;
  color: #111827;
  margin-bottom: 8px;
}
.step-panel-title {
  display: flex;
  align-items: center;
  justify-content: space-between;
}
.step-actions {
  margin-left: auto;
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
}
.step-actions .el-button {
  margin-left: 0;
  padding: 0 4px;
}
.muted { color: #9ca3af; font-weight: 400; }
.case-brief pre {
  white-space: pre-wrap;
  word-break: break-word;
  background: #f8fafc;
  border-radius: 4px;
  padding: 8px;
  font-size: 12px;
  max-height: 220px;
  overflow: auto;
  margin: 0 0 8px;
}
.brief-label {
  font-size: 12px;
  color: #6b7280;
  margin-bottom: 4px;
}
.center-panel {
  display: flex;
  flex-direction: column;
}
.url-bar {
  display: flex;
  align-items: center;
  margin-bottom: 8px;
}
.fill-tip {
  margin-left: 8px;
  font-size: 12px;
  color: #9ca3af;
}
.viewport-wrap {
  position: relative;
  flex: 1;
  min-height: 360px;
  background: #0f172a;
  border-radius: 4px;
  overflow: hidden;
  cursor: crosshair;
  overscroll-behavior: contain;
}
.viewport-wrap.busy {
  cursor: wait;
  opacity: 0.92;
}
.viewport-img {
  display: block;
  width: 100%;
  height: auto;
  user-select: none;
}
.viewport-empty {
  color: #94a3b8;
  text-align: center;
  padding-top: 120px;
}
.rec-badge {
  position: absolute;
  top: 10px;
  right: 10px;
  background: #dc2626;
  color: #fff;
  font-size: 12px;
  font-weight: 700;
  padding: 2px 8px;
  border-radius: 4px;
}
.viewport-hint {
  margin-top: 6px;
  font-size: 12px;
  color: #6b7280;
}
.step-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.step-item {
  border: 1px solid #e5e7eb;
  border-radius: 4px;
  padding: 8px;
  background: #fafafa;
}
.step-item.fail {
  border-color: #fca5a5;
  background: #fef2f2;
}
.step-head {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-bottom: 4px;
}
.step-body {
  font-size: 12px;
  color: #374151;
  word-break: break-all;
}
.step-body code {
  font-size: 11px;
  background: #f1f5f9;
  padding: 2px 4px;
  border-radius: 3px;
}
.replay-box {
  margin-top: 12px;
  border-top: 1px dashed #e5e7eb;
  padding-top: 8px;
}
.replay-line {
  font-size: 12px;
  margin-bottom: 4px;
}
.replay-line.ok { color: #059669; }
.replay-line.bad { color: #dc2626; }
</style>
