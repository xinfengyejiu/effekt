<template>
  <div class="wb-root" v-loading="bootLoading">
    <aside class="wb-side">
      <div class="wb-side-top">
        <el-button type="primary" size="small" icon="el-icon-plus" class="wb-new" @click="onNewSession">新对话</el-button>
        <el-button size="mini" class="wb-export" :disabled="!activeSessionId" @click="exportMarkdown">导出 MD</el-button>
      </div>
      <div class="wb-session-list">
        <div
          v-for="s in sessions"
          :key="s.id"
          class="wb-session-item"
          :class="{ active: String(s.id) === String(activeSessionId) }"
          @click="selectSession(s.id)"
        >
          <div class="wb-session-title">{{ s.title || '新对话' }}</div>
          <div class="wb-session-meta">{{ formatTime(s.updatedTime) }}</div>
          <el-button
            class="wb-session-del"
            type="text"
            icon="el-icon-delete"
            @click.stop="onDeleteSession(s)"
          />
        </div>
        <div v-if="!sessions.length" class="wb-empty-side">暂无会话，点上方开始</div>
      </div>
    </aside>

    <main class="wb-main">
      <div class="wb-toolbar">
        <div class="wb-toolbar-left">
          <span class="wb-brand">AI 工作台</span>
          <el-tag size="mini" type="info">个人创作 / 复盘</el-tag>
        </div>
        <div class="wb-toolbar-right">
          <span class="wb-label">供应商</span>
          <el-select
            v-model="preferenceId"
            size="mini"
            filterable
            clearable
            placeholder="选择已保存配置"
            style="width: 180px;"
            @change="onPreferenceChange"
          >
            <el-option
              v-for="p in providerConfigs"
              :key="'pref-' + p.id"
              :label="providerOptionLabel(p)"
              :value="p.id"
            />
          </el-select>
          <span class="wb-label">对话模型</span>
          <el-select
            v-model="chatModel"
            size="mini"
            filterable
            allow-create
            default-first-option
            clearable
            placeholder="选择或输入"
            style="width: 220px;"
            @change="onChatModelChange"
          >
            <el-option-group v-if="providerRemoteModels.length" label="当前供应商模型">
              <el-option
                v-for="m in providerRemoteModels"
                :key="'cr-' + m.value"
                :label="m.label"
                :value="m.value"
              />
            </el-option-group>
            <el-option-group v-if="providerSavedModels.length" label="已保存配置中的模型">
              <el-option
                v-for="m in providerSavedModels"
                :key="'cs-' + m.value"
                :label="m.label"
                :value="m.value"
              />
            </el-option-group>
            <el-option-group v-if="platformModelOptions.length" label="平台可选">
              <el-option
                v-for="m in platformModelOptions"
                :key="'cp-' + m.value"
                :label="m.label"
                :value="m.value"
              />
            </el-option-group>
          </el-select>
          <span class="wb-label">生图模型</span>
          <el-select
            v-model="imageModel"
            size="mini"
            filterable
            allow-create
            default-first-option
            clearable
            placeholder="如 dall-e-3 / flux"
            style="width: 220px;"
            @change="onImageModelChange"
          >
            <el-option-group v-if="providerRemoteModels.length" label="当前供应商模型">
              <el-option
                v-for="m in providerRemoteModels"
                :key="'ir-' + m.value"
                :label="m.label"
                :value="m.value"
              />
            </el-option-group>
            <el-option-group v-if="providerSavedImageModels.length" label="已保存配置中的模型">
              <el-option
                v-for="m in providerSavedImageModels"
                :key="'is-' + m.value"
                :label="m.label"
                :value="m.value"
              />
            </el-option-group>
            <el-option-group v-if="platformModelOptions.length" label="平台可选">
              <el-option
                v-for="m in platformModelOptions"
                :key="'ip-' + m.value"
                :label="m.label"
                :value="m.value"
              />
            </el-option-group>
          </el-select>
          <el-button size="mini" type="text" :loading="fetchingModels" :disabled="!preferenceId" @click="refreshProviderModels">拉取模型</el-button>
          <el-button size="mini" type="text" @click="saveImageModelDefault" :disabled="!imageModel || !preferenceId">设为默认生图</el-button>
        </div>
      </div>

      <div v-if="needSetupHint" class="wb-banner">
        尚未配置可用的 API Key / 生图模型。请先打开右上角
        <el-button type="text" @click="openProfile">个人中心</el-button>
        保存多套供应商后，可在上方「供应商」下拉切换，并选择对应对话 / 生图模型。
      </div>
      <div v-else-if="!providerConfigs.length" class="wb-banner">
        还没有自定义供应商配置。可先到
        <el-button type="text" @click="openProfile">个人中心</el-button>
        新增几套，再回来切换使用。
      </div>
      <div v-else-if="preferenceId && !providerRemoteModels.length && !fetchingModels" class="wb-banner">
        当前供应商尚未拉到模型列表。点右上角
        <el-button type="text" :loading="fetchingModels" @click="refreshProviderModels">拉取模型</el-button>
        ，或直接在下拉里手填模型名（支持 allow-create）。
      </div>

      <div ref="msgBox" class="wb-messages">
        <div v-if="!messages.length" class="wb-hero">
          <h2>今天想聊点什么？</h2>
          <p>可以闲聊、写提示词、上传图片说明，也可以点下方技能：生图、本周/本年工作总结。</p>
        </div>
        <div v-for="m in messages" :key="m.id || m._tmpId" class="wb-msg" :class="m.role">
          <div class="wb-bubble">
            <div v-if="m.contentType === 'image'" class="wb-image-card">
              <div class="wb-msg-text">{{ (m.content && m.content.text) || '图片' }}</div>
              <div v-for="(img, idx) in ((m.content && m.content.images) || [])" :key="idx" class="wb-img-wrap">
                <img :src="img.url" alt="generated" />
                <div class="wb-img-actions">
                  <el-button type="text" size="mini" @click="downloadImage(img)">下载</el-button>
                  <el-button type="text" size="mini" @click="copyText(m.content.prompt || '')">复制提示词</el-button>
                  <el-button type="text" size="mini" @click="redraw(m.content.prompt, m.content)">再画一张</el-button>
                  <el-button type="text" size="mini" @click="makeVariant(m.content)">变体</el-button>
                </div>
              </div>
            </div>
            <div v-else-if="m.contentType === 'summary'" class="wb-summary-card">
              <div class="wb-summary-head">
                <el-tag size="mini" type="success">{{ (m.content && m.content.rangeLabel) || '工作总结' }}</el-tag>
                <div>
                  <el-button type="text" size="mini" @click="copyText((m.content && m.content.text) || '')">复制 Markdown</el-button>
                  <el-button type="text" size="mini" :loading="savingDocId === m.id" @click="saveDocDraft(m)">存为文档草稿</el-button>
                </div>
              </div>
              <div v-if="showThinkBlock(m)" class="wb-think" :class="{ streaming: m.streaming && !(m.content && m.content.text) }">
                <div class="wb-think-head" @click="toggleThink(m)">
                  <i :class="isThinkOpen(m) ? 'el-icon-arrow-down' : 'el-icon-arrow-right'" />
                  <span>{{ thinkTitle(m) }}</span>
                  <i v-if="m.streaming && !(m.content && m.content.text)" class="el-icon-loading wb-think-spin" />
                </div>
                <pre v-show="isThinkOpen(m)" class="wb-think-body">{{ (m.content && m.content.reasoning) || (m.streaming ? '正在连接模型并整理思路…' : '') }}</pre>
              </div>
              <div v-if="m.content && m.content.facts" class="wb-facts">
                <span
                  v-for="(label, key) in factLabels"
                  :key="key"
                  class="wb-fact"
                  v-if="m.content.facts.metrics && m.content.facts.metrics[key] != null"
                >
                  {{ label }} {{ m.content.facts.metrics[key] }}
                </span>
                <span v-if="m.content.facts.projectName" class="wb-fact">项目 {{ m.content.facts.projectName }}</span>
              </div>
              <pre v-if="(m.content && m.content.text) || !m.streaming" class="wb-md">{{ (m.content && m.content.text) || '' }}</pre>
              <div v-else class="wb-msg-pending">总结生成中…</div>
            </div>
            <div v-else>
              <div v-if="showThinkBlock(m)" class="wb-think" :class="{ streaming: m.streaming && !(m.content && m.content.text) }">
                <div class="wb-think-head" @click="toggleThink(m)">
                  <i :class="isThinkOpen(m) ? 'el-icon-arrow-down' : 'el-icon-arrow-right'" />
                  <span>{{ thinkTitle(m) }}</span>
                  <i v-if="m.streaming && !(m.content && m.content.text)" class="el-icon-loading wb-think-spin" />
                </div>
                <pre v-show="isThinkOpen(m)" class="wb-think-body">{{ (m.content && m.content.reasoning) || (m.streaming ? '正在连接模型并整理思路…' : '') }}</pre>
              </div>
              <div v-if="(m.content && m.content.text) || !m.streaming" class="wb-msg-text">{{ (m.content && m.content.text) || '' }}</div>
              <div v-else-if="m.streaming" class="wb-msg-pending">回答生成中…</div>
            </div>
            <div class="wb-msg-meta" v-if="m.model">{{ m.model }}</div>
          </div>
        </div>
      </div>

      <div class="wb-composer">
        <div class="wb-chips">
          <el-button size="mini" round :type="pendingMode === 'image' ? 'primary' : 'default'" @click="setMode('image')">生图</el-button>
          <el-button size="mini" round :loading="sending && pendingMode === 'summarize_week'" @click="runSkill('summarize_week')">本周总结</el-button>
          <el-button size="mini" round :loading="sending && pendingMode === 'summarize_year'" @click="runSkill('summarize_year')">本年总结</el-button>
          <el-button size="mini" round @click="applyTone('weekly')">周报口吻</el-button>
          <el-button size="mini" round @click="applyTone('leader')">汇报领导</el-button>
          <el-button size="mini" round @click="applyTone('promo')">晋升提纲</el-button>
          <el-button v-if="pendingMode === 'image'" size="mini" type="text" @click="setMode('chat')">取消生图模式</el-button>
        </div>
        <div v-if="pendingMode === 'image'" class="wb-image-opts">
          <span class="wb-label">尺寸</span>
          <el-select v-model="imageSize" size="mini" style="width: 120px;">
            <el-option label="1024×1024" value="1024x1024" />
            <el-option label="1792×1024" value="1792x1024" />
            <el-option label="1024×1792" value="1024x1792" />
            <el-option label="512×512" value="512x512" />
          </el-select>
          <span class="wb-label">张数</span>
          <el-input-number v-model="imageCount" size="mini" :min="1" :max="4" />
          <el-input v-model="negativePrompt" size="mini" clearable placeholder="反向提示词（可选）" style="width: 220px;" />
        </div>
        <div v-if="isSummaryMode" class="wb-image-opts">
          <span class="wb-label">项目筛选</span>
          <el-select v-model="summaryProjectId" size="mini" clearable filterable placeholder="全部项目" style="width: 200px;">
            <el-option v-for="p in projectOptions" :key="p.id" :label="p.name" :value="p.id" />
          </el-select>
          <span class="wb-label">口吻</span>
          <el-select v-model="summaryTone" size="mini" clearable placeholder="默认" style="width: 140px;">
            <el-option label="周报口吻" value="weekly" />
            <el-option label="向领导汇报" value="leader" />
            <el-option label="晋升提纲" value="promo" />
          </el-select>
        </div>
        <div v-if="attachPreview" class="wb-attach">
          <img :src="attachPreview" alt="attach" />
          <el-button type="text" size="mini" @click="clearAttach">移除图片</el-button>
        </div>
        <div class="wb-input-row">
          <el-upload
            action=""
            :show-file-list="false"
            :auto-upload="false"
            accept="image/*"
            :on-change="onPickImage"
          >
            <el-button size="mini" icon="el-icon-picture-outline" :disabled="sending">看图</el-button>
          </el-upload>
          <el-input
            type="textarea"
            :rows="3"
            v-model="draft"
            :placeholder="inputPlaceholder"
            @keydown.native="onKeydown"
          />
          <el-button type="primary" class="wb-send" :loading="sending" :disabled="!canSend" @click="send">发送</el-button>
        </div>
      </div>
    </main>
  </div>
</template>

<script>
import {
  listWorkbenchSessions,
  createWorkbenchSession,
  deleteWorkbenchSession,
  listWorkbenchMessages,
  postWorkbenchMessage,
  postWorkbenchMessageStream,
  saveWorkbenchDocDraft,
  exportWorkbenchMarkdown
} from '@/api/aiWorkbenchApi'
import {
  fetchUserAiModels,
  getUserAiModels,
  getUserAiPreference,
  saveUserAiPreference
} from '@/api/userAiPreferenceApi'
import { getProjectList } from '@/api/projectApi'

export default {
  name: 'AiWorkbench',
  data() {
    return {
      bootLoading: false,
      sessions: [],
      activeSessionId: null,
      messages: [],
      draft: '',
      sending: false,
      pendingMode: 'chat',
      chatModel: '',
      imageModel: '',
      modelOptions: [],
      providerConfigs: [],
      preferenceId: null,
      providerRemoteModels: [],
      fetchingModels: false,
      pref: {},
      imageSize: '1024x1024',
      imageCount: 1,
      negativePrompt: '',
      summaryProjectId: null,
      summaryTone: '',
      projectOptions: [],
      attachPreview: '',
      attachBase64: '',
      attachMime: 'image/png',
      savingDocId: null,
      streamAbort: null,
      thinkOpenMap: {},
      factLabels: {
        casesCreated: '用例',
        bugsReported: 'Bug',
        exploreSessions: '探索',
        aiTasks: 'AI任务',
        aiReviews: '评审',
        workloadEstimates: '工作量',
        docSharePosts: '分享文',
        flowExecutions: '工作流'
      }
    }
  },
  computed: {
    needSetupHint() {
      const custom = this.pref.provider && this.pref.provider !== 'platform'
      if (custom && !this.pref.hasApiKey) return true
      if (this.pendingMode === 'image' && !this.imageModel) return true
      return false
    },
    isSummaryMode() {
      return this.pendingMode === 'summarize_week' || this.pendingMode === 'summarize_year'
    },
    inputPlaceholder() {
      if (this.pendingMode === 'image') return '描述你想生成的画面…'
      if (this.attachPreview) return '针对这张图提问或说明…'
      return '输入消息，Enter 发送（Shift+Enter 换行）'
    },
    canSend() {
      if (this.sending) return false
      if (this.pendingMode === 'image') return !!(this.draft || '').trim()
      if (this.attachPreview) return !!(this.draft || '').trim()
      return !!(this.draft || '').trim()
    },
    selectedProvider() {
      return (this.providerConfigs || []).find(p => String(p.id) === String(this.preferenceId)) || null
    },
    providerSavedModels() {
      const remote = new Set((this.providerRemoteModels || []).map(m => m.value))
      const seen = new Set()
      const list = []
      ;(this.providerConfigs || []).forEach((p) => {
        const value = (p.model || '').trim()
        if (!value || remote.has(value) || seen.has(value)) return
        seen.add(value)
        list.push({
          value,
          label: `${value}（${p.name || '配置'}）`
        })
      })
      return list
    },
    providerSavedImageModels() {
      const remote = new Set((this.providerRemoteModels || []).map(m => m.value))
      const seen = new Set()
      const list = []
      ;(this.providerConfigs || []).forEach((p) => {
        ;[p.imageModel, p.model].forEach((raw) => {
          const value = (raw || '').trim()
          if (!value || remote.has(value) || seen.has(value)) return
          seen.add(value)
          list.push({
            value,
            label: `${value}（${p.name || '配置'}）`
          })
        })
      })
      return list
    },
    platformModelOptions() {
      const used = new Set([
        ...(this.providerRemoteModels || []).map(m => m.value),
        ...(this.providerSavedModels || []).map(m => m.value),
        ...(this.providerSavedImageModels || []).map(m => m.value)
      ])
      return (this.modelOptions || []).filter(m => m && m.value && !used.has(m.value))
    }
  },
  created() {
    this.bootstrap()
  },
  beforeDestroy() {
    if (this.streamAbort) this.streamAbort.abort()
  },
  methods: {
    openProfile() {
      this.$root.$emit('open-user-profile')
      let p = this.$parent
      while (p) {
        if (typeof p.loadProfile === 'function') {
          p.profileVisible = true
          break
        }
        p = p.$parent
      }
    },
    formatTime(v) {
      if (!v) return ''
      const s = String(v)
      return s.length > 16 ? s.slice(0, 16).replace('T', ' ') : s
    },
    async bootstrap() {
      this.bootLoading = true
      try {
        await Promise.all([this.loadPreference(), this.loadProjects()])
        await this.loadSessions()
        const routeSid = this.$route.params.sessionId
        if (routeSid) {
          await this.selectSession(routeSid)
        } else if (this.sessions.length) {
          await this.selectSession(this.sessions[0].id)
        }
      } finally {
        this.bootLoading = false
      }
    },
    async loadProjects() {
      try {
        const res = await getProjectList({ pageNo: 1, pageSize: 200 })
        const data = (res && res.data) || {}
        const list = data.list || data.records || data.rows || []
        this.projectOptions = Array.isArray(list) ? list : []
      } catch (e) {
        this.projectOptions = []
      }
    },
    providerOptionLabel(p) {
      if (!p) return ''
      const mark = p.isActive ? '（当前）' : ''
      return `${p.name || '未命名'}${mark}`
    },
    onPreferenceChange(id) {
      const hit = (this.providerConfigs || []).find(p => String(p.id) === String(id))
      if (!hit) {
        this.providerRemoteModels = []
        return
      }
      if (hit.model) this.chatModel = hit.model
      if (hit.imageModel) this.imageModel = hit.imageModel
      else if (hit.model) this.imageModel = hit.model
      this.refreshProviderModels(false)
    },
    findProviderByModel(model, kind) {
      const value = (model || '').trim()
      if (!value) return null
      const inRemote = (this.providerRemoteModels || []).some(m => m.value === value)
      if (inRemote && this.selectedProvider) return this.selectedProvider
      return (this.providerConfigs || []).find((p) => {
        if (kind === 'image') {
          return p.imageModel === value || p.model === value
        }
        return p.model === value
      }) || null
    },
    onChatModelChange(model) {
      const hit = this.findProviderByModel(model, 'chat')
      if (hit) this.preferenceId = hit.id
    },
    onImageModelChange(model) {
      const hit = this.findProviderByModel(model, 'image')
      if (hit) this.preferenceId = hit.id
    },
    async refreshProviderModels(showTip) {
      if (!this.preferenceId) {
        this.providerRemoteModels = []
        if (showTip !== false) this.$message.warning('请先选择供应商配置')
        return
      }
      this.fetchingModels = true
      try {
        const res = await fetchUserAiModels({ id: this.preferenceId })
        const list = ((res && res.data) || {}).list || []
        this.providerRemoteModels = list
          .map((item) => {
            const value = item.value || item.id || item
            if (!value) return null
            return { value: String(value), label: item.label || String(value) }
          })
          .filter(Boolean)
        if (showTip !== false) {
          this.$message.success(
            this.providerRemoteModels.length
              ? `已拉取 ${this.providerRemoteModels.length} 个供应商模型`
              : '供应商未返回模型列表，可手动输入模型名'
          )
        }
      } catch (e) {
        this.providerRemoteModels = []
        if (showTip !== false) {
          this.$message.warning('拉取供应商模型失败，仍可手动输入模型名')
        }
      } finally {
        this.fetchingModels = false
      }
    },
    async loadPreference() {
      const [modelsRes, prefRes] = await Promise.all([getUserAiModels(), getUserAiPreference()])
      const models = (modelsRes && modelsRes.data) || {}
      const pref = (prefRes && prefRes.data) || {}
      this.pref = pref
      this.modelOptions = models.list || []
      this.providerConfigs = pref.providers || []
      const active = this.providerConfigs.find(p => p.isActive) || this.providerConfigs[0] || null
      this.preferenceId = (pref.id || (active && active.id) || null)
      const selected = this.providerConfigs.find(p => String(p.id) === String(this.preferenceId)) || pref
      this.chatModel = (selected && selected.model) || pref.model || models.defaultModel || ''
      this.imageModel = (selected && selected.imageModel) || pref.imageModel || ''
      if (this.preferenceId) {
        await this.refreshProviderModels(false)
      } else {
        this.providerRemoteModels = []
      }
    },
    async loadSessions() {
      const res = await listWorkbenchSessions()
      this.sessions = ((res && res.data) || {}).list || []
    },
    async ensureSession() {
      if (this.activeSessionId) return this.activeSessionId
      const res = await createWorkbenchSession({
        chatModel: this.chatModel,
        imageModel: this.imageModel
      })
      const s = (res && res.data) || {}
      await this.loadSessions()
      this.activeSessionId = s.id
      return s.id
    },
    async onNewSession() {
      const res = await createWorkbenchSession({
        chatModel: this.chatModel,
        imageModel: this.imageModel
      })
      const s = (res && res.data) || {}
      await this.loadSessions()
      await this.selectSession(s.id)
      this.draft = ''
      this.pendingMode = 'chat'
      this.clearAttach()
    },
    async selectSession(id) {
      this.activeSessionId = id
      const res = await listWorkbenchMessages(id)
      const data = (res && res.data) || {}
      this.messages = data.list || []
      const sess = data.session || {}
      if (sess.chatModel) this.chatModel = sess.chatModel
      if (sess.imageModel) this.imageModel = sess.imageModel
      this.$nextTick(this.scrollBottom)
      if (String(this.$route.params.sessionId || '') !== String(id)) {
        this.$router.replace({ path: `/ai-workbench/s/${id}` }).catch(() => {})
      }
    },
    async onDeleteSession(s) {
      await this.$confirm(`删除会话「${s.title || s.id}」？`, '提示', { type: 'warning' })
      await deleteWorkbenchSession(s.id)
      if (String(this.activeSessionId) === String(s.id)) {
        this.activeSessionId = null
        this.messages = []
      }
      await this.loadSessions()
      if (!this.activeSessionId && this.sessions.length) {
        await this.selectSession(this.sessions[0].id)
      }
    },
    setMode(mode) {
      this.pendingMode = mode || 'chat'
      if (mode !== 'image') this.negativePrompt = ''
    },
    applyTone(tone) {
      this.summaryTone = tone
      if (!this.isSummaryMode) this.pendingMode = 'summarize_week'
      const map = {
        weekly: '请用周报口吻写一份总结',
        leader: '请用向领导汇报的口吻写总结，突出成果与风险',
        promo: '请按晋升材料提纲风格整理贡献与证据'
      }
      this.draft = map[tone] || this.draft
    },
    onKeydown(ev) {
      if (ev.key === 'Enter' && !ev.shiftKey) {
        ev.preventDefault()
        this.send()
      }
    },
    scrollBottom() {
      const el = this.$refs.msgBox
      if (el) el.scrollTop = el.scrollHeight
    },
    thinkKey(m) {
      return String((m && (m.id || m._tmpId)) || '')
    },
    showThinkBlock(m) {
      if (!m) return false
      if (m.streaming) return true
      return !!(m.content && m.content.reasoning)
    },
    thinkTitle(m) {
      const hasText = !!(m && m.content && String(m.content.text || '').trim())
      if (m && m.streaming && !hasText) return '深度思考中'
      if (m && m.content && m.content.reasoning) return '详细思考过程'
      return '思考过程'
    },
    isThinkOpen(m) {
      const key = this.thinkKey(m)
      if (!key) return true
      if (Object.prototype.hasOwnProperty.call(this.thinkOpenMap, key)) {
        return !!this.thinkOpenMap[key]
      }
      return !!(m && m.streaming)
    },
    toggleThink(m) {
      const key = this.thinkKey(m)
      if (!key) return
      this.$set(this.thinkOpenMap, key, !this.isThinkOpen(m))
    },
    async runSkill(mode) {
      this.pendingMode = mode
      this.draft = mode === 'summarize_year' ? '请根据我的平台工作数据写本年总结' : '请根据我的平台工作数据写本周总结'
      await this.send()
    },
    async redraw(prompt, content) {
      this.pendingMode = 'image'
      this.draft = prompt || ''
      if (content && content.size) this.imageSize = content.size
      if (content && content.negativePrompt) this.negativePrompt = content.negativePrompt
      if (this.draft) await this.send()
    },
    async makeVariant(content) {
      this.pendingMode = 'image'
      const base = (content && content.prompt) || ''
      this.draft = base ? `${base}\n\n（请在保持主体一致的前提下生成变体）` : '请生成上一张图的变体'
      if (content && content.size) this.imageSize = content.size
      this.imageCount = Math.max(this.imageCount, 2)
      await this.send()
    },
    onPickImage(file) {
      const raw = file && (file.raw || file)
      if (!raw) return
      const reader = new FileReader()
      reader.onload = () => {
        const result = String(reader.result || '')
        this.attachPreview = result
        this.attachBase64 = result
        this.attachMime = (raw.type || 'image/png')
        this.pendingMode = 'chat'
      }
      reader.readAsDataURL(raw)
    },
    clearAttach() {
      this.attachPreview = ''
      this.attachBase64 = ''
      this.attachMime = 'image/png'
    },
    buildPayload(text, mode) {
      const payload = {
        text,
        mode,
        model: this.chatModel,
        imageModel: this.imageModel,
        preferenceId: this.preferenceId || undefined
      }
      if (mode === 'image') {
        payload.size = this.imageSize
        payload.n = this.imageCount
        payload.negativePrompt = this.negativePrompt || ''
      }
      if (mode === 'summarize_week' || mode === 'summarize_year') {
        if (this.summaryProjectId) payload.projectId = this.summaryProjectId
        if (this.summaryTone) payload.tone = this.summaryTone
      }
      if (this.attachBase64 && mode !== 'image') {
        payload.mode = 'vision'
        payload.imageBase64 = this.attachBase64
        payload.imageMime = this.attachMime
      }
      return payload
    },
    async send() {
      const text = (this.draft || '').trim()
      let mode = this.pendingMode || 'chat'
      if (mode === 'chat' && !text && !this.attachBase64) return
      if (mode === 'image' && !text) {
        this.$message.warning('请输入生图描述')
        return
      }
      if (mode === 'image' && !this.imageModel) {
        this.$message.warning('请先选择生图模型（或在个人中心设置默认生图模型）')
        return
      }
      this.sending = true
      try {
        const sid = await this.ensureSession()
        const payload = this.buildPayload(text, mode)
        const useStream = payload.mode !== 'image' && payload.mode !== 'vision'
        if (useStream) {
          await this.sendStream(sid, payload)
        } else {
          const res = await postWorkbenchMessage(sid, payload)
          const data = (res && res.data) || {}
          if (data.userMessage) this.messages.push(data.userMessage)
          if (data.assistantMessage) this.messages.push(data.assistantMessage)
          if (data.error) this.$message.warning(data.error)
        }
        this.draft = ''
        this.clearAttach()
        if (mode !== 'image') this.pendingMode = 'chat'
        await this.loadSessions()
        this.$nextTick(this.scrollBottom)
      } catch (e) {
        // interceptor / stream handler
      } finally {
        this.sending = false
      }
    },
    sendStream(sid, payload) {
      return new Promise((resolve, reject) => {
        const tmpId = `tmp-${Date.now()}`
        const userTmpId = `tmp-user-${Date.now()}`
        // 立刻在对话框插入用户消息 + 助手气泡，流式填充思考/回答
        const optimisticUser = {
          _tmpId: userTmpId,
          id: userTmpId,
          role: 'user',
          contentType: 'text',
          content: { text: payload.text || '', mode: payload.mode },
          model: payload.model || this.chatModel
        }
        const assistant = {
          _tmpId: tmpId,
          id: tmpId,
          role: 'assistant',
          contentType: (payload.mode || '').indexOf('summarize') === 0 ? 'summary' : 'text',
          content: { text: '', reasoning: '' },
          model: this.chatModel,
          streaming: true
        }
        this.messages.push(optimisticUser)
        this.messages.push(assistant)
        this.$set(this.thinkOpenMap, tmpId, true)
        this.$nextTick(this.scrollBottom)

        const patchAssistant = () => {
          const idx = this.messages.findIndex(m => m._tmpId === tmpId || m.id === tmpId)
          if (idx >= 0) this.$set(this.messages, idx, Object.assign({}, assistant))
        }

        const handle = postWorkbenchMessageStream(
          sid,
          payload,
          (evt) => {
            if (!evt || !evt.type) return
            if (evt.type === 'user' && evt.message) {
              const uidx = this.messages.findIndex(m => m._tmpId === userTmpId)
              if (uidx >= 0) this.$set(this.messages, uidx, evt.message)
              else this.messages.splice(this.messages.findIndex(m => m._tmpId === tmpId), 0, evt.message)
              this.$nextTick(this.scrollBottom)
            } else if (evt.type === 'facts' && evt.facts) {
              assistant.content.facts = evt.facts
              assistant.content.rangeLabel = evt.facts.rangeLabel
              assistant.contentType = 'summary'
              patchAssistant()
            } else if (evt.type === 'reasoning') {
              assistant.content.reasoning = (assistant.content.reasoning || '') + (evt.text || '')
              this.$set(this.thinkOpenMap, tmpId, true)
              patchAssistant()
              this.$nextTick(this.scrollBottom)
            } else if (evt.type === 'delta') {
              assistant.content.text = (assistant.content.text || '') + (evt.text || '')
              patchAssistant()
              this.$nextTick(this.scrollBottom)
            } else if (evt.type === 'error') {
              if (evt.message) {
                assistant.content.text = evt.message
                assistant.streaming = false
                patchAssistant()
                this.$message.warning(evt.message)
              }
            } else if (evt.type === 'done') {
              const finalMsg = evt.assistantMessage
              const idx = this.messages.findIndex(m => m._tmpId === tmpId || m.id === tmpId)
              if (finalMsg && idx >= 0) {
                // 保留流式过程中已展示的思考内容，避免被空 reasoning 覆盖
                if (!(finalMsg.content && finalMsg.content.reasoning) && assistant.content.reasoning) {
                  finalMsg.content = Object.assign({}, finalMsg.content || {}, {
                    reasoning: assistant.content.reasoning
                  })
                }
                this.$set(this.messages, idx, Object.assign({}, finalMsg, { streaming: false }))
                if (finalMsg.id) this.$set(this.thinkOpenMap, String(finalMsg.id), !!((finalMsg.content || {}).reasoning))
              } else if (finalMsg) {
                this.messages.push(Object.assign({}, finalMsg, { streaming: false }))
              } else {
                assistant.streaming = false
                patchAssistant()
              }
            }
          },
          (err) => {
            assistant.streaming = false
            assistant.content.text = (err && err.message) || '流式请求失败'
            patchAssistant()
            this.$message.error(assistant.content.text)
            reject(err)
          },
          () => {
            assistant.streaming = false
            patchAssistant()
            resolve()
          }
        )
        this.streamAbort = handle
        handle.promise.then(resolve).catch(reject)
      })
    },
    async saveDocDraft(m) {
      if (!m || !m.id || String(m.id).indexOf('tmp-') === 0) {
        this.$message.warning('请等待总结生成完成后再保存')
        return
      }
      this.savingDocId = m.id
      try {
        const res = await saveWorkbenchDocDraft(m.id, {
          title: ((m.content && m.content.rangeLabel) || '') + '工作总结'
        })
        const post = ((res && res.data) || {}).post || {}
        this.$message.success(post.id ? `已存为文档草稿 #${post.id}` : '已存为文档分享草稿')
      } finally {
        this.savingDocId = null
      }
    },
    async exportMarkdown() {
      if (!this.activeSessionId) return
      const res = await exportWorkbenchMarkdown(this.activeSessionId)
      const data = (res && res.data) || {}
      const md = data.markdown || ''
      if (!md) {
        this.$message.warning('暂无可导出内容')
        return
      }
      const blob = new Blob([md], { type: 'text/markdown;charset=utf-8' })
      const a = document.createElement('a')
      a.href = URL.createObjectURL(blob)
      a.download = data.filename || 'ai-workbench.md'
      a.click()
      URL.revokeObjectURL(a.href)
      this.$message.success('已导出 Markdown')
    },
    copyText(text) {
      const t = text || ''
      if (!t) return
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(t).then(() => this.$message.success('已复制'))
        return
      }
      const ta = document.createElement('textarea')
      ta.value = t
      document.body.appendChild(ta)
      ta.select()
      document.execCommand('copy')
      document.body.removeChild(ta)
      this.$message.success('已复制')
    },
    downloadImage(img) {
      if (!img || !img.url) return
      const a = document.createElement('a')
      a.href = img.url
      a.download = 'ai-workbench.png'
      a.target = '_blank'
      a.click()
    },
    saveImageModelDefault() {
      if (!this.imageModel) return
      const current = this.selectedProvider || this.pref
      if (!current || !current.id) {
        this.$message.warning('请先在个人中心保存一套供应商配置')
        return
      }
      const payload = {
        id: current.id,
        name: current.name || '默认配置',
        provider: current.provider || 'platform',
        model: this.chatModel || current.model || '',
        imageModel: this.imageModel,
        useCustom: current.provider && current.provider !== 'platform',
        apiBase: current.apiBase || '',
        apiKey: current.hasApiKey ? '******' : '',
        setActive: true
      }
      saveUserAiPreference(payload).then((res) => {
        const data = (res && res.data) || {}
        this.pref = data
        this.providerConfigs = data.providers || this.providerConfigs
        this.preferenceId = data.id || current.id
        this.$message.success('已写入该供应商配置的默认生图模型')
      })
    }
  }
}
</script>

<style scoped>
.wb-root {
  display: flex;
  height: calc(100vh - 110px);
  background: #f5f7fb;
  border-radius: 8px;
  overflow: hidden;
  border: 1px solid #e5e7eb;
}
.wb-side {
  width: 260px;
  background: #fff;
  border-right: 1px solid #e5e7eb;
  display: flex;
  flex-direction: column;
}
.wb-side-top { padding: 12px; display: flex; flex-direction: column; gap: 8px; }
.wb-new, .wb-export { width: 100%; }
.wb-session-list { flex: 1; overflow: auto; padding: 0 8px 12px; }
.wb-session-item {
  position: relative;
  padding: 10px 28px 10px 10px;
  border-radius: 8px;
  cursor: pointer;
  margin-bottom: 4px;
}
.wb-session-item:hover, .wb-session-item.active { background: #eff6ff; }
.wb-session-title {
  font-size: 13px;
  color: #111827;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.wb-session-meta { font-size: 11px; color: #9ca3af; margin-top: 2px; }
.wb-session-del { position: absolute; right: 2px; top: 8px; color: #9ca3af; }
.wb-empty-side { color: #9ca3af; font-size: 12px; padding: 16px 8px; }
.wb-main { flex: 1; min-width: 0; display: flex; flex-direction: column; }
.wb-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 10px 16px;
  background: #fff;
  border-bottom: 1px solid #e5e7eb;
  flex-wrap: wrap;
}
.wb-toolbar-left, .wb-toolbar-right { display: flex; align-items: center; gap: 8px; flex-wrap: wrap; }
.wb-brand { font-weight: 700; color: #111827; }
.wb-label { font-size: 12px; color: #6b7280; }
.wb-banner {
  margin: 10px 16px 0;
  padding: 10px 12px;
  background: #fffbeb;
  border: 1px solid #fde68a;
  border-radius: 8px;
  color: #92400e;
  font-size: 13px;
}
.wb-messages {
  flex: 1;
  overflow: auto;
  padding: 20px 16px;
}
.wb-hero {
  max-width: 720px;
  margin: 48px auto;
  text-align: center;
  color: #4b5563;
}
.wb-hero h2 { color: #111827; margin: 0 0 8px; font-size: 24px; }
.wb-msg { display: flex; margin-bottom: 14px; }
.wb-msg.user { justify-content: flex-end; }
.wb-msg.assistant { justify-content: flex-start; }
.wb-bubble {
  max-width: min(760px, 92%);
  padding: 12px 14px;
  border-radius: 14px;
  background: #fff;
  border: 1px solid #e5e7eb;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
.wb-msg.user .wb-bubble {
  background: #2563eb;
  border-color: #2563eb;
  color: #fff;
}
.wb-msg-text { white-space: pre-wrap; word-break: break-word; font-size: 14px; line-height: 1.7; }
.wb-msg-meta { margin-top: 6px; font-size: 11px; opacity: 0.65; }
.wb-img-wrap img { max-width: 100%; border-radius: 8px; display: block; margin-top: 8px; }
.wb-img-actions { margin-top: 4px; }
.wb-summary-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; gap: 8px; }
.wb-facts { display: flex; flex-wrap: wrap; gap: 6px; margin-bottom: 8px; }
.wb-fact {
  font-size: 12px;
  background: #f1f5f9;
  color: #334155;
  border-radius: 999px;
  padding: 2px 8px;
}
.wb-md {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  font-size: 14px;
  line-height: 1.7;
  color: #1f2937;
}
.wb-think {
  margin-bottom: 10px;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  background: linear-gradient(180deg, #f8fafc 0%, #f1f5f9 100%);
  overflow: hidden;
}
.wb-think.streaming {
  border-color: #93c5fd;
  box-shadow: 0 0 0 1px rgba(59, 130, 246, 0.08);
}
.wb-think-head {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  font-size: 12px;
  color: #64748b;
  cursor: pointer;
  user-select: none;
}
.wb-think-spin { margin-left: auto; color: #3b82f6; }
.wb-think-body {
  margin: 0;
  padding: 0 10px 10px;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  font-size: 12px;
  line-height: 1.65;
  color: #475569;
  max-height: 320px;
  overflow: auto;
}
.wb-msg-pending {
  font-size: 13px;
  color: #94a3b8;
  padding-top: 2px;
}
.wb-composer {
  padding: 10px 16px 16px;
  background: #fff;
  border-top: 1px solid #e5e7eb;
}
.wb-chips { margin-bottom: 8px; display: flex; flex-wrap: wrap; gap: 6px; }
.wb-image-opts {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
  margin-bottom: 8px;
}
.wb-attach {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}
.wb-attach img {
  height: 56px;
  border-radius: 6px;
  border: 1px solid #e5e7eb;
}
.wb-input-row { display: flex; gap: 10px; align-items: flex-end; max-width: 880px; margin: 0 auto; }
.wb-input-row .el-textarea { flex: 1; }
.wb-send { height: 40px; }
</style>
