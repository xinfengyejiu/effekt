<template>
  <div class="api-auto-studio" v-loading="bootLoading">
    <div class="studio-toolbar">
      <div class="toolbar-left">
        <el-button type="text" icon="el-icon-arrow-left" @click="goBack">返回用例</el-button>
        <span class="case-title">{{ caseTitle || '接口自动化工作室' }}</span>
        <el-tag v-if="caseKey" size="mini" type="info">{{ caseKey }}</el-tag>
        <el-tag size="mini" :type="status === 'ready' ? 'success' : 'warning'">{{ statusLabel }}</el-tag>
      </div>
      <div class="toolbar-right">
        <el-input
          v-model="baseUrl"
          size="mini"
          placeholder="API 网关，如 https://host（不要填 /docs）"
          style="width: 320px; margin-right: 8px;"
          @change="saveBaseUrl" />
        <el-button size="mini" :loading="importLoading" @click="reimportVisible = true">重新导入文档</el-button>
        <el-button size="mini" :disabled="!steps.length" :loading="scriptLoading" @click="loadScriptPreview">脚本预览</el-button>
        <el-button size="mini" type="success" :disabled="!steps.length" :loading="saveLoading" @click="saveAsset">保存资产</el-button>
        <el-button size="mini" type="primary" :disabled="!selectedOps.length" :loading="stepSaving" @click="addSelectedOps">
          加入步骤 ({{ selectedOps.length }})
        </el-button>
      </div>
    </div>

    <div class="studio-body">
      <div class="panel left-panel">
        <div class="panel-title">手工用例对照</div>
        <div class="brief-label">步骤</div>
        <pre>{{ caseStepsText || '无' }}</pre>
        <div class="brief-label">期望结果</div>
        <pre>{{ expectedResults || '无' }}</pre>
        <div class="brief-label">文档源</div>
        <div class="muted">{{ sourceType }} · {{ sourceRef || '未设置' }}</div>
        <div class="muted" style="margin-top: 6px;">已导入接口 {{ operationTotal }} 个</div>
      </div>

      <div class="panel center-panel">
        <div class="ops-toolbar">
          <el-input
            v-model="opKeyword"
            size="mini"
            clearable
            placeholder="搜索 method / path / 名称"
            style="width: 220px;"
            @keyup.enter.native="loadOperations"
            @clear="loadOperations" />
          <el-select v-model="opTag" size="mini" clearable placeholder="分类/Tag" style="width: 140px; margin-left: 8px;" @change="loadOperations">
            <el-option v-for="t in opTags" :key="t" :label="t" :value="t" />
          </el-select>
          <el-button size="mini" style="margin-left: 8px;" @click="loadOperations">刷新</el-button>
        </div>
        <div class="ops-list" v-loading="opsLoading">
          <el-checkbox-group v-model="selectedOps">
            <div v-for="op in operations" :key="op.id" class="op-item" @click="previewOp(op)">
              <el-checkbox :label="op.id" @click.native.stop>{{ '' }}</el-checkbox>
              <el-tag size="mini" :type="methodTag(op.method)">{{ op.method }}</el-tag>
              <span class="op-path">{{ op.path }}</span>
              <span class="op-name muted">{{ op.name }}</span>
            </div>
          </el-checkbox-group>
          <el-empty v-if="!operations.length" description="请先导入接口文档" :image-size="64" />
        </div>
        <div class="debug-box" v-if="activeStep || draftOp">
          <div class="panel-title">在线调试</div>
          <el-form size="mini" label-width="72px">
            <el-form-item label="Method">
              <el-select v-model="debugForm.method" style="width: 120px;">
                <el-option v-for="m in methods" :key="m" :label="m" :value="m" />
              </el-select>
              <el-input v-model="debugForm.path" style="width: calc(100% - 128px); margin-left: 8px;" />
            </el-form-item>
            <el-form-item label="Query">
              <el-input v-model="debugForm.queryText" type="textarea" :rows="2" placeholder='JSON 对象，如 {"id":1}' />
            </el-form-item>
            <el-form-item label="Headers">
              <el-input v-model="debugForm.headersText" type="textarea" :rows="2" placeholder='JSON 对象' />
            </el-form-item>
            <el-form-item label="Body">
              <el-input v-model="debugForm.bodyText" type="textarea" :rows="4" :placeholder="'JSON Body，可用 {{token}}'" />
            </el-form-item>
            <el-form-item label="提取">
              <el-input
                v-model="debugForm.extractsText"
                type="textarea"
                :rows="2"
                placeholder='[{"name":"token","from":"body","expr":"$.data.token"}]' />
            </el-form-item>
            <el-form-item label="断言">
              <el-input
                v-model="debugForm.assertsText"
                type="textarea"
                :rows="2"
                placeholder='[{"type":"status","expected":200},{"type":"jsonpath","expr":"$.code","op":"eq","expected":0}]' />
            </el-form-item>
            <el-form-item>
              <el-button type="primary" size="mini" :loading="debugLoading" @click="sendDebug">发送</el-button>
              <el-button size="mini" :disabled="!activeStep" :loading="stepSaving" @click="saveActiveStep">保存步骤参数</el-button>
            </el-form-item>
          </el-form>
          <div class="debug-result" v-if="debugResult">
            <div>
              状态：
              <span :class="debugResult.ok ? 'ok' : 'bad'">{{ debugResult.status || 'ERR' }}</span>
              · {{ debugResult.durationMs }}ms
              <span v-if="debugResult.error" class="bad"> · {{ debugResult.error }}</span>
            </div>
            <div v-if="debugResult.assertResults && debugResult.assertResults.length" class="assert-box">
              <div v-for="(ar, ai) in debugResult.assertResults" :key="ai" :class="ar.ok ? 'ok' : 'bad'">
                断言{{ ai + 1 }}: {{ ar.ok ? '通过' : '失败' }} · {{ ar.detail }}
              </div>
            </div>
            <div v-if="debugResult.extractedVars && Object.keys(debugResult.extractedVars).length" class="muted">
              提取变量：{{ formatBody(debugResult.extractedVars) }}
            </div>
            <pre>{{ formatBody(debugResult.body) }}</pre>
          </div>
        </div>
      </div>

      <div class="panel right-panel">
        <div class="panel-title step-panel-title">
          <span>自动化步骤 <span class="muted">({{ steps.length }})</span></span>
          <el-button type="text" size="mini" @click="openAddStep">添加</el-button>
        </div>
        <div class="step-list">
          <div
            v-for="(step, index) in steps"
            :key="step.id"
            class="step-item"
            :class="{ active: activeStep && activeStep.id === step.id }"
            @click="selectStep(step)">
            <div class="step-head">
              <el-tag size="mini">{{ step.seq }}</el-tag>
              <el-tag size="mini" :type="methodTag(step.method)">{{ step.method }}</el-tag>
              <span class="step-actions">
                <el-button type="text" size="mini" :disabled="index === 0" @click.stop="moveStep(step, 'up')">上</el-button>
                <el-button type="text" size="mini" :disabled="index === steps.length - 1" @click.stop="moveStep(step, 'down')">下</el-button>
                <el-button type="text" size="mini" @click.stop="removeStep(step)">删</el-button>
              </span>
            </div>
            <div class="step-body">{{ step.path }}</div>
            <div class="step-body muted" v-if="step.debugResult && step.debugResult.status">
              上次调试：{{ step.debugResult.status }} / {{ step.debugResult.durationMs }}ms
            </div>
          </div>
          <el-empty v-if="!steps.length" description="勾选左侧接口后点「加入步骤」" :image-size="56" />
        </div>
      </div>
    </div>

    <el-dialog title="重新导入文档" :visible.sync="reimportVisible" width="520px" append-to-body>
      <el-form label-width="100px" size="small">
        <el-form-item label="文档源类型">
          <el-select v-model="reimportForm.sourceType" style="width: 100%;">
            <el-option label="OpenAPI / Swagger" value="openapi" />
            <el-option label="YApi" value="yapi" />
            <el-option label="Apifox" value="apifox" />
            <el-option label="项目 Mock 文档" value="mock_document" />
            <el-option label="粘贴 JSON" value="manual" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="reimportForm.sourceType === 'mock_document'" label="Mock 文档">
          <el-select v-model="reimportForm.mockDocumentId" filterable style="width: 100%;">
            <el-option v-for="d in mockDocs" :key="d.id" :label="d.name" :value="d.id" />
          </el-select>
        </el-form-item>
        <el-form-item v-else-if="reimportForm.sourceType !== 'manual'" label="文档 URL">
          <el-input v-model="reimportForm.url" placeholder="优先 .../openapi.json；填 /docs 会自动尝试 openapi.json" />
        </el-form-item>
        <el-form-item v-else label="JSON">
          <el-input v-model="reimportForm.raw" type="textarea" :rows="6" />
        </el-form-item>
        <el-form-item label="拉取 Token">
          <el-input v-model="reimportForm.token" show-password />
        </el-form-item>
      </el-form>
      <span slot="footer">
        <el-button size="small" @click="reimportVisible = false">取消</el-button>
        <el-button type="primary" size="small" :loading="importLoading" @click="doReimport">导入</el-button>
      </span>
    </el-dialog>

    <el-dialog title="添加步骤" :visible.sync="addStepVisible" width="480px" append-to-body>
      <el-form label-width="80px" size="small">
        <el-form-item label="Method">
          <el-select v-model="addStepForm.method" style="width: 100%;">
            <el-option v-for="m in methods" :key="m" :label="m" :value="m" />
          </el-select>
        </el-form-item>
        <el-form-item label="Path">
          <el-input v-model="addStepForm.path" placeholder="/api/xxx" />
        </el-form-item>
        <el-form-item label="名称">
          <el-input v-model="addStepForm.name" />
        </el-form-item>
      </el-form>
      <span slot="footer">
        <el-button size="small" @click="addStepVisible = false">取消</el-button>
        <el-button type="primary" size="small" :loading="stepSaving" @click="confirmAddStep">确定</el-button>
      </span>
    </el-dialog>

    <el-dialog title="pytest 脚本预览" :visible.sync="scriptVisible" width="720px" append-to-body>
      <pre class="script-pre">{{ scriptPreview }}</pre>
      <span slot="footer">
        <el-button size="small" @click="scriptVisible = false">关闭</el-button>
        <el-button size="small" type="primary" :loading="saveLoading" @click="saveAsset">保存资产并导出</el-button>
      </span>
    </el-dialog>

    <el-dialog title="资产已保存" :visible.sync="savedVisible" width="480px" append-to-body>
      <div v-if="savedInfo">
        <p>版本 v{{ savedInfo.version }} · 步骤 {{ savedInfo.stepCount }} · is_auto=1</p>
        <p class="muted" v-if="savedInfo.scriptPath">脚本：{{ savedInfo.scriptPath }}</p>
        <p>可前往计划自动化执行，或继续在工作室调试。</p>
      </div>
      <span slot="footer">
        <el-button size="small" @click="savedVisible = false">继续编辑</el-button>
        <el-button size="small" type="primary" @click="goAutomation">去计划自动化执行</el-button>
      </span>
    </el-dialog>
  </div>
</template>

<script>
import {
  getApiAutoSessionDetail,
  listApiAutoOperations,
  listApiAutoMockDocuments,
  importApiAutoDoc,
  addApiAutoStepsFromOperations,
  addApiAutoStep,
  updateApiAutoStep,
  deleteApiAutoStep,
  moveApiAutoStep,
  updateApiAutoSession,
  debugApiAutoRequest,
  previewApiAutoScript,
  saveApiAutoAsset
} from '@/api/caseApi'

export default {
  name: 'ApiAutoStudio',
  data() {
    return {
      bootLoading: false,
      sessionId: null,
      projectId: null,
      caseId: null,
      caseTitle: '',
      caseKey: '',
      caseStepsText: '',
      expectedResults: '',
      sourceType: '',
      sourceRef: '',
      status: 'open',
      baseUrl: '',
      steps: [],
      operations: [],
      operationTotal: 0,
      opTags: [],
      opKeyword: '',
      opTag: '',
      selectedOps: [],
      opsLoading: false,
      importLoading: false,
      stepSaving: false,
      debugLoading: false,
      scriptLoading: false,
      saveLoading: false,
      activeStep: null,
      draftOp: null,
      debugForm: {
        method: 'GET',
        path: '',
        queryText: '{}',
        headersText: '{}',
        bodyText: '',
        extractsText: '[]',
        assertsText: '[{"type":"status","expected":200}]'
      },
      debugResult: null,
      methods: ['GET', 'POST', 'PUT', 'PATCH', 'DELETE', 'HEAD', 'OPTIONS'],
      reimportVisible: false,
      reimportForm: {
        sourceType: 'openapi',
        url: '',
        raw: '',
        mockDocumentId: null,
        token: ''
      },
      mockDocs: [],
      addStepVisible: false,
      addStepForm: { method: 'GET', path: '', name: '' },
      scriptVisible: false,
      scriptPreview: '',
      savedVisible: false,
      savedInfo: null
    }
  },
  computed: {
    statusLabel() {
      if (this.status === 'ready') return '文档已导入'
      if (this.status === 'saved') return '已保存资产'
      return '未导入文档'
    }
  },
  created() {
    this.sessionId = this.$route.query.sessionId
    this.projectId = this.$route.query.projectId
    this.caseId = this.$route.query.caseId
    this.boot()
  },
  methods: {
    goBack() {
      this.$router.push({
        path: '/test-platform/case',
        query: { projectId: this.projectId }
      })
    },
    methodTag(m) {
      const u = String(m || '').toUpperCase()
      if (u === 'GET') return 'success'
      if (u === 'POST') return ''
      if (u === 'DELETE') return 'danger'
      return 'warning'
    },
    formatBody(body) {
      if (body == null) return ''
      if (typeof body === 'string') return body
      try {
        return JSON.stringify(body, null, 2)
      } catch (e) {
        return String(body)
      }
    },
    parseJsonField(text, fallback) {
      const raw = String(text || '').trim()
      if (!raw) return fallback
      try {
        return JSON.parse(raw)
      } catch (e) {
        this.$message.warning('JSON 格式不正确')
        throw e
      }
    },
    boot() {
      if (!this.sessionId) {
        this.$message.error('缺少 sessionId')
        return
      }
      this.bootLoading = true
      getApiAutoSessionDetail({ sessionId: this.sessionId, projectId: this.projectId })
        .then(res => {
          this.applySession((res && res.data) || {})
          return this.loadOperations()
        })
        .catch(() => {})
        .finally(() => {
          this.bootLoading = false
        })
      listApiAutoMockDocuments({ projectId: this.projectId })
        .then(res => {
          this.mockDocs = ((res && res.data) || {}).list || []
        })
        .catch(() => {})
    },
    applySession(d) {
      this.caseTitle = d.caseTitle || ''
      this.caseKey = d.caseKey || ''
      this.caseStepsText = this.formatSteps(d.caseSteps)
      this.expectedResults = d.expectedResults || ''
      this.sourceType = d.sourceType || ''
      this.sourceRef = d.sourceRef || ''
      this.status = d.status || 'open'
      this.baseUrl = this.normalizeBaseUrlLocal(d.baseUrl || '')
      this.steps = d.steps || []
      this.operationTotal = d.operationCount || 0
      if (d.importError) {
        this.$message.warning(d.importError)
      }
    },
    formatSteps(steps) {
      if (!steps) return ''
      if (typeof steps === 'string') return steps
      if (Array.isArray(steps)) {
        return steps.map((s, i) => (i + 1) + '. ' + (s.content || s.description || JSON.stringify(s))).join('\n')
      }
      return String(steps)
    },
    loadOperations() {
      this.opsLoading = true
      return listApiAutoOperations({
        sessionId: this.sessionId,
        projectId: this.projectId,
        keyword: this.opKeyword || undefined,
        tag: this.opTag || undefined,
        pageNo: 1,
        pageSize: 100
      })
        .then(res => {
          const d = (res && res.data) || {}
          this.operations = d.list || []
          this.operationTotal = d.total || this.operations.length
          this.opTags = d.tags || []
        })
        .catch(() => {})
        .finally(() => {
          this.opsLoading = false
        })
    },
    normalizeBaseUrlLocal(url) {
      const raw = String(url || '').trim().replace(/\/+$/, '')
      if (!/^https?:\/\//i.test(raw)) return raw
      if (/\/docs|\/redoc|swagger-ui|openapi\.json|swagger\.json|api-docs/i.test(raw)) {
        try {
          const u = new URL(raw)
          return u.origin
        } catch (e) {
          return raw
        }
      }
      return raw
    },
    saveBaseUrl() {
      this.baseUrl = this.normalizeBaseUrlLocal(this.baseUrl)
      if (/\/docs|\/redoc|swagger-ui|openapi\.json/i.test(this.baseUrl)) {
        this.$message.warning('Base URL 请填 API 网关根地址，不要填文档页')
      }
      updateApiAutoSession({
        sessionId: this.sessionId,
        projectId: this.projectId,
        baseUrl: this.baseUrl
      }).catch(() => {})
    },
    previewOp(op) {
      this.draftOp = op
      this.activeStep = null
      this.debugForm = {
        method: op.method,
        path: op.path,
        queryText: JSON.stringify(this.schemaToMap(op.querySchema), null, 2),
        headersText: JSON.stringify(this.schemaToMap(op.headersSchema), null, 2),
        bodyText: JSON.stringify(op.bodySchema && op.bodySchema.properties ? this.exampleBody(op.bodySchema) : (op.bodySchema || {}), null, 2),
        extractsText: '[]',
        assertsText: '[{"type":"status","expected":200}]'
      }
      this.debugResult = null
    },
    schemaToMap(fields) {
      const out = {}
      ;(fields || []).forEach(f => {
        if (f && f.name) out[f.name] = f.example != null ? f.example : ''
      })
      return out
    },
    exampleBody(schema) {
      if (!schema || !schema.properties) return {}
      const out = {}
      Object.keys(schema.properties).forEach(k => {
        const v = schema.properties[k] || {}
        out[k] = v.example != null ? v.example : (v.type === 'integer' || v.type === 'number' ? 0 : '')
      })
      return out
    },
    selectStep(step) {
      this.activeStep = step
      this.draftOp = null
      this.debugForm = {
        method: step.method,
        path: step.path,
        queryText: JSON.stringify(step.query || {}, null, 2),
        headersText: JSON.stringify(step.headers || {}, null, 2),
        bodyText: step.body == null ? '' : JSON.stringify(step.body, null, 2),
        extractsText: JSON.stringify(step.extracts || [], null, 2),
        assertsText: JSON.stringify(
          (step.asserts && step.asserts.length)
            ? step.asserts
            : [{ type: 'status', expected: 200 }],
          null,
          2
        )
      }
      this.debugResult = step.debugResult || null
    },
    addSelectedOps() {
      if (!this.selectedOps.length) return
      this.stepSaving = true
      addApiAutoStepsFromOperations({
        sessionId: this.sessionId,
        projectId: this.projectId,
        operationIds: this.selectedOps
      })
        .then(res => {
          const list = ((res && res.data) || {}).list || []
          this.steps = this.steps.concat(list)
          this.selectedOps = []
          this.$message.success('已加入 ' + list.length + ' 步')
        })
        .catch(() => {})
        .finally(() => {
          this.stepSaving = false
        })
    },
    sendDebug() {
      let query
      let headers
      let body
      let extracts
      let asserts
      try {
        query = this.parseJsonField(this.debugForm.queryText, {})
        headers = this.parseJsonField(this.debugForm.headersText, {})
        body = String(this.debugForm.bodyText || '').trim()
          ? this.parseJsonField(this.debugForm.bodyText, null)
          : null
        extracts = this.parseJsonField(this.debugForm.extractsText, [])
        asserts = this.parseJsonField(this.debugForm.assertsText, [])
      } catch (e) {
        return
      }
      this.baseUrl = this.normalizeBaseUrlLocal(this.baseUrl)
      if (!this.baseUrl) {
        this.$message.warning('请先填写 Base URL（网关根地址，不要填 /docs）')
        return
      }
      // 仅校验单层 {id}，忽略 {{var}}
      const pathRaw = this.debugForm.path || ''
      const pathNeeded = []
      for (let i = 0; i < pathRaw.length; i++) {
        if (pathRaw[i] === '{' && pathRaw[i + 1] !== '{') {
          const end = pathRaw.indexOf('}', i + 1)
          if (end > i) {
            const name = pathRaw.slice(i + 1, end)
            if (name && name.indexOf('{') < 0 && name.indexOf('/') < 0) pathNeeded.push(name)
            i = end
          }
        } else if (pathRaw[i] === '{' && pathRaw[i + 1] === '{') {
          const end = pathRaw.indexOf('}}', i + 2)
          if (end > i) i = end + 1
        }
      }
      if (pathNeeded.length) {
        const missing = pathNeeded.filter(k => query[k] == null || String(query[k]).trim() === '')
        if (missing.length) {
          this.$message.warning('请先填写路径参数：' + missing.join(', ') + '（写在 Query 里，或用 {{var}}）')
          return
        }
      }
      this.debugLoading = true
      debugApiAutoRequest({
        sessionId: this.sessionId,
        projectId: this.projectId,
        stepId: this.activeStep ? this.activeStep.id : undefined,
        method: this.debugForm.method,
        path: this.debugForm.path,
        headers,
        query,
        body,
        extracts,
        asserts,
        baseUrl: this.baseUrl,
        syncStep: !!this.activeStep,
        allowPrivate: true
      })
        .then(res => {
          const d = (res && res.data) || {}
          this.debugResult = d
          if (d.baseUrl) this.baseUrl = d.baseUrl
          if (d.step) {
            this.steps = this.steps.map(s => (s.id === d.step.id ? d.step : s))
            this.activeStep = d.step
          }
        })
        .catch(() => {})
        .finally(() => {
          this.debugLoading = false
        })
    },
    saveActiveStep() {
      if (!this.activeStep) return
      let query
      let headers
      let body
      let extracts
      let asserts
      try {
        query = this.parseJsonField(this.debugForm.queryText, {})
        headers = this.parseJsonField(this.debugForm.headersText, {})
        body = String(this.debugForm.bodyText || '').trim()
          ? this.parseJsonField(this.debugForm.bodyText, null)
          : null
        extracts = this.parseJsonField(this.debugForm.extractsText, [])
        asserts = this.parseJsonField(this.debugForm.assertsText, [])
      } catch (e) {
        return
      }
      this.stepSaving = true
      updateApiAutoStep({
        sessionId: this.sessionId,
        projectId: this.projectId,
        stepId: this.activeStep.id,
        method: this.debugForm.method,
        path: this.debugForm.path,
        headers,
        query,
        body,
        extracts,
        asserts
      })
        .then(res => {
          const step = ((res && res.data) || {}).step
          if (step) {
            this.steps = this.steps.map(s => (s.id === step.id ? step : s))
            this.activeStep = step
          }
          this.$message.success('步骤已更新')
        })
        .catch(() => {})
        .finally(() => {
          this.stepSaving = false
        })
    },
    loadScriptPreview() {
      if (!this.steps.length) return
      this.scriptLoading = true
      previewApiAutoScript({ sessionId: this.sessionId, projectId: this.projectId })
        .then(res => {
          this.scriptPreview = ((res && res.data) || {}).script || ''
          this.scriptVisible = true
        })
        .catch(() => {})
        .finally(() => {
          this.scriptLoading = false
        })
    },
    saveAsset() {
      if (!this.steps.length) return
      this.saveLoading = true
      saveApiAutoAsset({
        sessionId: this.sessionId,
        projectId: this.projectId,
        exportScript: true
      })
        .then(res => {
          this.savedInfo = (res && res.data) || {}
          this.status = 'saved'
          this.scriptVisible = false
          this.savedVisible = true
          this.$message.success('已保存接口自动化资产')
        })
        .catch(() => {})
        .finally(() => {
          this.saveLoading = false
        })
    },
    goAutomation() {
      this.savedVisible = false
      const hint = (this.savedInfo && this.savedInfo.runHint) || ''
      if (hint) {
        this.$router.push(hint)
        return
      }
      this.$router.push({
        path: '/test-platform/plan',
        query: { projectId: this.projectId, caseId: this.caseId, tab: 'automation' }
      })
    },
    moveStep(step, direction) {
      moveApiAutoStep({
        sessionId: this.sessionId,
        projectId: this.projectId,
        stepId: step.id,
        direction
      }).then(res => {
        const list = ((res && res.data) || {}).list
        if (Array.isArray(list)) this.steps = list
      }).catch(() => {})
    },
    removeStep(step) {
      deleteApiAutoStep({
        sessionId: this.sessionId,
        projectId: this.projectId,
        stepId: step.id
      }).then(() => {
        this.steps = this.steps.filter(s => s.id !== step.id)
        if (this.activeStep && this.activeStep.id === step.id) {
          this.activeStep = null
        }
      }).catch(() => {})
    },
    openAddStep() {
      this.addStepForm = { method: 'GET', path: '', name: '' }
      this.addStepVisible = true
    },
    confirmAddStep() {
      if (!this.addStepForm.path) {
        this.$message.warning('请填写 path')
        return
      }
      this.stepSaving = true
      addApiAutoStep({
        sessionId: this.sessionId,
        projectId: this.projectId,
        method: this.addStepForm.method,
        path: this.addStepForm.path,
        name: this.addStepForm.name
      })
        .then(res => {
          const step = ((res && res.data) || {}).step
          if (step) this.steps.push(step)
          this.addStepVisible = false
        })
        .catch(() => {})
        .finally(() => {
          this.stepSaving = false
        })
    },
    doReimport() {
      this.importLoading = true
      importApiAutoDoc({
        sessionId: this.sessionId,
        projectId: this.projectId,
        sourceType: this.reimportForm.sourceType,
        url: this.reimportForm.url,
        raw: this.reimportForm.raw || undefined,
        mockDocumentId: this.reimportForm.mockDocumentId,
        baseUrl: this.baseUrl,
        fetchAuth: this.reimportForm.token ? { token: this.reimportForm.token } : {},
        allowPrivate: true
      })
        .then(res => {
          const d = (res && res.data) || {}
          this.applySession(d)
          this.reimportVisible = false
          this.$message.success('已导入 ' + (d.imported || 0) + ' 个接口')
          return this.loadOperations()
        })
        .catch(() => {})
        .finally(() => {
          this.importLoading = false
        })
    }
  }
}
</script>

<style scoped>
.api-auto-studio {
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
.toolbar-left, .toolbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.case-title {
  font-weight: 600;
  max-width: 280px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.studio-body {
  flex: 1;
  min-height: 0;
  display: grid;
  grid-template-columns: 240px 1fr 280px;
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
  margin-bottom: 8px;
}
.step-panel-title {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.muted { color: #9ca3af; font-size: 12px; }
.brief-label { font-size: 12px; color: #6b7280; margin: 8px 0 4px; }
pre {
  white-space: pre-wrap;
  word-break: break-word;
  background: #f8fafc;
  border-radius: 4px;
  padding: 8px;
  font-size: 12px;
  max-height: 180px;
  overflow: auto;
  margin: 0;
}
.ops-toolbar { margin-bottom: 8px; display: flex; align-items: center; }
.ops-list { max-height: 280px; overflow: auto; border: 1px solid #f1f5f9; border-radius: 4px; }
.op-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 8px;
  border-bottom: 1px solid #f1f5f9;
  cursor: pointer;
}
.op-item:hover { background: #f8fafc; }
.op-path { font-family: Consolas, monospace; font-size: 12px; }
.op-name { flex: 1; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.debug-box { margin-top: 12px; border-top: 1px dashed #e5e7eb; padding-top: 8px; }
.debug-result pre { max-height: 240px; }
.ok { color: #059669; font-weight: 600; }
.bad { color: #dc2626; font-weight: 600; }
.step-list { display: flex; flex-direction: column; gap: 8px; }
.step-item {
  border: 1px solid #e5e7eb;
  border-radius: 4px;
  padding: 8px;
  background: #fafafa;
  cursor: pointer;
}
.step-item.active { border-color: #93c5fd; background: #eff6ff; }
.step-head { display: flex; align-items: center; gap: 4px; margin-bottom: 4px; }
.step-actions { margin-left: auto; }
.step-body { font-size: 12px; word-break: break-all; }
.assert-box { margin: 6px 0; font-size: 12px; }
.script-pre {
  max-height: 480px;
  overflow: auto;
  background: #0f172a;
  color: #e2e8f0;
  padding: 12px;
  border-radius: 6px;
  font-size: 12px;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
