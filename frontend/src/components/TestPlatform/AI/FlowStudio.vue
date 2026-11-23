<template>
  <div class="flow-studio" v-loading="loading">
    <div class="studio-bar">
      <el-button type="text" icon="el-icon-arrow-left" @click="goBack">返回中枢</el-button>
      <span class="title">{{ form.name || 'Flow Studio' }}</span>
      <el-tag size="mini" type="info">{{ form.flowCode || '未保存' }}</el-tag>
      <el-input v-model="form.name" size="mini" placeholder="流程名称" style="width: 140px; margin-left: 8px;" />
      <el-input v-model="form.flowCode" size="mini" placeholder="编码" :disabled="!!form.id" style="width: 120px;" />
      <el-radio-group v-model="form.status" size="mini" style="margin-left: 8px;">
        <el-radio-button :label="3">草稿</el-radio-button>
        <el-radio-button :label="1">启用</el-radio-button>
        <el-radio-button :label="2">停用</el-radio-button>
      </el-radio-group>
      <div class="bar-right">
        <el-button size="mini" @click="validateDef">校验</el-button>
        <el-button size="mini" type="primary" :loading="saving" @click="saveFlow">保存</el-button>
        <el-button size="mini" :loading="running" @click="runFlow">试运行</el-button>
        <el-button size="mini" @click="publishFlow">发布版本</el-button>
      </div>
    </div>

    <div class="studio-body">
      <div class="palette">
        <div class="sec-title">原语节点</div>
        <div
          v-for="t in primitiveTypes"
          :key="t.type"
          class="palette-item"
          draggable="true"
          @dragstart="onPaletteDragStart($event, t)"
          @click="addNodeAt(t.type, t.name)"
        >{{ t.name }}</div>
        <div class="sec-title">平台能力</div>
        <el-input v-model="capKeyword" size="mini" clearable placeholder="搜索能力" style="margin-bottom: 6px;" />
        <div v-for="g in capabilityGroups" :key="g" class="cap-group">
          <div class="cap-group-title">{{ g }}</div>
          <div
            v-for="c in filteredCaps(g)"
            :key="c.key"
            class="cap-item"
            :class="{ disabled: !c.implemented }"
            draggable="true"
            @dragstart="c.implemented && onCapDragStart($event, c)"
            @click="c.implemented && addCapabilityNode(c)"
          >
            <span>{{ c.name }}</span>
            <el-tag v-if="!c.implemented" size="mini" type="info">待接入</el-tag>
          </div>
        </div>
      </div>

      <div class="center-col">
        <div
          ref="canvasWrap"
          class="canvas-wrap"
          @dragover.prevent
          @drop="onCanvasDrop"
          @mousedown="onCanvasMouseDown"
          @wheel.prevent="onCanvasWheel"
        >
          <div
            class="canvas-world"
            :style="worldStyle"
          >
            <svg class="edge-layer" :width="worldSize.w" :height="worldSize.h">
              <defs>
                <marker id="arrow" markerWidth="8" markerHeight="8" refX="6" refY="3" orient="auto">
                  <path d="M0,0 L6,3 L0,6 Z" fill="#64748b" />
                </marker>
              </defs>
              <path
                v-for="e in edges"
                :key="e.id"
                :d="edgePath(e)"
                class="edge-path"
                :class="{ active: activeEdgeId === e.id }"
                marker-end="url(#arrow)"
                @click.stop="selectEdge(e)"
              />
              <path
                v-if="linking"
                :d="linkPreviewPath"
                class="edge-path preview"
              />
            </svg>
            <div
              v-for="node in nodes"
              :key="node.id"
              class="flow-node"
              :class="[nodeRunClass(node.id), { active: activeNodeId === node.id }]"
              :style="nodeStyle(node)"
              @mousedown.stop="onNodeMouseDown($event, node)"
              @click.stop="selectNode(node.id)"
            >
              <div class="node-type">{{ nodeTypeLabel(node.type) }}</div>
              <div class="node-title">{{ node.name }}</div>
              <div class="node-sub muted" v-if="node.type === 'capability'">{{ (node.config && node.config.capability) || '-' }}</div>
              <div
                class="port port-in"
                title="输入"
                @mouseup.stop="onPortInUp(node)"
              />
              <div
                class="port port-out"
                title="输出 · 拖出连线"
                @mousedown.stop="onPortOutDown($event, node)"
              />
            </div>
          </div>
          <div class="canvas-hint" v-if="!nodes.length">从左侧拖入节点，或点击添加</div>
        </div>
      </div>

      <div class="right-col">
        <div class="vars-panel">
          <div class="sec-title">变量</div>
          <div class="var-row muted">input.*（试跑入参）</div>
          <div v-for="v in variables" :key="'uv-' + v.name" class="var-row">
            <el-input v-model="v.name" size="mini" placeholder="name" style="width: 110px;" />
            <el-select v-model="v.type" size="mini" style="width: 88px;">
              <el-option label="string" value="string" />
              <el-option label="array" value="array" />
              <el-option label="object" value="object" />
              <el-option label="number" value="number" />
            </el-select>
            <el-tag size="mini">{{ v.source || 'input' }}</el-tag>
            <el-button type="text" size="mini" @click="removeVariable(v)">删</el-button>
          </div>
          <el-button size="mini" @click="addVariable">添加输入变量</el-button>
          <div class="sec-title" style="margin-top: 10px;">节点输出</div>
          <div v-for="n in nodes" :key="'ok-' + n.id" class="var-row">
            <code>{{ (n.config && n.config.outputKey) || n.id }}</code>
            <span class="muted">← {{ n.name }}</span>
          </div>
        </div>
        <div class="inspector">
          <div class="sec-title">节点配置</div>
        <template v-if="activeNode">
          <el-form size="mini" label-width="80px">
            <el-form-item label="名称">
              <el-input v-model="activeNode.name" />
            </el-form-item>
            <el-form-item label="类型">
              <el-input :value="activeNode.type" disabled />
            </el-form-item>
            <el-form-item label="outputKey">
              <el-input v-model="activeNode.config.outputKey" placeholder="默认用节点 id" />
            </el-form-item>
            <template v-if="activeNode.type === 'llm_skill'">
              <el-form-item label="Prompt">
                <el-input
                  v-model="activeNode.config.promptTemplate"
                  type="textarea"
                  :rows="8"
                  :placeholder="'可用 {{input.xxx}} / {{节点outputKey}}'"
                />
              </el-form-item>
            </template>
            <template v-if="activeNode.type === 'capability'">
              <el-form-item label="能力">
                <el-input v-model="activeNode.config.capability" />
              </el-form-item>
              <el-form-item label="inputMap">
                <el-input v-model="activeNode.config.inputMapText" type="textarea" :rows="6" @change="syncInputMap" />
              </el-form-item>
            </template>
            <template v-if="showNodeAiAssets">
              <el-form-item v-if="activeNode.type === 'capability'" label="针对性描述">
                <el-input
                  v-model="activeNode.config.promptTemplate"
                  type="textarea"
                  :rows="5"
                  :placeholder="'结合下方 Skills，写本节点要做什么。可用 {{input.xxx}} / 上游 outputKey'"
                />
                <div class="muted">Skills + 本描述 = 本节点能力；会注入执行，并随 outputKey 传给下一节点</div>
              </el-form-item>
              <el-form-item label="模型">
                <el-select
                  v-model="activeNode.config.modelSetting.model"
                  filterable
                  allow-create
                  clearable
                  default-first-option
                  placeholder="选择或输入模型"
                  style="width: 100%;"
                >
                  <el-option
                    v-for="m in modelOptions"
                    :key="m.value || m"
                    :label="m.label || m.value || m"
                    :value="m.value || m"
                  />
                </el-select>
                <div class="model-actions">
                  <el-button size="mini" type="primary" plain :loading="modelFetching" @click="fetchNodeModels">拉取模型列表</el-button>
                  <el-button type="text" size="mini" @click="useProfileModel" :disabled="!profileModel">用个人中心模型</el-button>
                </div>
                <div class="muted">
                  与个人中心一致；个人中心当前：{{ profileModel || systemDefaultModel || '-' }}
                  <span v-if="profileProvider">（{{ profileProvider }}）</span>
                </div>
              </el-form-item>
              <el-form-item label="Skills">
                <div class="skill-tree-box">
                  <div class="skill-upload-row">
                    <el-button size="mini" :loading="skillUploading" @click="triggerNodeFolderUpload">上传文件夹</el-button>
                    <el-button size="mini" :loading="skillUploading" @click="triggerNodeZipUpload">上传 Zip</el-button>
                    <el-button type="text" size="mini" @click="loadSkillTree">刷新</el-button>
                  </div>
                  <input ref="nodeFolderInput" type="file" webkitdirectory directory multiple style="display:none" @change="onNodeFolderSelected" />
                  <input ref="nodeZipInput" type="file" accept=".zip,application/zip" style="display:none" @change="onNodeZipSelected" />
                  <el-input v-model="skillTreeFilter" size="mini" clearable placeholder="过滤技能" style="margin: 6px 0;" />
                  <el-tree
                    ref="skillTree"
                    :data="skillTreeData"
                    show-checkbox
                    node-key="id"
                    :props="skillTreeProps"
                    :filter-node-method="filterSkillTree"
                    :default-checked-keys="activeSkillIds"
                    @check="onSkillTreeCheck"
                  />
                  <div class="muted">全局 Skills（不绑定项目），上传含 SKILL.md 的文件夹即可全平台复用</div>
                  <div class="muted" v-if="!skillTreeData.length">暂无数据</div>
                </div>
              </el-form-item>
            </template>
            <template v-if="activeNode.type === 'human_confirm'">
              <el-form-item label="提示">
                <el-input v-model="activeNode.config.prompt" type="textarea" :rows="3" />
              </el-form-item>
            </template>
            <template v-if="activeNode.type === 'condition'">
              <el-form-item label="left"><el-input v-model="activeNode.config.left" /></el-form-item>
              <el-form-item label="op">
                <el-select v-model="activeNode.config.op" style="width: 100%;">
                  <el-option label="eq" value="eq" />
                  <el-option label="neq" value="neq" />
                  <el-option label="gt" value="gt" />
                  <el-option label="truthy" value="truthy" />
                  <el-option label="contains" value="contains" />
                </el-select>
              </el-form-item>
              <el-form-item label="right"><el-input v-model="activeNode.config.right" /></el-form-item>
              <el-form-item label="trueBranch"><el-input v-model="activeNode.config.trueBranch" /></el-form-item>
              <el-form-item label="falseBranch"><el-input v-model="activeNode.config.falseBranch" /></el-form-item>
            </template>
            <template v-if="activeNode.type === 'transform'">
              <el-form-item label="value JSON">
                <el-input v-model="activeNode.config.valueText" type="textarea" :rows="5" @change="syncValue" />
              </el-form-item>
            </template>
            <el-form-item>
              <el-button size="mini" type="danger" plain @click="removeActiveNode">删除节点</el-button>
            </el-form-item>
          </el-form>
        </template>
        <template v-else-if="activeEdge">
          <el-form size="mini" label-width="80px">
            <el-form-item label="连线">
              <span>{{ edgeLabel(activeEdge) }}</span>
            </el-form-item>
            <el-form-item label="条件标签">
              <el-input v-model="activeEdge.label" placeholder="如 true / false" />
            </el-form-item>
            <el-button size="mini" type="danger" plain @click="removeActiveEdge">删除连线</el-button>
          </el-form>
        </template>
        <el-empty v-else description="选中节点或连线进行配置" :image-size="56" />

        <div class="sec-title" style="margin-top: 16px;">功能绑定</div>
        <el-form size="mini" label-width="80px">
          <el-form-item label="功能">
            <el-select v-model="binding.featureKey" filterable style="width: 100%;">
              <el-option v-for="f in featureKeys" :key="f.key" :label="f.name" :value="f.key" />
            </el-select>
          </el-form-item>
          <el-form-item label="默认模式">
            <el-radio-group v-model="binding.defaultMode">
              <el-radio label="legacy">现有方式</el-radio>
              <el-radio label="workflow">工作流</el-radio>
            </el-radio-group>
          </el-form-item>
          <el-button size="mini" type="success" :disabled="!form.id" @click="saveBinding">绑定到项目</el-button>
        </el-form>
        </div>
      </div>
    </div>

    <el-dialog title="执行结果" :visible.sync="runVisible" width="720px" append-to-body>
      <div v-if="runResult">
        <p>状态：<b :class="runResult.status">{{ runResult.status }}</b> · executionId={{ runResult.executionId }}</p>
        <div v-if="runResult.status === 'waiting_human'" class="human-box">
          <p>流程等待人审确认</p>
          <el-input v-model="resumeJson" type="textarea" :rows="6" placeholder='{"testPoints":[...],"planId":1}' />
          <el-button size="mini" type="primary" style="margin-top: 8px;" :loading="running" @click="resumeRun">提交并继续</el-button>
        </div>
        <pre class="result-pre">{{ formatJson(runResult) }}</pre>
      </div>
    </el-dialog>
  </div>
</template>

<script>
import {
  createAiFlow,
  updateAiFlow,
  getAiFlowList,
  executeAiFlow,
  resumeAiFlowExecution,
  validateAiFlow,
  getAiFlowCapabilities,
  getAiFlowFeatureKeys,
  upsertAiFlowBinding,
  publishAiFlow
} from '@/api/aiPlatformApi'
import { getSkillTree, uploadSkillPackage } from '@/api/skillRuleApi'
import { getUserAiModels, getUserAiPreference, fetchUserAiModels } from '@/api/userAiPreferenceApi'

const NODE_W = 188
const NODE_H = 76

let _seq = 1
function nid(prefix) {
  _seq += 1
  return prefix + '_' + Date.now().toString(36) + _seq
}

export default {
  name: 'FlowStudio',
  data() {
    return {
      loading: false,
      saving: false,
      running: false,
      form: {
        id: null,
        productId: '',
        projectId: '',
        flowCode: '',
        name: '',
        description: '',
        status: 3
      },
      nodes: [],
      edges: [],
      variables: [
        { name: 'projectId', type: 'string', source: 'input' },
        { name: 'documentIds', type: 'array', source: 'input' }
      ],
      viewport: { x: 40, y: 40, zoom: 1 },
      activeNodeId: null,
      activeEdgeId: null,
      capabilities: [],
      capabilityGroups: [],
      capKeyword: '',
      featureKeys: [],
      binding: { featureKey: 'case.ai_generate', defaultMode: 'workflow' },
      primitiveTypes: [
        { type: 'start', name: '开始' },
        { type: 'llm_skill', name: 'LLM+Skill' },
        { type: 'capability', name: '平台能力' },
        { type: 'human_confirm', name: '人审确认' },
        { type: 'condition', name: '条件分支' },
        { type: 'transform', name: '变换' },
        { type: 'end', name: '结束' }
      ],
      runVisible: false,
      runResult: null,
      resumeJson: '{}',
      nodeRunStatus: {},
      skillTreeData: [],
      skillTreeFilter: '',
      skillTreeProps: { label: 'label', children: 'children', disabled: 'disabled' },
      skillUploading: false,
      modelOptions: [],
      modelFetching: false,
      profileModel: '',
      profileProvider: '',
      profileApiBase: '',
      profileHasApiKey: false,
      systemDefaultModel: '',
      dragPayload: null,
      linking: null,
      panState: null,
      dragNode: null,
      worldSize: { w: 2400, h: 1600 }
    }
  },
  computed: {
    activeNode() {
      return this.nodes.find(n => n.id === this.activeNodeId) || null
    },
    activeEdge() {
      return this.edges.find(e => e.id === this.activeEdgeId) || null
    },
    activeSkillIds() {
      if (!this.activeNode || !this.showNodeAiAssets) return []
      return (this.activeNode.config.skillIds || []).map(String)
    },
    showNodeAiAssets() {
      if (!this.activeNode) return false
      const t = this.activeNode.type
      return t === 'llm_skill' || t === 'capability'
    },
    worldStyle() {
      return {
        width: this.worldSize.w + 'px',
        height: this.worldSize.h + 'px',
        transform: `translate(${this.viewport.x}px, ${this.viewport.y}px) scale(${this.viewport.zoom})`,
        transformOrigin: '0 0'
      }
    },
    linkPreviewPath() {
      if (!this.linking) return ''
      return this.bezier(this.linking.x1, this.linking.y1, this.linking.x2, this.linking.y2)
    }
  },
  watch: {
    skillTreeFilter(val) {
      if (this.$refs.skillTree) this.$refs.skillTree.filter(val)
    },
    activeNodeId() {
      this.$nextTick(() => this.syncSkillTreeChecks())
    }
  },
  created() {
    this.form.projectId = this.$route.query.projectId || ''
    this.form.productId = this.$route.query.productId || ''
    const flowId = this.$route.query.flowId
    this.boot(flowId)
    window.addEventListener('mousemove', this.onWindowMouseMove)
    window.addEventListener('mouseup', this.onWindowMouseUp)
  },
  beforeDestroy() {
    window.removeEventListener('mousemove', this.onWindowMouseMove)
    window.removeEventListener('mouseup', this.onWindowMouseUp)
  },
  methods: {
    goBack() {
      this.$router.push({ path: '/test-platform/ai-platform', query: { tab: 'flow' } })
    },
    formatJson(o) {
      try { return JSON.stringify(o, null, 2) } catch (e) { return String(o) }
    },
    nodeTypeLabel(type) {
      const hit = this.primitiveTypes.find(t => t.type === type)
      return (hit && hit.name) || type
    },
    filteredCaps(group) {
      const kw = (this.capKeyword || '').toLowerCase()
      return this.capabilities.filter(c => c.group === group && (!kw || (c.name + c.key).toLowerCase().indexOf(kw) >= 0))
    },
    boot(flowId) {
      this.loading = true
      Promise.all([
        getAiFlowCapabilities(),
        getAiFlowFeatureKeys(),
        getUserAiModels(),
        getUserAiPreference(),
        flowId ? getAiFlowList({ page: 1, limit: 100, projectId: this.form.projectId }) : Promise.resolve(null),
        getSkillTree({ scope: 'global' })
      ]).then(([capRes, fkRes, modelRes, prefRes, flowRes, treeRes]) => {
        const caps = ((capRes && capRes.data) || {})
        this.capabilities = caps.list || []
        this.capabilityGroups = caps.groups || []
        this.featureKeys = (((fkRes && fkRes.data) || {}).list) || []
        this.applyModelCatalog(modelRes, prefRes)
        this.skillTreeData = (((treeRes && treeRes.data) || {}).tree) || []
        if (flowId && flowRes) {
          const list = (((flowRes && flowRes.data) || {}).list) || []
          const row = list.find(x => String(x.id) === String(flowId))
          if (row) this.applyFlow(row)
        } else if (!this.nodes.length) {
          this.addNodeAt('start', '开始', 80, 120)
          this.addNodeAt('end', '结束', 420, 120)
          this.autoChain()
        }
      }).catch(() => {}).finally(() => { this.loading = false })
    },
    applyModelCatalog(modelRes, prefRes) {
      const models = ((modelRes && modelRes.data) || {})
      const pref = ((prefRes && prefRes.data) || {})
      const baseList = models.list || []
      this.systemDefaultModel = models.defaultModel || pref.systemDefaultModel || ''
      this.profileModel = pref.model || this.systemDefaultModel || ''
      this.profileProvider = pref.provider || 'platform'
      this.profileApiBase = pref.apiBase || pref.systemApiBase || models.apiBase || ''
      this.profileHasApiKey = !!pref.hasApiKey
      const merged = baseList.slice()
      const seen = new Set(merged.map(x => x.value || x))
      if (this.profileModel && !seen.has(this.profileModel)) {
        merged.unshift({ value: this.profileModel, label: this.profileModel + '（个人中心）' })
        seen.add(this.profileModel)
      }
      if (this.systemDefaultModel && !seen.has(this.systemDefaultModel)) {
        merged.unshift({ value: this.systemDefaultModel, label: this.systemDefaultModel + '（系统默认）' })
      }
      this.modelOptions = merged
    },
    fetchNodeModels() {
      // 与个人中心一致：用已保存的 Base/Key 调供应商 /models
      if (this.profileProvider && this.profileProvider !== 'platform' && !this.profileApiBase && !this.profileHasApiKey) {
        return this.$message.warning('请先在个人中心配置 API Base / Key，或先保存偏好后再拉取')
      }
      this.modelFetching = true
      const payload = {}
      if (this.profileApiBase) payload.apiBase = this.profileApiBase
      fetchUserAiModels(payload)
        .then(res => {
          const list = ((res && res.data) || {}).list || []
          if (!list.length) {
            this.$message.warning('未获取到模型')
            return
          }
          const merged = [...(this.modelOptions || [])]
          const seen = new Set(merged.map(x => x.value || x))
          list.forEach(item => {
            const value = item.value || item.id || item
            if (!value || seen.has(value)) return
            seen.add(value)
            merged.push({ value, label: item.label || value })
          })
          this.modelOptions = merged
          if (this.activeNode && this.showNodeAiAssets) {
            if (!this.activeNode.config.modelSetting) {
              this.$set(this.activeNode.config, 'modelSetting', { model: '' })
            }
            if (!this.activeNode.config.modelSetting.model && list[0]) {
              this.activeNode.config.modelSetting.model = list[0].value || list[0].id || list[0]
            }
          }
          this.$message.success('已获取 ' + list.length + ' 个模型')
        })
        .catch(() => {})
        .finally(() => { this.modelFetching = false })
    },
    useProfileModel() {
      if (!this.profileModel || !this.activeNode || !this.showNodeAiAssets) return
      if (!this.activeNode.config.modelSetting) {
        this.$set(this.activeNode.config, 'modelSetting', { model: '' })
      }
      this.activeNode.config.modelSetting.model = this.profileModel
      const seen = new Set((this.modelOptions || []).map(x => x.value || x))
      if (!seen.has(this.profileModel)) {
        this.modelOptions = [{ value: this.profileModel, label: this.profileModel + '（个人中心）' }].concat(this.modelOptions || [])
      }
    },
    loadSkillTree() {
      return getSkillTree({ scope: 'global' }).then(res => {
        this.skillTreeData = (((res && res.data) || {}).tree) || []
        this.$nextTick(() => this.syncSkillTreeChecks())
      }).catch(() => {
        this.skillTreeData = []
      })
    },
    applyFlow(row) {
      this.form.id = row.id
      this.form.name = row.name
      this.form.flowCode = row.flowCode || row.flow_code
      this.form.projectId = row.projectId || row.project_id || this.form.projectId
      this.form.productId = row.productId || row.product_id || this.form.productId
      this.form.status = row.status == null ? 3 : row.status
      this.form.description = row.description || ''
      const def = row.flowDefinition || row.flow_definition || {}
      this.viewport = Object.assign({ x: 40, y: 40, zoom: 1 }, def.viewport || {})
      this.variables = (def.variables && def.variables.length)
        ? def.variables.map(v => Object.assign({ source: 'input', type: 'string' }, v))
        : this.variables
      this.nodes = (def.nodes || []).map((n, idx) => this.decorateNode(n, idx))
      this.ensurePositions()
      this.edges = (def.edges || []).map(e => Object.assign({}, e))
      if (this.nodes.length) this.activeNodeId = this.nodes[0].id
      this.loadSkillTree()
    },
    ensurePositions() {
      let missing = this.nodes.some(n => !n.position || n.position.x == null)
      if (!missing) return
      this.nodes.forEach((n, idx) => {
        this.$set(n, 'position', { x: 80 + (idx % 4) * 240, y: 80 + Math.floor(idx / 4) * 140 })
      })
    },
    decorateNode(n, idx) {
      const node = Object.assign({ config: {}, position: { x: 80, y: 80 } }, n)
      node.config = Object.assign({}, node.config || {})
      if (!node.config.modelSetting) this.$set(node.config, 'modelSetting', { model: '' })
      if (node.config.modelSetting.model == null) this.$set(node.config.modelSetting, 'model', '')
      if (!Array.isArray(node.config.skillIds)) this.$set(node.config, 'skillIds', [])
      if (node.type === 'capability' && node.config.promptTemplate == null) {
        this.$set(node.config, 'promptTemplate', '')
      }
      if (!node.position) node.position = { x: 80 + (idx || 0) * 220, y: 100 }
      try {
        node.config.inputMapText = JSON.stringify(node.config.inputMap || { projectId: '{{input.projectId}}' }, null, 2)
      } catch (e) {
        node.config.inputMapText = '{}'
      }
      try {
        node.config.valueText = JSON.stringify(node.config.value != null ? node.config.value : {}, null, 2)
      } catch (e) {
        node.config.valueText = '{}'
      }
      return node
    },
    selectNode(id) {
      this.activeNodeId = id
      this.activeEdgeId = null
    },
    selectEdge(e) {
      this.activeEdgeId = e.id
      this.activeNodeId = null
    },
    edgeLabel(e) {
      const s = this.nodes.find(n => n.id === e.source)
      const t = this.nodes.find(n => n.id === e.target)
      return ((s && s.name) || e.source) + ' → ' + ((t && t.name) || e.target)
    },
    nodeStyle(node) {
      const p = node.position || { x: 0, y: 0 }
      return {
        left: p.x + 'px',
        top: p.y + 'px',
        width: NODE_W + 'px',
        height: NODE_H + 'px'
      }
    },
    nodeCenter(node, side) {
      const p = node.position || { x: 0, y: 0 }
      const y = p.y + NODE_H / 2
      if (side === 'in') return { x: p.x, y }
      return { x: p.x + NODE_W, y }
    },
    bezier(x1, y1, x2, y2) {
      const dx = Math.max(40, Math.abs(x2 - x1) * 0.4)
      return `M ${x1} ${y1} C ${x1 + dx} ${y1}, ${x2 - dx} ${y2}, ${x2} ${y2}`
    },
    edgePath(e) {
      const s = this.nodes.find(n => n.id === e.source)
      const t = this.nodes.find(n => n.id === e.target)
      if (!s || !t) return ''
      const a = this.nodeCenter(s, 'out')
      const b = this.nodeCenter(t, 'in')
      return this.bezier(a.x, a.y, b.x, b.y)
    },
    nodeRunClass(nodeId) {
      const st = this.nodeRunStatus[nodeId]
      return st ? ('run-' + st) : ''
    },
    applyRunHighlight(result) {
      const map = {}
      const list = (result && (result.nodeResults || result.node_results)) || []
      list.forEach(item => {
        const id = item.nodeId || item.node_id
        if (id) map[id] = item.status || 'success'
      })
      if (result && result.status === 'waiting_human') {
        const cur = result.currentNodeId || result.current_node_id || (result.output || {}).currentNodeId
        if (cur) map[cur] = 'waiting_human'
      }
      this.nodeRunStatus = map
    },
    onPaletteDragStart(ev, t) {
      this.dragPayload = { kind: 'primitive', type: t.type, name: t.name }
      try { ev.dataTransfer.setData('text/plain', t.type) } catch (e) {}
    },
    onCapDragStart(ev, c) {
      this.dragPayload = { kind: 'capability', cap: c }
      try { ev.dataTransfer.setData('text/plain', c.key) } catch (e) {}
    },
    canvasPoint(clientX, clientY) {
      const wrap = this.$refs.canvasWrap
      if (!wrap) return { x: 80, y: 80 }
      const rect = wrap.getBoundingClientRect()
      const x = (clientX - rect.left - this.viewport.x) / this.viewport.zoom
      const y = (clientY - rect.top - this.viewport.y) / this.viewport.zoom
      return { x, y }
    },
    onCanvasDrop(ev) {
      const pt = this.canvasPoint(ev.clientX, ev.clientY)
      const payload = this.dragPayload
      this.dragPayload = null
      if (!payload) return
      if (payload.kind === 'capability') this.addCapabilityNode(payload.cap, pt.x, pt.y)
      else this.addNodeAt(payload.type, payload.name, pt.x, pt.y)
    },
    onCanvasWheel(ev) {
      const delta = ev.deltaY > 0 ? -0.08 : 0.08
      const next = Math.min(1.8, Math.max(0.45, this.viewport.zoom + delta))
      this.viewport.zoom = Math.round(next * 100) / 100
    },
    onCanvasMouseDown(ev) {
      // 左键空白处 / 中键拖动画布；节点 mousedown 已 stop，不会冒泡到这里
      if (ev.button !== 0 && ev.button !== 1) return
      const t = ev.target
      if (t && t.closest && t.closest('.edge-path')) return
      ev.preventDefault()
      this.panState = { x: ev.clientX, y: ev.clientY, ox: this.viewport.x, oy: this.viewport.y }
      this.activeNodeId = null
      this.activeEdgeId = null
      if (this.$refs.canvasWrap) this.$refs.canvasWrap.classList.add('panning')
    },
    onNodeMouseDown(ev, node) {
      if (ev.button !== 0) return
      this.selectNode(node.id)
      this.dragNode = {
        id: node.id,
        ox: node.position.x,
        oy: node.position.y,
        mx: ev.clientX,
        my: ev.clientY
      }
    },
    onPortOutDown(ev, node) {
      const c = this.nodeCenter(node, 'out')
      this.linking = { sourceId: node.id, x1: c.x, y1: c.y, x2: c.x, y2: c.y }
    },
    onPortInUp(node) {
      if (!this.linking || !this.linking.sourceId) return
      if (this.linking.sourceId === node.id) {
        this.linking = null
        return
      }
      const exists = this.edges.some(e => e.source === this.linking.sourceId && e.target === node.id)
      if (!exists) {
        this.edges.push({ id: nid('e'), source: this.linking.sourceId, target: node.id, label: '' })
      }
      this.linking = null
    },
    onWindowMouseMove(ev) {
      if (this.linking) {
        const pt = this.canvasPoint(ev.clientX, ev.clientY)
        this.linking.x2 = pt.x
        this.linking.y2 = pt.y
      }
      if (this.dragNode) {
        const node = this.nodes.find(n => n.id === this.dragNode.id)
        if (node) {
          const dx = (ev.clientX - this.dragNode.mx) / this.viewport.zoom
          const dy = (ev.clientY - this.dragNode.my) / this.viewport.zoom
          this.$set(node, 'position', {
            x: Math.max(0, this.dragNode.ox + dx),
            y: Math.max(0, this.dragNode.oy + dy)
          })
        }
      }
      if (this.panState) {
        this.$set(this.viewport, 'x', this.panState.ox + (ev.clientX - this.panState.x))
        this.$set(this.viewport, 'y', this.panState.oy + (ev.clientY - this.panState.y))
      }
    },
    onWindowMouseUp() {
      this.linking = null
      this.dragNode = null
      this.panState = null
      if (this.$refs.canvasWrap) this.$refs.canvasWrap.classList.remove('panning')
    },
    addNodeAt(type, name, x, y) {
      const id = nid(type)
      const px = x != null ? x : (80 + this.nodes.length * 40)
      const py = y != null ? y : (100 + (this.nodes.length % 5) * 20)
      const node = this.decorateNode({
        id,
        type,
        name: name || type,
        position: { x: px, y: py },
        config: {
          outputKey: id,
          promptTemplate: type === 'llm_skill' ? '请完成任务。上下文：{{input}}' : undefined,
          capability: type === 'capability' ? '' : undefined,
          inputMap: { projectId: '{{input.projectId}}' },
          prompt: type === 'human_confirm' ? '请确认后继续' : undefined,
          op: type === 'condition' ? 'eq' : undefined,
          trueBranch: 'true',
          falseBranch: 'false',
          modelSetting: { model: '' },
          skillIds: []
        }
      })
      this.nodes.push(node)
      this.activeNodeId = id
      this.activeEdgeId = null
    },
    addCapabilityNode(cap, x, y) {
      const id = nid('cap')
      const node = this.decorateNode({
        id,
        type: 'capability',
        name: cap.name,
        position: { x: x != null ? x : 200, y: y != null ? y : 180 },
        config: {
          capability: cap.key,
          outputKey: id,
          inputMap: { projectId: '{{input.projectId}}' },
          promptTemplate: '请结合所选 Skills，完成本节点能力，并将结果输出给下游。',
          skillIds: [],
          modelSetting: { model: '' }
        }
      })
      this.nodes.push(node)
      this.activeNodeId = id
    },
    removeActiveNode() {
      if (!this.activeNode) return
      const id = this.activeNode.id
      this.nodes = this.nodes.filter(n => n.id !== id)
      this.edges = this.edges.filter(e => e.source !== id && e.target !== id)
      this.activeNodeId = (this.nodes[0] || {}).id || null
    },
    removeActiveEdge() {
      if (!this.activeEdgeId) return
      this.edges = this.edges.filter(e => e.id !== this.activeEdgeId)
      this.activeEdgeId = null
    },
    autoChain() {
      const edges = []
      for (let i = 0; i < this.nodes.length - 1; i++) {
        edges.push({ id: nid('e'), source: this.nodes[i].id, target: this.nodes[i + 1].id, label: '' })
      }
      this.edges = edges
    },
    addVariable() {
      this.variables.push({ name: 'var' + (this.variables.length + 1), type: 'string', source: 'input' })
    },
    removeVariable(v) {
      this.variables = this.variables.filter(x => x !== v)
    },
    filterSkillTree(value, data) {
      if (!value) return true
      return String(data.label || '').toLowerCase().indexOf(String(value).toLowerCase()) >= 0
    },
    syncSkillTreeChecks() {
      if (!this.$refs.skillTree || !this.activeNode || !this.showNodeAiAssets) return
      this.$refs.skillTree.setCheckedKeys(this.activeSkillIds)
    },
    onSkillTreeCheck() {
      if (!this.activeNode || !this.showNodeAiAssets) return
      const keys = this.$refs.skillTree.getCheckedKeys(true).filter(k => String(k).indexOf('folder:') !== 0)
      this.activeNode.config.skillIds = keys.map(k => Number(k)).filter(n => !isNaN(n))
      if (!this.activeNode.config.modelSetting) {
        this.$set(this.activeNode.config, 'modelSetting', { model: '' })
      }
    },
    triggerNodeFolderUpload() {
      if (this.$refs.nodeFolderInput) this.$refs.nodeFolderInput.click()
    },
    triggerNodeZipUpload() {
      if (this.$refs.nodeZipInput) this.$refs.nodeZipInput.click()
    },
    onNodeFolderSelected(ev) {
      const list = Array.from((ev.target && ev.target.files) || [])
      if (ev.target) ev.target.value = ''
      if (!list.length) return
      this.uploadNodeSkills({ files: list })
    },
    onNodeZipSelected(ev) {
      const file = ev.target && ev.target.files && ev.target.files[0]
      if (ev.target) ev.target.value = ''
      if (!file) return
      this.uploadNodeSkills({ zipFile: file })
    },
    uploadNodeSkills({ zipFile, files }) {
      this.skillUploading = true
      uploadSkillPackage({
        scope: 'global',
        zipFile,
        files,
        relativePaths: files ? files.map(f => f.webkitRelativePath || f.name) : undefined
      }).then(res => {
        const data = (res && res.data) || {}
        const created = data.created || []
        const count = data.count || created.length || 0
        this.$message.success('已导入 ' + count + ' 个 Skill')
        return this.loadSkillTree().then(() => {
          if (!this.activeNode || !this.showNodeAiAssets || !created.length) return
          const ids = (this.activeNode.config.skillIds || []).slice()
          created.forEach(item => {
            if (item.id && ids.indexOf(item.id) < 0) ids.push(item.id)
          })
          this.activeNode.config.skillIds = ids
          this.$nextTick(() => this.syncSkillTreeChecks())
        })
      }).catch(() => {}).finally(() => { this.skillUploading = false })
    },
    syncInputMap() {
      if (!this.activeNode) return
      try {
        this.activeNode.config.inputMap = JSON.parse(this.activeNode.config.inputMapText || '{}')
      } catch (e) {
        this.$message.warning('inputMap JSON 无效')
      }
    },
    syncValue() {
      if (!this.activeNode) return
      try {
        this.activeNode.config.value = JSON.parse(this.activeNode.config.valueText || '{}')
      } catch (e) {
        this.$message.warning('value JSON 无效')
      }
    },
    buildDefinition() {
      this.syncInputMap()
      this.syncValue()
      if (this.activeNode && this.showNodeAiAssets) this.onSkillTreeCheck()
      return {
        version: 2,
        viewport: { x: this.viewport.x, y: this.viewport.y, zoom: this.viewport.zoom },
        variables: this.variables.map(v => ({ name: v.name, type: v.type, source: v.source || 'input' })),
        nodes: this.nodes.map(n => {
          const cfg = Object.assign({}, n.config)
          delete cfg.inputMapText
          delete cfg.valueText
          delete cfg.skillIdsText
          if (cfg.modelSetting && !cfg.modelSetting.model) delete cfg.modelSetting
          return {
            id: n.id,
            type: n.type,
            name: n.name,
            position: { x: (n.position && n.position.x) || 0, y: (n.position && n.position.y) || 0 },
            config: cfg
          }
        }),
        edges: this.edges.map(e => ({ id: e.id, source: e.source, target: e.target, label: e.label || undefined }))
      }
    },
    validateDef() {
      validateAiFlow({ flowDefinition: this.buildDefinition() }).then(() => {
        this.$message.success('校验通过')
      }).catch(() => {})
    },
    saveFlow() {
      if (!this.form.projectId) return this.$message.warning('缺少 projectId（从路由带入或回中枢选择项目）')
      if (!this.form.name || !this.form.flowCode) return this.$message.warning('请填写名称和编码')
      const payload = {
        id: this.form.id,
        flowId: this.form.id,
        productId: this.form.productId,
        projectId: this.form.projectId,
        name: this.form.name,
        flowCode: this.form.flowCode,
        description: this.form.description,
        status: this.form.status,
        flowDefinition: this.buildDefinition()
      }
      this.saving = true
      const req = this.form.id ? updateAiFlow(payload) : createAiFlow(payload)
      req.then(res => {
        const data = (res && res.data) || {}
        if (!this.form.id && data.id) this.form.id = data.id
        this.$message.success('已保存')
      }).catch(() => {}).finally(() => { this.saving = false })
    },
    buildRunInput() {
      const input = {}
      ;(this.variables || []).forEach(v => {
        if (!v.name) return
        if (v.name === 'projectId') input.projectId = this.form.projectId
        else if (v.type === 'array') input[v.name] = []
        else if (v.type === 'object') input[v.name] = {}
        else if (v.type === 'number') input[v.name] = 0
        else input[v.name] = ''
      })
      if (!input.projectId) input.projectId = this.form.projectId
      if (!input.documentIds) input.documentIds = []
      return input
    },
    runFlow() {
      if (!this.form.id) return this.$message.warning('请先保存流程')
      this.running = true
      this.nodeRunStatus = {}
      executeAiFlow({
        flowId: this.form.id,
        inputPayload: this.buildRunInput()
      }).then(res => {
        this.runResult = (res && res.data) || {}
        this.applyRunHighlight(this.runResult)
        this.runVisible = true
        if (this.runResult.status === 'waiting_human') {
          this.resumeJson = JSON.stringify({ planId: (this.runResult.output || {}).planId || null, testPoints: [] }, null, 2)
        }
      }).catch(() => {}).finally(() => { this.running = false })
    },
    resumeRun() {
      let payload
      try { payload = JSON.parse(this.resumeJson || '{}') } catch (e) { return this.$message.warning('JSON 无效') }
      this.running = true
      resumeAiFlowExecution({
        executionId: this.runResult.executionId,
        resumePayload: payload
      }).then(res => {
        this.runResult = (res && res.data) || {}
        this.applyRunHighlight(this.runResult)
        this.$message.success('已继续')
      }).catch(() => {}).finally(() => { this.running = false })
    },
    publishFlow() {
      if (!this.form.id) return this.$message.warning('请先保存')
      publishAiFlow({ flowId: this.form.id, changeNote: 'studio publish' }).then(() => {
        this.$message.success('已发布版本')
      }).catch(() => {})
    },
    saveBinding() {
      if (!this.form.id) return
      upsertAiFlowBinding({
        projectId: this.form.projectId,
        productId: this.form.productId,
        featureKey: this.binding.featureKey,
        flowId: this.form.id,
        defaultMode: this.binding.defaultMode,
        enabled: 1
      }).then(() => {
        this.$message.success('已绑定功能入口')
      }).catch(() => {})
    }
  }
}
</script>

<style scoped>
.flow-studio { height: calc(100vh - 110px); display: flex; flex-direction: column; padding: 8px 12px; background: #eef2f7; }
.studio-bar { display: flex; align-items: center; gap: 8px; background: #fff; border: 1px solid #e5e7eb; border-radius: 6px; padding: 8px 12px; margin-bottom: 8px; flex-wrap: wrap; }
.title { font-weight: 600; }
.bar-right { margin-left: auto; display: flex; gap: 6px; }
.studio-body { flex: 1; min-height: 0; display: grid; grid-template-columns: 200px minmax(0, 1fr) 320px; gap: 8px; }
.palette, .inspector, .vars-panel { background: #fff; border: 1px solid #e5e7eb; border-radius: 6px; padding: 10px; overflow: auto; }
.center-col { min-width: 0; min-height: 0; display: flex; flex-direction: column; }
.right-col { min-width: 0; min-height: 0; display: grid; grid-template-rows: minmax(160px, 32%) minmax(0, 1fr); gap: 8px; }
.canvas-wrap { position: relative; flex: 1; min-height: 0; background: #f8fafc; border: 1px solid #e5e7eb; border-radius: 6px; overflow: hidden; cursor: grab; }
.canvas-wrap.panning { cursor: grabbing; }
.canvas-world { position: absolute; left: 0; top: 0; min-width: 100%; min-height: 100%; }
.edge-layer { position: absolute; left: 0; top: 0; overflow: visible; pointer-events: none; }
.edge-path { fill: none; stroke: #64748b; stroke-width: 2; pointer-events: stroke; cursor: pointer; }
.edge-path.active { stroke: #2563eb; stroke-width: 2.5; }
.edge-path.preview { stroke: #94a3b8; stroke-dasharray: 6 4; }
.flow-node {
  position: absolute; box-sizing: border-box; background: #fff; border: 1.5px solid #cbd5e1;
  border-radius: 10px; padding: 10px 12px; box-shadow: 0 1px 2px rgba(15, 23, 42, 0.06); cursor: move; user-select: none;
}
.flow-node.active { border-color: #3b82f6; box-shadow: 0 0 0 2px rgba(59, 130, 246, 0.2); }
.flow-node.run-success { border-color: #10b981; }
.flow-node.run-failed { border-color: #ef4444; }
.flow-node.run-waiting_human { border-color: #f59e0b; }
.flow-node.run-running { border-color: #6366f1; }
.node-type { font-size: 11px; color: #64748b; }
.node-title { font-weight: 600; font-size: 13px; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.node-sub { font-size: 11px; margin-top: 2px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.port {
  position: absolute; width: 10px; height: 10px; border-radius: 50%; background: #64748b; border: 2px solid #fff;
  top: 50%; margin-top: -5px; z-index: 2;
}
.port-in { left: -6px; cursor: crosshair; }
.port-out { right: -6px; cursor: crosshair; background: #3b82f6; }
.canvas-hint { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; color: #94a3b8; pointer-events: none; }
.var-row { display: flex; align-items: center; gap: 6px; margin-bottom: 6px; font-size: 12px; flex-wrap: wrap; }
.sec-title { font-weight: 600; margin: 8px 0; font-size: 13px; }
.palette-item { display: block; width: 100%; margin: 0 0 6px; padding: 6px 8px; border: 1px dashed #cbd5e1; border-radius: 6px; font-size: 12px; cursor: grab; background: #f8fafc; box-sizing: border-box; }
.palette-item:hover { border-color: #93c5fd; background: #eff6ff; }
.cap-group-title { font-size: 12px; color: #6b7280; margin: 8px 0 4px; }
.cap-item { display: flex; justify-content: space-between; align-items: center; padding: 4px 6px; border-radius: 4px; cursor: grab; font-size: 12px; }
.cap-item:hover { background: #f1f5f9; }
.cap-item.disabled { opacity: 0.55; cursor: not-allowed; }
.skill-tree-box { max-height: 260px; overflow: auto; border: 1px solid #e5e7eb; border-radius: 4px; padding: 6px; }
.skill-upload-row { display: flex; align-items: center; gap: 4px; flex-wrap: wrap; }
.model-actions { display: flex; align-items: center; gap: 6px; margin-top: 6px; flex-wrap: wrap; }
.muted { color: #9ca3af; font-size: 12px; }
.result-pre { max-height: 360px; overflow: auto; background: #0f172a; color: #e2e8f0; padding: 10px; border-radius: 6px; font-size: 12px; }
.waiting_human, .failed { color: #d97706; }
.success { color: #059669; }
.human-box { margin: 8px 0; padding: 8px; background: #fffbeb; border-radius: 6px; }
</style>
