<template>
  <div class="page-wrap">
    <page-section title="项目设置">
      <template slot="extra">
        <el-button size="small" @click="goBackToList">返回</el-button>
      </template>
      <el-tabs v-model="activeTab">
        <el-tab-pane label="项目成员" name="members">
          <div class="toolbar-wrap">
            <el-button type="primary" size="small" @click="openMemberDialog">新增成员</el-button>
          </div>
          <el-table :data="members" border>
            <el-table-column prop="project_name" label="项目名称"></el-table-column>
            <el-table-column prop="username" label="用户名"></el-table-column>
            <el-table-column prop="role_name" label="角色"></el-table-column>
            <el-table-column prop="joined_time" label="加入时间"></el-table-column>
          </el-table>
          <div style="margin-top: 16px; text-align: right;">
            <el-pagination
              :current-page="memberPageNo"
              :page-size="memberPageSize"
              :page-sizes="[10, 20, 50, 100]"
              :total="memberTotal"
              layout="total, sizes, prev, pager, next, jumper"
              @size-change="handleMemberSizeChange"
              @current-change="handleMemberCurrentChange">
            </el-pagination>
          </div>
        </el-tab-pane>
        <el-tab-pane label="环境配置" name="environments">
          <div class="toolbar-wrap">
            <el-button type="primary" size="small" @click="openEnvironmentDialog()">新增环境</el-button>
          </div>
          <el-table :data="environments" border>
            <el-table-column prop="name" label="环境" width="120"></el-table-column>
            <el-table-column label="数据库连接" min-width="220">
              <template slot-scope="scope">
                <span v-if="envDbSummary(scope.row)">{{ envDbSummary(scope.row) }}</span>
                <el-tag v-else size="mini" type="info">未配置</el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="variables" label="变量">
              <template slot-scope="scope">
                <json-viewer :value="envVariablesWithoutDb(scope.row)"></json-viewer>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="140" fixed="right">
              <template slot-scope="scope">
                <el-button type="text" size="small" @click="openEnvironmentDialog(scope.row)">编辑</el-button>
                <el-button type="text" size="small" style="color: #f56c6c;" @click="handleEnvironmentDelete(scope.row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
          <div style="margin-top: 16px; text-align: right;">
            <el-pagination
              :current-page="environmentPageNo"
              :page-size="environmentPageSize"
              :page-sizes="[10, 20, 50, 100]"
              :total="environmentTotal"
              layout="total, sizes, prev, pager, next, jumper"
              @size-change="handleEnvironmentSizeChange"
              @current-change="handleEnvironmentCurrentChange">
            </el-pagination>
          </div>
        </el-tab-pane>
        <el-tab-pane label="Hook 配置" name="hooks">
          <div class="toolbar-wrap hook-toolbar">
            <div class="hook-toolbar-left">
              <el-select
                v-model="hookTypeFilter"
                clearable
                placeholder="Hook 类型"
                size="small"
                style="width: 140px;"
                @change="onHookTypeFilterChange">
                <el-option label="飞书" :value="1" />
                <el-option label="钉钉" :value="2" />
                <el-option label="企微" :value="3" />
              </el-select>
            </div>
            <el-button type="primary" size="small" @click="openHookDialog('create')">新增 Hook</el-button>
          </div>
          <el-table v-loading="hookLoading" :data="hooks" border>
            <el-table-column prop="hook_type_name" label="类型" width="100">
              <template slot-scope="scope">{{ scope.row.hook_type_name || hookTypeLabel(scope.row.hook_type) }}</template>
            </el-table-column>
            <el-table-column label="Webhook" min-width="220" show-overflow-tooltip>
              <template slot-scope="scope">{{ scope.row.webhook_url || scope.row.webhookUrl || '-' }}</template>
            </el-table-column>
            <el-table-column label="启用" width="80">
              <template slot-scope="scope">
                <el-tag size="mini" :type="(scope.row.enabled === 1 || scope.row.enabled === true) ? 'success' : 'info'">
                  {{ (scope.row.enabled === 1 || scope.row.enabled === true) ? '启用' : '禁用' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column prop="description" label="描述" min-width="140" show-overflow-tooltip />
            <el-table-column label="创建时间" width="170">
              <template slot-scope="scope">{{ scope.row.created_time || scope.row.createdTime || '-' }}</template>
            </el-table-column>
            <el-table-column label="操作" width="140" fixed="right">
              <template slot-scope="scope">
                <el-button type="text" size="small" @click="openHookDialog('edit', scope.row)">编辑</el-button>
                <el-button type="text" size="small" style="color: #f56c6c;" @click="handleHookDelete(scope.row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
          <div style="margin-top: 16px; text-align: right;">
            <el-pagination
              :current-page="hookPageNo"
              :page-size="hookPageSize"
              :page-sizes="[10, 20, 50, 100]"
              :total="hookTotal"
              layout="total, sizes, prev, pager, next, jumper"
              @size-change="handleHookSizeChange"
              @current-change="handleHookCurrentChange">
            </el-pagination>
          </div>
        </el-tab-pane>
        <el-tab-pane label="代码仓库" name="codePrd">
          <el-alert
            title="AI智能问数 / 对话造数会拉取仓库代码，并结合库表判断查哪张表。支持配置多个仓库（微服务、前后端分离）。"
            type="info"
            :closable="false"
            show-icon
            style="margin-bottom: 12px;" />
          <div class="toolbar-wrap" style="margin-bottom: 10px;">
            <el-button size="small" type="primary" icon="el-icon-plus" @click="openGitRepoDialog()">添加仓库</el-button>
            <el-button size="small" :loading="gitRepoLoading" @click="loadGitRepos">刷新</el-button>
          </div>
          <el-table v-loading="gitRepoLoading" :data="gitRepos" border size="small">
            <el-table-column label="名称" prop="name" min-width="120" show-overflow-tooltip />
            <el-table-column label="角色" width="100">
              <template slot-scope="scope">{{ roleTagLabel(scope.row.roleTag) }}</template>
            </el-table-column>
            <el-table-column label="仓库地址" prop="repoUrl" min-width="220" show-overflow-tooltip />
            <el-table-column label="默认分支" prop="defaultBranch" width="120" show-overflow-tooltip />
            <el-table-column label="主仓" width="70">
              <template slot-scope="scope">
                <el-tag v-if="scope.row.isPrimary" size="mini" type="success">是</el-tag>
                <span v-else>-</span>
              </template>
            </el-table-column>
            <el-table-column label="启用" width="70">
              <template slot-scope="scope">
                <el-tag size="mini" :type="scope.row.enabled ? 'success' : 'info'">{{ scope.row.enabled ? '是' : '否' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="160" fixed="right">
              <template slot-scope="scope">
                <el-button type="text" @click="openGitRepoDialog(scope.row)">编辑</el-button>
                <el-button type="text" style="color:#F56C6C;" @click="removeGitRepo(scope.row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-divider content-position="left">代码转 PRD（可选，使用主仓）</el-divider>
          <div class="code-prd-prompt-wrap">
            <el-input
              v-model="codePrdPromptAppend"
              type="textarea"
              :rows="3"
              maxlength="2000"
              show-word-limit
              placeholder="请输入本次生成 PRD 的补充提示词，例如重点分析某个业务流程、补充特定角色视角或输出格式要求" />
          </div>
          <div class="toolbar-wrap hook-toolbar">
            <div class="hook-toolbar-left">
              <el-select v-model="codePrdGenerateBranch" filterable placeholder="选择生成分支" size="small" style="width: 220px;" @focus="loadCodePrdBranches">
                <el-option v-for="branch in codePrdBranches" :key="branch" :label="branch" :value="branch" />
              </el-select>
            </div>
            <el-button type="primary" size="small" :loading="codePrdGenerating" @click="generateCodePrd">生成 PRD</el-button>
          </div>
          <div v-if="codePrdProgressVisible" class="code-prd-progress-wrap">
            <div class="code-prd-progress-head">
              <span>{{ codePrdProgressTitle }}</span>
              <span class="code-prd-progress-status">{{ codePrdProgressText }}</span>
            </div>
            <el-progress
              :percentage="codePrdProgressPercent"
              :status="codePrdProgressStatus"
              :stroke-width="8" />
          </div>
          <el-table v-loading="codePrdLoading" :data="codePrdRecords" border>
            <el-table-column prop="title" label="文档标题" min-width="180" show-overflow-tooltip />
            <el-table-column prop="repo_url" label="仓库地址" min-width="220" show-overflow-tooltip />
            <el-table-column prop="branch" label="分支" width="140" show-overflow-tooltip />
            <el-table-column label="状态" width="100">
              <template slot-scope="scope">
                <el-tag size="mini" :type="codePrdStatusType(scope.row.status)">{{ codePrdStatusLabel(scope.row.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="创建时间" width="170">
              <template slot-scope="scope">{{ scope.row.created_time || scope.row.createdTime || '-' }}</template>
            </el-table-column>
            <el-table-column label="操作" width="180" fixed="right">
              <template slot-scope="scope">
                <el-button type="text" size="small" @click="openCodePrdDetail(scope.row)">{{ Number(scope.row.status) === 3 ? '查看错误' : '查看' }}</el-button>
                <el-button type="text" size="small" :disabled="Number(scope.row.status) !== 2" @click="downloadCodePrdDocx(scope.row)">导出docx</el-button>
              </template>
            </el-table-column>
          </el-table>
          <div style="margin-top: 16px; text-align: right;">
            <el-pagination
              :current-page="codePrdPageNo"
              :page-size="codePrdPageSize"
              :page-sizes="[10, 20, 50]"
              :total="codePrdTotal"
              layout="total, sizes, prev, pager, next, jumper"
              @size-change="handleCodePrdSizeChange"
              @current-change="handleCodePrdCurrentChange">
            </el-pagination>
          </div>

          <el-divider content-position="left">代码转单元测试（生成可下载的单测源码，不入库用例树）</el-divider>
          <el-alert
            title="与「AI生成用例」不同：这里根据仓库源码生成 pytest / JUnit5 / Jest 测试文件，可预览并下载 zip；不会写入测试用例库。"
            type="info"
            :closable="false"
            show-icon
            style="margin-bottom: 12px;" />
          <div class="toolbar-wrap hook-toolbar">
            <div class="hook-toolbar-left" style="display:flex;flex-wrap:wrap;gap:8px;align-items:center;">
              <el-select v-model="unitTestGitRepoId" filterable clearable placeholder="选择仓库" size="small" style="width: 200px;" @change="onUnitTestRepoChange">
                <el-option
                  v-for="repo in gitRepos"
                  :key="repo.id || repo.repoUrl"
                  :label="(repo.name || '仓库') + (repo.isPrimary ? '（主仓）' : '')"
                  :value="repo.id" />
              </el-select>
              <el-select v-model="unitTestBranch" filterable placeholder="分支" size="small" style="width: 180px;" @change="onUnitTestBranchChange" @focus="loadUnitTestBranches">
                <el-option v-for="branch in unitTestBranches" :key="branch" :label="branch" :value="branch" />
              </el-select>
              <el-select
                v-model="unitTestCommitSha"
                filterable
                clearable
                placeholder="选择提交（按该提交新增功能生成）"
                size="small"
                style="width: 360px;"
                :loading="unitTestCommitsLoading"
                @focus="loadUnitTestCommits">
                <el-option
                  v-for="c in unitTestCommits"
                  :key="c.sha"
                  :label="(c.shortSha || c.sha.slice(0, 7)) + ' · ' + (c.message || '')"
                  :value="c.sha">
                  <span style="float:left;color:#8492a6;font-size:12px;margin-right:8px;">{{ c.shortSha || (c.sha || '').slice(0, 7) }}</span>
                  <span style="font-size:12px;">{{ c.message }}</span>
                </el-option>
              </el-select>
              <el-select v-model="unitTestFramework" size="small" style="width: 140px;">
                <el-option label="pytest" value="pytest" />
                <el-option label="JUnit5" value="junit5" />
                <el-option label="Jest" value="jest" />
              </el-select>
              <el-checkbox v-model="unitTestAutoRun" style="margin-left:4px;">生成后自动跑测</el-checkbox>
            </div>
            <div>
              <el-button size="small" :loading="unitTestDetecting" @click="detectUnitTestCandidates">扫描候选</el-button>
              <el-button type="primary" size="small" :loading="unitTestGenerating" @click="generateUnitTest">生成单测</el-button>
              <el-button
                v-if="unitTestActiveRecordId && unitTestProgressVisible && unitTestProgressPercent < 100"
                size="small"
                type="danger"
                plain
                @click="cancelUnitTest">取消</el-button>
            </div>
          </div>
          <div class="code-prd-prompt-wrap">
            <el-input
              v-model="unitTestPromptAppend"
              type="textarea"
              :rows="2"
              maxlength="2000"
              show-word-limit
              placeholder="可选：补充提示词；选择提交后将只针对该提交变更的源码生成单测" />
          </div>
          <div v-if="unitTestCandidates.length" style="margin-bottom: 12px;">
            <div style="margin-bottom: 6px; color: #606266; font-size: 13px;">
              候选源文件（勾选后参与生成；不勾选则自动取扫描结果前 {{ unitTestMaxFiles }} 个）
              <span v-if="unitTestLanguage"> · 识别语言：{{ unitTestLanguage }}</span>
            </div>
            <el-table
              ref="unitTestCandidateTable"
              :data="unitTestCandidates"
              border
              size="mini"
              max-height="220"
              @selection-change="onUnitTestCandidateSelection">
              <el-table-column type="selection" width="45" />
              <el-table-column prop="path" label="路径" min-width="280" show-overflow-tooltip />
              <el-table-column prop="score" label="评分" width="70" />
              <el-table-column prop="chars" label="字符" width="80" />
            </el-table>
          </div>
          <div v-if="unitTestProgressVisible" class="code-prd-progress-wrap">
            <div class="code-prd-progress-head">
              <span>{{ unitTestProgressTitle }}</span>
              <span class="code-prd-progress-status">{{ unitTestProgressText }}</span>
            </div>
            <el-progress
              :percentage="unitTestProgressPercent"
              :status="unitTestProgressStatus"
              :stroke-width="8" />
          </div>
          <el-table v-loading="unitTestLoading" :data="unitTestRecords" border size="small">
            <el-table-column prop="framework" label="框架" width="90" />
            <el-table-column prop="repo_url" label="仓库地址" min-width="200" show-overflow-tooltip>
              <template slot-scope="scope">{{ scope.row.repo_url || scope.row.repoUrl || '-' }}</template>
            </el-table-column>
            <el-table-column prop="branch" label="分支" width="120" show-overflow-tooltip />
            <el-table-column label="状态" width="100">
              <template slot-scope="scope">
                <el-tag size="mini" :type="unitTestStatusType(scope.row.status)">{{ unitTestStatusLabel(scope.row.status) }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="创建时间" width="170">
              <template slot-scope="scope">{{ scope.row.created_time || scope.row.createdTime || '-' }}</template>
            </el-table-column>
            <el-table-column label="提交" width="110" show-overflow-tooltip>
              <template slot-scope="scope">
                {{ (scope.row.commit_sha || scope.row.commitSha || '-').toString().slice(0, 8) }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="280" fixed="right">
              <template slot-scope="scope">
                <el-button type="text" size="small" @click="openUnitTestDetail(scope.row)">
                  {{ Number(scope.row.status) === 3 ? '查看错误' : '查看' }}
                </el-button>
                <el-button type="text" size="small" :disabled="Number(scope.row.status) !== 2" @click="runUnitTest(scope.row)">跑测</el-button>
                <el-button type="text" size="small" :disabled="Number(scope.row.status) !== 2" @click="downloadUnitTestZip(scope.row)">下载zip</el-button>
              </template>
            </el-table-column>
          </el-table>
          <div style="margin-top: 16px; text-align: right;">
            <el-pagination
              :current-page="unitTestPageNo"
              :page-size="unitTestPageSize"
              :page-sizes="[10, 20, 50]"
              :total="unitTestTotal"
              layout="total, sizes, prev, pager, next, jumper"
              @size-change="handleUnitTestSizeChange"
              @current-change="handleUnitTestCurrentChange">
            </el-pagination>
          </div>
        </el-tab-pane>
      </el-tabs>
    </page-section>

    <el-dialog title="新增成员" :visible.sync="memberDialogVisible" width="520px" @close="resetMemberForm">
      <el-form ref="memberForm" :model="memberForm" :rules="memberRules" label-width="94px" size="small">
        <el-form-item label="选择用户" prop="user_ids">
          <el-select
            v-model="memberForm.user_ids"
            multiple
            filterable
            placeholder="请选择用户"
            style="width: 100%;"
            @focus="loadUserOptions">
            <el-option
              v-for="item in userOptions"
              :key="item.id"
              :label="item.username + (item.real_name ? ' (' + item.real_name + ')' : '')"
              :value="item.id">
            </el-option>
            <el-option v-if="userHasMore" disabled style="text-align: center;">
              <span v-if="userLoading">加载中...</span>
              <span v-else @click.stop="loadMoreUsers">加载更多</span>
            </el-option>
          </el-select>
        </el-form-item>
      </el-form>
      <span slot="footer">
        <el-button size="small" @click="memberDialogVisible = false">取消</el-button>
        <el-button type="primary" size="small" :loading="memberSubmitting" @click="submitMember">确定</el-button>
      </span>
    </el-dialog>

    <el-dialog
      :title="environmentDialogMode === 'edit' ? '编辑环境' : '新增环境'"
      :visible.sync="environmentDialogVisible"
      width="560px"
      :close-on-click-modal="false"
      @close="resetEnvironmentForm">
      <el-form ref="environmentForm" :model="environmentForm" :rules="environmentRules" label-width="100px" size="small">
        <el-form-item label="环境名称" prop="name">
          <el-input v-model.trim="environmentForm.name" maxlength="64" placeholder="如 dev / st / pre"></el-input>
        </el-form-item>
        <el-divider content-position="left">造数数据库连接</el-divider>
        <el-form-item label="主机" prop="dbHost">
          <el-input v-model.trim="environmentForm.dbHost" placeholder="如 192.168.1.100"></el-input>
        </el-form-item>
        <el-form-item label="端口" prop="dbPort">
          <el-input-number v-model="environmentForm.dbPort" :min="1" :max="65535" controls-position="right" style="width: 100%;" />
        </el-form-item>
        <el-form-item label="数据库" prop="dbName">
          <el-input v-model.trim="environmentForm.dbName" placeholder="数据库名"></el-input>
        </el-form-item>
        <el-form-item label="用户名" prop="dbUser">
          <el-input v-model.trim="environmentForm.dbUser" placeholder="用户名"></el-input>
        </el-form-item>
        <el-form-item label="密码" prop="dbPassword">
          <el-input
            v-model="environmentForm.dbPassword"
            type="password"
            show-password
            :placeholder="environmentDialogMode === 'edit' ? '不修改请留空' : '密码'" />
        </el-form-item>
        <el-divider content-position="left">其他变量（可选）</el-divider>
        <el-form-item label="变量JSON" prop="variablesText">
          <el-input
            v-model.trim="environmentForm.variablesText"
            type="textarea"
            :rows="4"
            placeholder='可选，例如 {"baseUrl":"https://test.com"}；数据库连接请用上方表单填写'></el-input>
        </el-form-item>
      </el-form>
      <span slot="footer">
        <el-button size="small" @click="environmentDialogVisible = false">取消</el-button>
        <el-button type="primary" size="small" :loading="environmentSubmitting" @click="submitEnvironment">确定</el-button>
      </span>
    </el-dialog>

    <el-dialog
      :title="hookDialogMode === 'create' ? '新增 Hook' : '编辑 Hook'"
      :visible.sync="hookDialogVisible"
      width="560px"
      @close="resetHookForm">
      <el-form ref="hookFormRef" :model="hookForm" :rules="hookRules" label-width="100px" size="small">
        <el-form-item label="Hook 类型" prop="hookType">
          <el-select v-model="hookForm.hookType" placeholder="请选择" style="width: 100%;" :disabled="hookDialogMode === 'edit'">
            <el-option label="飞书" :value="1" />
            <el-option label="钉钉" :value="2" />
            <el-option label="企微" :value="3" />
          </el-select>
        </el-form-item>
        <el-form-item label="Webhook" prop="webhookUrl">
          <el-input v-model.trim="hookForm.webhookUrl" type="textarea" :rows="2" placeholder="Webhook 地址" />
        </el-form-item>
        <el-form-item label="签名密钥" prop="secret">
          <el-input v-model.trim="hookForm.secret" show-password placeholder="可选，飞书/钉钉等签名校验用" />
        </el-form-item>
        <el-form-item label="启用" prop="enabled">
          <el-switch v-model="hookForm.enabled" :active-value="1" :inactive-value="0" />
        </el-form-item>
        <el-form-item label="描述" prop="description">
          <el-input v-model.trim="hookForm.description" maxlength="200" show-word-limit placeholder="说明用途" />
        </el-form-item>
        <el-form-item label="扩展配置" prop="configText">
          <el-input v-model.trim="hookForm.configText" type="textarea" :rows="4" placeholder='JSON，默认 {}' />
        </el-form-item>
      </el-form>
      <span slot="footer">
        <el-button size="small" @click="hookDialogVisible = false">取消</el-button>
        <el-button type="primary" size="small" :loading="hookSubmitting" @click="submitHook">确定</el-button>
      </span>
    </el-dialog>

    <el-dialog :title="gitRepoForm.id ? '编辑代码仓库' : '添加代码仓库'" :visible.sync="gitRepoDialogVisible" width="560px" :close-on-click-modal="false">
      <el-form ref="gitRepoForm" :model="gitRepoForm" :rules="gitRepoRules" label-width="100px" size="small">
        <el-form-item label="名称" prop="name">
          <el-input v-model.trim="gitRepoForm.name" placeholder="如：用户服务 / 前端 / 订单微服务" />
        </el-form-item>
        <el-form-item label="角色" prop="roleTag">
          <el-select v-model="gitRepoForm.roleTag" style="width:100%;">
            <el-option label="后端" value="backend" />
            <el-option label="前端" value="frontend" />
            <el-option label="微服务" value="service" />
            <el-option label="其他" value="other" />
          </el-select>
        </el-form-item>
        <el-form-item label="仓库地址" prop="repoUrl">
          <el-input v-model.trim="gitRepoForm.repoUrl" placeholder="https://...git 或 git@..." />
        </el-form-item>
        <el-form-item label="默认分支" prop="defaultBranch">
          <el-select v-model="gitRepoForm.defaultBranch" filterable allow-create default-first-option style="width:100%;" @focus="loadBranchesForGitRepoForm">
            <el-option v-for="branch in codePrdBranches" :key="branch" :label="branch" :value="branch" />
          </el-select>
        </el-form-item>
        <el-form-item label="设为主仓">
          <el-switch v-model="gitRepoForm.isPrimary" :active-value="1" :inactive-value="0" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="gitRepoForm.enabled" :active-value="1" :inactive-value="0" />
        </el-form-item>
      </el-form>
      <span slot="footer">
        <el-button size="small" @click="gitRepoDialogVisible = false">取消</el-button>
        <el-button size="small" :loading="codePrdBranchLoading" @click="loadBranchesForGitRepoForm">获取分支</el-button>
        <el-button size="small" type="primary" :loading="gitRepoSaving" @click="saveGitRepo">保存</el-button>
      </span>
    </el-dialog>
    <el-dialog title="代码转 PRD" :visible.sync="codePrdDetailVisible" width="780px" class="code-prd-detail-dialog">
      <div v-loading="codePrdDetailLoading">
        <div v-if="codePrdDetail.error_message" class="code-prd-error">{{ codePrdDetail.error_message }}</div>
        <pre class="code-prd-markdown">{{ codePrdDetail.prd_markdown || codePrdDetail.prdMarkdown || '暂无PRD内容' }}</pre>
      </div>
      <span slot="footer">
        <el-button size="small" @click="codePrdDetailVisible = false">关闭</el-button>
        <el-button type="primary" size="small" :disabled="Number(codePrdDetail.status) !== 2" @click="downloadCodePrdDocx(codePrdDetail)">导出docx</el-button>
      </span>
    </el-dialog>
    <el-dialog title="单元测试产物" :visible.sync="unitTestDetailVisible" width="900px" class="code-prd-detail-dialog">
      <div v-loading="unitTestDetailLoading">
        <div v-if="unitTestRunResult && unitTestRunResult.status" class="unit-test-run-box">
          <div class="unit-test-run-head">
            <el-tag size="mini" :type="unitTestRunStatusType(unitTestRunResult.status)">
              {{ unitTestRunStatusLabel(unitTestRunResult.status) }}
            </el-tag>
            <span>exit={{ unitTestRunResult.exitCode }} · {{ unitTestRunResult.durationMs || 0 }}ms</span>
            <span class="unit-test-run-cmd">{{ unitTestRunResult.command }}</span>
          </div>
          <pre class="unit-test-run-log">{{ (unitTestRunResult.stdout || '') + (unitTestRunResult.stderr ? ('\n[stderr]\n' + unitTestRunResult.stderr) : '') || '暂无输出' }}</pre>
        </div>
        <el-alert
          v-if="unitTestDetailWarning"
          :title="unitTestDetailWarning"
          type="warning"
          :closable="false"
          show-icon
          style="margin-bottom: 10px;" />
        <el-alert
          v-if="unitTestSkippedList.length"
          type="info"
          :closable="false"
          show-icon
          style="margin-bottom: 10px;"
          :title="'已跳过 ' + unitTestSkippedList.length + ' 个文件（多为 script setup 且无导出的 Vue 组件）'">
          <div style="max-height: 96px; overflow: auto; font-size: 12px; line-height: 1.5;">
            <div v-for="(s, idx) in unitTestSkippedList" :key="idx">{{ s }}</div>
          </div>
        </el-alert>
        <div
          v-if="unitTestHardError"
          class="code-prd-error">{{ unitTestHardError }}</div>
        <div class="unit-test-detail-layout">
          <div class="unit-test-file-list">
            <div
              v-for="f in unitTestDetailFiles"
              :key="f.path"
              class="unit-test-file-item"
              :class="{ active: unitTestPreviewPath === f.path }"
              @click="loadUnitTestFile(f.path)">
              {{ f.path }}
            </div>
            <div v-if="!unitTestDetailFiles.length" class="unit-test-empty">暂无文件</div>
          </div>
          <pre class="unit-test-preview">{{ unitTestPreviewContent || '选择左侧文件预览' }}</pre>
        </div>
      </div>
      <span slot="footer">
        <el-button
          size="small"
          :loading="unitTestRunning"
          :disabled="Number(unitTestDetail.status) !== 2"
          @click="runUnitTest(unitTestDetail)">重新跑测</el-button>
        <el-button
          size="small"
          type="primary"
          :disabled="Number(unitTestDetail.status) !== 2"
          @click="downloadUnitTestZip(unitTestDetail)">下载 zip</el-button>
        <el-button size="small" @click="unitTestDetailVisible = false">关闭</el-button>
      </span>
    </el-dialog>
  </div>
</template>

<script>
import PageSection from '@/components/TestPlatform/common/PageSection'
import JsonViewer from '@/components/TestPlatform/common/JsonViewer'
import {
  createEnvironment,
  createProjectMember,
  createProjectHook,
  deleteEnvironment,
  deleteProjectHook,
  getProjectEnvironments,
  getProjectHookDetail,
  getProjectHookList,
  getProjectMembers,
  getProjectCodePrdBranches,
  getProjectCodePrdConfig,
  getProjectCodePrdDetail,
  getProjectCodePrdList,
  generateProjectCodePrd,
  exportProjectCodePrdDocx,
  saveProjectCodePrdConfig,
  getProjectGitRepos,
  saveProjectGitRepo,
  deleteProjectGitRepo,
  detectProjectUnitTest,
  getProjectUnitTestCommits,
  generateProjectUnitTest,
  runProjectUnitTest,
  getProjectUnitTestList,
  getProjectUnitTestDetail,
  getProjectUnitTestProgress,
  getProjectUnitTestFile,
  exportProjectUnitTestZip,
  cancelProjectUnitTest,
  updateEnvironment,
  updateProjectHook
} from '@/api/projectApi'
import { getUserList } from '@/api/rbacApi'

const getDefaultMemberForm = () => ({
  user_ids: []
})

const getDefaultEnvironmentForm = () => ({
  id: null,
  name: '',
  variablesText: '{}',
  dbHost: '',
  dbPort: 5432,
  dbName: '',
  dbUser: '',
  dbPassword: '',
  existingDbPassword: ''
})

const getDefaultHookForm = () => ({
  hookId: null,
  hookType: 1,
  webhookUrl: '',
  secret: '',
  enabled: 1,
  description: '',
  configText: '{}'
})

const getDefaultCodePrdConfig = () => ({
  repoUrl: '',
  defaultBranch: ''
})

export default {
  name: 'ProjectSettings',
  components: { PageSection, JsonViewer },
  data() {
    return {
      activeTab: 'members',
      memberPageNo: 1,
      memberPageSize: 10,
      memberTotal: 0,
      environmentPageNo: 1,
      environmentPageSize: 10,
      environmentTotal: 0,
      members: [],
      environments: [],
      memberDialogVisible: false,
      environmentDialogVisible: false,
      environmentDialogMode: 'create',
      memberSubmitting: false,
      environmentSubmitting: false,
      memberForm: getDefaultMemberForm(),
      environmentForm: getDefaultEnvironmentForm(),
      memberRules: {
        user_ids: [{ required: true, message: '请选择用户', trigger: 'change' }]
      },
      environmentRules: {
        name: [{ required: true, message: '请输入环境名称', trigger: 'blur' }]
      },
      userOptions: [],
      userLoading: false,
      userPageNo: 1,
      userPageSize: 10,
      userTotal: 0,
      userHasMore: false,
      hooks: [],
      hookPageNo: 1,
      hookPageSize: 10,
      hookTotal: 0,
      hookLoading: false,
      hookTypeFilter: '',
      hookDialogVisible: false,
      hookDialogMode: 'create',
      hookSubmitting: false,
      hookForm: getDefaultHookForm(),
      hookRules: {
        hookType: [{ required: true, message: '请选择类型', trigger: 'change' }],
        webhookUrl: [{ required: true, message: '请输入 Webhook 地址', trigger: 'blur' }],
        configText: [
          {
            validator: (rule, value, callback) => {
              const s = (value || '').trim()
              if (!s) {
                callback()
                return
              }
              try {
                JSON.parse(s)
                callback()
              } catch (e) {
                callback(new Error('扩展配置须为合法 JSON'))
              }
            },
            trigger: 'blur'
          }
        ]
      },
      codePrdConfig: getDefaultCodePrdConfig(),
      codePrdRules: {
        repoUrl: [{ required: true, message: '请输入Git仓库地址', trigger: 'blur' }],
        defaultBranch: [{ required: true, message: '请选择默认分支', trigger: 'change' }]
      },
      gitRepos: [],
      gitRepoLoading: false,
      gitRepoSaving: false,
      gitRepoDialogVisible: false,
      gitRepoForm: {
        id: null,
        name: '',
        roleTag: 'backend',
        repoUrl: '',
        defaultBranch: 'master',
        isPrimary: 0,
        enabled: 1
      },
      gitRepoRules: {
        name: [{ required: true, message: '请输入名称', trigger: 'blur' }],
        repoUrl: [{ required: true, message: '请输入Git仓库地址', trigger: 'blur' }],
        defaultBranch: [{ required: true, message: '请选择默认分支', trigger: 'change' }]
      },
      codePrdBranches: [],
      codePrdBranchLoading: false,
      codePrdConfigSaving: false,
      codePrdGenerating: false,
      codePrdLoading: false,
      codePrdRecords: [],
      codePrdPageNo: 1,
      codePrdPageSize: 10,
      codePrdTotal: 0,
      codePrdGenerateBranch: '',
      codePrdPromptAppend: '',
      codePrdRefreshTimer: null,
      codePrdActiveRecordId: null,
      codePrdProgressVisible: false,
      codePrdProgressPercent: 0,
      codePrdProgressText: '',
      codePrdProgressTitle: 'PRD生成进度',
      codePrdProgressStatus: null,
      codePrdDetailVisible: false,
      codePrdDetailLoading: false,
      codePrdDetail: {},
      unitTestGitRepoId: null,
      unitTestBranch: '',
      unitTestBranches: [],
      unitTestCommitSha: '',
      unitTestCommits: [],
      unitTestCommitsLoading: false,
      unitTestFramework: 'pytest',
      unitTestAutoRun: true,
      unitTestPromptAppend: '',
      unitTestLanguage: '',
      unitTestMaxFiles: 40,
      unitTestCandidates: [],
      unitTestSelectedPaths: [],
      unitTestDetecting: false,
      unitTestGenerating: false,
      unitTestRunning: false,
      unitTestLoading: false,
      unitTestRecords: [],
      unitTestPageNo: 1,
      unitTestPageSize: 10,
      unitTestTotal: 0,
      unitTestRefreshTimer: null,
      unitTestActiveRecordId: null,
      unitTestProgressVisible: false,
      unitTestProgressPercent: 0,
      unitTestProgressText: '',
      unitTestProgressTitle: '单元测试生成进度',
      unitTestProgressStatus: null,
      unitTestDetailVisible: false,
      unitTestDetailLoading: false,
      unitTestDetail: {},
      unitTestDetailFiles: [],
      unitTestPreviewPath: '',
      unitTestPreviewContent: '',
      unitTestRunResult: null,
      unitTestSkippedList: [],
      unitTestDetailWarning: '',
      unitTestHardError: ''
    }
  },
  methods: {
    goBackToList() {
      this.$router.push({ path: '/test-platform/project' })
    },
    getProjectId() {
      return this.$route.query.projectId || 1
    },
    hookTypeLabel(type) {
      const map = { 1: '飞书', 2: '钉钉', 3: '企微' }
      return map[Number(type)] || type || '-'
    },
    onHookTypeFilterChange() {
      this.hookPageNo = 1
      this.fetchHooks()
    },
    fetchHooks() {
      const projectId = this.getProjectId()
      this.hookLoading = true
      const params = {
        projectId,
        pageNo: this.hookPageNo,
        pageSize: this.hookPageSize
      }
      if (this.hookTypeFilter !== '' && this.hookTypeFilter !== null && this.hookTypeFilter !== undefined) {
        params.hookType = this.hookTypeFilter
      }
      getProjectHookList(params)
        .then(res => {
          const data = (res && res.data) || res || {}
          const list = data.list || data.items || []
          this.hooks = Array.isArray(list) ? list : []
          this.hookTotal = Number(data.total != null ? data.total : this.hooks.length)
        })
        .catch(() => {
          this.hooks = []
          this.hookTotal = 0
        })
        .finally(() => {
          this.hookLoading = false
        })
    },
    openHookDialog(mode, row) {
      this.hookDialogMode = mode
      if (mode === 'create') {
        this.hookForm = getDefaultHookForm()
        this.hookDialogVisible = true
        this.$nextTick(() => {
          if (this.$refs.hookFormRef) this.$refs.hookFormRef.clearValidate()
        })
        return
      }
      const id = row && (row.id != null ? row.id : row.hookId)
      if (id == null) {
        this.$message.warning('缺少 Hook ID')
        return
      }
      getProjectHookDetail(id)
        .then(res => {
          const d = (res && res.data) || res || {}
          const cfg = d.config
          let configText = '{}'
          if (cfg != null && typeof cfg === 'object') {
            try {
              configText = JSON.stringify(cfg, null, 0)
            } catch (e) {
              configText = '{}'
            }
          } else if (typeof cfg === 'string' && cfg.trim()) {
            configText = cfg.trim()
          }
          this.hookForm = {
            hookId: d.id,
            hookType: d.hook_type != null ? d.hook_type : d.hookType,
            webhookUrl: d.webhook_url || d.webhookUrl || '',
            secret: d.secret != null ? String(d.secret) : '',
            enabled: d.enabled === 0 || d.enabled === false ? 0 : 1,
            description: d.description || '',
            configText
          }
          this.hookDialogVisible = true
          this.$nextTick(() => {
            if (this.$refs.hookFormRef) this.$refs.hookFormRef.clearValidate()
          })
        })
        .catch(() => {})
    },
    resetHookForm() {
      this.hookForm = getDefaultHookForm()
      this.hookSubmitting = false
      this.$nextTick(() => {
        if (this.$refs.hookFormRef) this.$refs.hookFormRef.resetFields()
      })
    },
    submitHook() {
      this.$refs.hookFormRef.validate(valid => {
        if (!valid) return
        let config = {}
        const ct = (this.hookForm.configText || '').trim()
        if (ct) {
          try {
            config = JSON.parse(ct)
          } catch (e) {
            this.$message.error('扩展配置 JSON 无效')
            return
          }
        }
        this.hookSubmitting = true
        const done = () => {
          this.hookDialogVisible = false
          this.hookPageNo = 1
          this.fetchHooks()
        }
        if (this.hookDialogMode === 'create') {
          createProjectHook({
            projectId: Number(this.getProjectId()),
            hookType: this.hookForm.hookType,
            webhookUrl: this.hookForm.webhookUrl,
            secret: this.hookForm.secret || undefined,
            enabled: this.hookForm.enabled,
            description: this.hookForm.description || undefined,
            config
          })
            .then(res => {
              if (res && res.code === 20000) {
                this.$message.success((res && res.message) || '创建成功')
                done()
              } else {
                this.$message.error((res && res.message) || '创建失败')
              }
            })
            .finally(() => {
              this.hookSubmitting = false
            })
          return
        }
        const payload = {
          hookId: this.hookForm.hookId,
          hookType: this.hookForm.hookType,
          webhookUrl: this.hookForm.webhookUrl,
          enabled: this.hookForm.enabled,
          description: this.hookForm.description || undefined,
          config
        }
        if (String(this.hookForm.secret || '').trim() !== '') {
          payload.secret = this.hookForm.secret
        }
        updateProjectHook(payload)
          .then(res => {
            if (res && res.code === 20000) {
              this.$message.success((res && res.message) || '更新成功')
              done()
            } else {
              this.$message.error((res && res.message) || '更新失败')
            }
          })
          .finally(() => {
            this.hookSubmitting = false
          })
      })
    },
    handleHookDelete(row) {
      const id = row && (row.id != null ? row.id : row.hookId)
      if (id == null) {
        this.$message.warning('缺少 Hook ID')
        return
      }
      this.$confirm('确认删除该 Hook 配置？', '提示', { type: 'warning' })
        .then(() => deleteProjectHook({ hookId: id }))
        .then(res => {
          if (res && res.code === 20000) {
            this.$message.success((res && res.message) || '已删除')
            this.hookPageNo = 1
            this.fetchHooks()
          } else {
            this.$message.error((res && res.message) || '删除失败')
          }
        })
        .catch(() => {})
    },
    handleHookSizeChange(val) {
      this.hookPageSize = val
      this.hookPageNo = 1
      this.fetchHooks()
    },
    handleHookCurrentChange(val) {
      this.hookPageNo = val
      this.fetchHooks()
    },
    codePrdStatusLabel(status) {
      const map = { 0: '待生成', 1: '生成中', 2: '成功', 3: '失败' }
      return map[Number(status)] || '-'
    },
    codePrdStatusType(status) {
      const map = { 0: 'info', 1: 'warning', 2: 'success', 3: 'danger' }
      return map[Number(status)] || 'info'
    },
    roleTagLabel(tag) {
      const map = { backend: '后端', frontend: '前端', service: '微服务', other: '其他' }
      return map[tag] || tag || '-'
    },
    primaryGitRepo() {
      const list = this.gitRepos || []
      return list.find(item => Number(item.isPrimary) === 1 && Number(item.enabled) !== 0) || list.find(item => Number(item.enabled) !== 0) || list[0] || null
    },
    loadGitRepos() {
      this.gitRepoLoading = true
      return getProjectGitRepos({ projectId: this.getProjectId() })
        .then(res => {
          const data = (res && res.data) || {}
          this.gitRepos = data.list || []
          const primary = this.primaryGitRepo()
          if (primary) {
            this.codePrdConfig = {
              repoUrl: primary.repoUrl || '',
              defaultBranch: primary.defaultBranch || 'master'
            }
            if (!this.codePrdGenerateBranch) {
              this.codePrdGenerateBranch = primary.defaultBranch || ''
            }
          }
          this.ensureUnitTestRepoSelected()
        })
        .catch(() => { this.gitRepos = [] })
        .finally(() => { this.gitRepoLoading = false })
    },
    fetchCodePrdConfig() {
      return this.loadGitRepos()
    },
    openGitRepoDialog(row) {
      if (row) {
        this.gitRepoForm = {
          id: row.legacy ? null : row.id,
          name: row.name || '',
          roleTag: row.roleTag || 'backend',
          repoUrl: row.repoUrl || '',
          defaultBranch: row.defaultBranch || 'master',
          isPrimary: Number(row.isPrimary) ? 1 : 0,
          enabled: row.enabled == null ? 1 : Number(row.enabled)
        }
      } else {
        this.gitRepoForm = {
          id: null,
          name: '',
          roleTag: 'backend',
          repoUrl: '',
          defaultBranch: 'master',
          isPrimary: this.gitRepos.length ? 0 : 1,
          enabled: 1
        }
      }
      this.gitRepoDialogVisible = true
    },
    loadBranchesForGitRepoForm() {
      if (!this.gitRepoForm.repoUrl) {
        this.$message.warning('请先填写Git仓库地址')
        return
      }
      this.codePrdBranchLoading = true
      getProjectCodePrdBranches({ projectId: this.getProjectId(), repoUrl: this.gitRepoForm.repoUrl })
        .then(res => {
          const data = (res && res.data) || res || {}
          this.codePrdBranches = data.list || data.items || []
        })
        .finally(() => { this.codePrdBranchLoading = false })
    },
    loadCodePrdBranches() {
      const primary = this.primaryGitRepo()
      const repoUrl = (primary && primary.repoUrl) || this.codePrdConfig.repoUrl
      if (!repoUrl) {
        this.$message.warning('请先配置代码仓库')
        return
      }
      this.codePrdBranchLoading = true
      getProjectCodePrdBranches({ projectId: this.getProjectId(), repoUrl })
        .then(res => {
          const data = (res && res.data) || res || {}
          this.codePrdBranches = data.list || data.items || []
          if (!this.codePrdGenerateBranch && primary && primary.defaultBranch) {
            this.codePrdGenerateBranch = primary.defaultBranch
          }
        })
        .finally(() => { this.codePrdBranchLoading = false })
    },
    saveGitRepo() {
      this.$refs.gitRepoForm.validate(valid => {
        if (!valid) return
        this.gitRepoSaving = true
        const payload = {
          projectId: Number(this.getProjectId()),
          name: this.gitRepoForm.name,
          roleTag: this.gitRepoForm.roleTag,
          repoUrl: this.gitRepoForm.repoUrl,
          defaultBranch: this.gitRepoForm.defaultBranch,
          isPrimary: this.gitRepoForm.isPrimary,
          enabled: this.gitRepoForm.enabled
        }
        if (this.gitRepoForm.id) payload.id = this.gitRepoForm.id
        saveProjectGitRepo(payload)
          .then(() => {
            this.$message.success('仓库已保存')
            this.gitRepoDialogVisible = false
            this.loadGitRepos()
          })
          .finally(() => { this.gitRepoSaving = false })
      })
    },
    removeGitRepo(row) {
      if (row.legacy) {
        this.$message.warning('请先编辑并保存该仓库到新列表后再删除')
        return
      }
      this.$confirm('确认删除该代码仓库？', '提示', { type: 'warning' })
        .then(() => deleteProjectGitRepo({ id: row.id }))
        .then(() => {
          this.$message.success('已删除')
          this.loadGitRepos()
        })
        .catch(() => {})
    },
    saveCodePrdConfig() {
      // 兼容旧入口：保存到多仓列表
      this.gitRepoForm = {
        id: null,
        name: '默认仓库',
        roleTag: 'backend',
        repoUrl: this.codePrdConfig.repoUrl,
        defaultBranch: this.codePrdConfig.defaultBranch || 'master',
        isPrimary: 1,
        enabled: 1
      }
      this.saveGitRepo()
    },
    scheduleCodePrdRefresh() {
      if (this.codePrdRefreshTimer) {
        clearTimeout(this.codePrdRefreshTimer)
        this.codePrdRefreshTimer = null
      }
      const activeRecord = this.codePrdActiveRecordId
        ? this.codePrdRecords.find(item => String(item.id || item.recordId) === String(this.codePrdActiveRecordId))
        : null
      const hasRunningRecord = this.codePrdRecords.some(item => Number(item.status) === 1)
      const activeStatus = activeRecord ? Number(activeRecord.status) : null
      const shouldRefresh = hasRunningRecord || activeStatus === 0 || activeStatus === 1 || (this.codePrdProgressVisible && this.codePrdProgressPercent < 100)
      if (!shouldRefresh) {
        return
      }
      this.codePrdRefreshTimer = setTimeout(() => {
        this.fetchCodePrdRecords(true)
      }, 5000)
    },
    startCodePrdProgress(recordId) {
      this.codePrdActiveRecordId = recordId || null
      this.codePrdProgressVisible = true
      this.codePrdProgressPercent = 10
      this.codePrdProgressStatus = null
      this.codePrdProgressTitle = 'PRD生成进度'
      this.codePrdProgressText = '任务已创建，等待后台开始生成'
    },
    syncCodePrdProgress() {
      const activeRecord = this.codePrdActiveRecordId
        ? this.codePrdRecords.find(item => String(item.id || item.recordId) === String(this.codePrdActiveRecordId))
        : this.codePrdRecords.find(item => Number(item.status) === 1)
      if (!activeRecord) {
        return
      }
      this.codePrdActiveRecordId = activeRecord.id || activeRecord.recordId || this.codePrdActiveRecordId
      this.codePrdProgressVisible = true
      const status = Number(activeRecord.status)
      if (status === 0) {
        this.codePrdProgressStatus = null
        this.codePrdProgressPercent = Math.max(this.codePrdProgressPercent, 15)
        this.codePrdProgressText = '任务已创建，等待后台开始生成'
        return
      }
      if (status === 1) {
        this.codePrdProgressStatus = null
        this.codePrdProgressPercent = Math.min(Math.max(this.codePrdProgressPercent, 35) + 8, 90)
        this.codePrdProgressText = '正在拉取代码、分析仓库并调用大模型生成 PRD'
        return
      }
      if (status === 2) {
        this.codePrdProgressPercent = 100
        this.codePrdProgressStatus = 'success'
        this.codePrdProgressText = '生成完成，可查看或导出 docx'
        return
      }
      if (status === 3) {
        this.codePrdProgressPercent = 100
        this.codePrdProgressStatus = 'exception'
        this.codePrdProgressText = '生成失败，请查看错误信息'
      }
    },
    fetchCodePrdRecords(silent) {
      if (!silent) {
        this.codePrdLoading = true
      }
      getProjectCodePrdList({
        projectId: this.getProjectId(),
        pageNo: this.codePrdPageNo,
        pageSize: this.codePrdPageSize
      }).then(res => {
        const data = (res && res.data) || res || {}
        this.codePrdRecords = data.list || data.items || []
        this.codePrdTotal = data.total || data.totalCount || this.codePrdRecords.length
        this.syncCodePrdProgress()
        this.scheduleCodePrdRefresh()
      }).catch(() => {
        this.codePrdRecords = []
        this.codePrdTotal = 0
      }).finally(() => {
        this.codePrdLoading = false
      })
    },
    generateCodePrd() {
      const primary = this.primaryGitRepo()
      const repoUrl = (primary && primary.repoUrl) || this.codePrdConfig.repoUrl
      if (!repoUrl) {
        this.$message.warning('请先添加并配置代码仓库')
        return
      }
      if (!this.codePrdGenerateBranch) {
        this.$message.warning('请选择Git分支')
        return
      }
      this.codePrdGenerating = true
      generateProjectCodePrd({
        projectId: Number(this.getProjectId()),
        repoUrl,
        branch: this.codePrdGenerateBranch,
        promptAppend: this.codePrdPromptAppend
      }).then(res => {
        const data = (res && res.data) || {}
        this.$message.success('PRD生成任务已启动，正在拉取代码并调用大模型')
        this.startCodePrdProgress(data.id || data.recordId || res.id || res.recordId)
        this.codePrdPageNo = 1
        this.fetchCodePrdRecords()
      }).catch(() => {
        this.codePrdProgressVisible = true
        this.codePrdProgressPercent = 100
        this.codePrdProgressStatus = 'exception'
        this.codePrdProgressText = '任务启动失败，请稍后重试'
        this.fetchCodePrdRecords()
      }).finally(() => {
        this.codePrdGenerating = false
      })
    },
    openCodePrdDetail(row) {
      const id = row && (row.id || row.recordId)
      if (!id) return
      this.codePrdDetailVisible = true
      this.codePrdDetailLoading = true
      getProjectCodePrdDetail({ recordId: id }).then(res => {
        this.codePrdDetail = (res && res.data) || res || {}
      }).finally(() => {
        this.codePrdDetailLoading = false
      })
    },
    downloadCodePrdDocx(row) {
      const id = row && (row.id || row.recordId)
      if (!id) return
      exportProjectCodePrdDocx({ recordId: id }).then(blob => {
        const url = window.URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = 'code-prd-' + id + '.docx'
        document.body.appendChild(a)
        a.click()
        document.body.removeChild(a)
        window.URL.revokeObjectURL(url)
      })
    },
    handleCodePrdSizeChange(val) {
      this.codePrdPageSize = val
      this.codePrdPageNo = 1
      this.fetchCodePrdRecords()
    },
    handleCodePrdCurrentChange(val) {
      this.codePrdPageNo = val
      this.fetchCodePrdRecords()
    },
    unitTestStatusLabel(status) {
      const map = { 0: '待生成', 1: '生成中', 2: '成功', 3: '失败' }
      return map[Number(status)] || status || '-'
    },
    unitTestStatusType(status) {
      const map = { 0: 'info', 1: 'warning', 2: 'success', 3: 'danger' }
      return map[Number(status)] || 'info'
    },
    ensureUnitTestRepoSelected() {
      if (this.unitTestGitRepoId || !this.gitRepos.length) return
      const primary = this.gitRepos.find(r => r.isPrimary) || this.gitRepos[0]
      if (primary) {
        this.unitTestGitRepoId = primary.id
        this.unitTestBranch = primary.defaultBranch || primary.default_branch || 'master'
      }
    },
    onUnitTestRepoChange() {
      const repo = this.gitRepos.find(r => String(r.id) === String(this.unitTestGitRepoId))
      if (repo) {
        this.unitTestBranch = repo.defaultBranch || repo.default_branch || this.unitTestBranch || 'master'
      }
      this.unitTestCandidates = []
      this.unitTestSelectedPaths = []
      this.unitTestCommitSha = ''
      this.unitTestCommits = []
      this.loadUnitTestBranches()
    },
    onUnitTestBranchChange() {
      this.unitTestCommitSha = ''
      this.unitTestCommits = []
      this.unitTestCandidates = []
      this.loadUnitTestCommits()
    },
    loadUnitTestBranches() {
      const repo = this.gitRepos.find(r => String(r.id) === String(this.unitTestGitRepoId))
      const repoUrl = (repo && (repo.repoUrl || repo.repo_url)) || ''
      if (!repoUrl) return
      getProjectCodePrdBranches({ projectId: this.getProjectId(), repoUrl }).then(res => {
        const data = (res && res.data) || res || {}
        this.unitTestBranches = data.list || data || []
        if (!this.unitTestBranch && this.unitTestBranches.length) {
          this.unitTestBranch = this.unitTestBranches[0]
        }
      }).catch(() => {
        this.unitTestBranches = []
      })
    },
    loadUnitTestCommits() {
      this.ensureUnitTestRepoSelected()
      if (!this.unitTestBranch) return
      this.unitTestCommitsLoading = true
      getProjectUnitTestCommits({
        projectId: this.getProjectId(),
        gitRepoId: this.unitTestGitRepoId,
        branch: this.unitTestBranch,
        limit: 30
      }).then(res => {
        const data = (res && res.data) || res || {}
        this.unitTestCommits = data.list || []
      }).catch(() => {
        this.unitTestCommits = []
      }).finally(() => {
        this.unitTestCommitsLoading = false
      })
    },
    onUnitTestCandidateSelection(rows) {
      this.unitTestSelectedPaths = (rows || []).map(r => r.path).filter(Boolean)
    },
    detectUnitTestCandidates() {
      this.ensureUnitTestRepoSelected()
      if (!this.unitTestGitRepoId && !this.gitRepos.length) {
        this.$message.warning('请先添加代码仓库')
        return
      }
      if (!this.unitTestBranch) {
        this.$message.warning('请选择分支')
        return
      }
      this.unitTestDetecting = true
      detectProjectUnitTest({
        projectId: Number(this.getProjectId()),
        gitRepoId: this.unitTestGitRepoId,
        branch: this.unitTestBranch,
        framework: this.unitTestFramework,
        commitSha: this.unitTestCommitSha || undefined
      }).then(res => {
        const data = (res && res.data) || res || {}
        const prevFw = this.unitTestFramework
        this.unitTestLanguage = data.language || ''
        this.unitTestFramework = data.framework || this.unitTestFramework
        this.unitTestMaxFiles = data.maxFiles || 40
        this.unitTestCandidates = data.candidates || []
        this.unitTestSelectedPaths = []
        let tip = this.unitTestCommitSha
          ? '该提交变更候选 ' + this.unitTestCandidates.length + ' 个文件'
          : '扫描完成，共 ' + this.unitTestCandidates.length + ' 个候选文件'
        if (data.frameworkSwitched || (prevFw && data.framework && prevFw !== data.framework)) {
          tip += '；已按提交内容自动切换框架为 ' + data.framework
        }
        this.$message.success(tip)
      }).catch(err => {
        this.$message.error((err && err.message) || '扫描失败')
      }).finally(() => {
        this.unitTestDetecting = false
      })
    },
    startUnitTestProgress(recordId) {
      this.unitTestActiveRecordId = recordId || null
      this.unitTestProgressVisible = true
      this.unitTestProgressPercent = 10
      this.unitTestProgressStatus = null
      this.unitTestProgressTitle = '单元测试生成进度'
      this.unitTestProgressText = '任务已创建，等待后台开始生成'
    },
    syncUnitTestProgressFromList() {
      const active = this.unitTestActiveRecordId
        ? this.unitTestRecords.find(item => String(item.id) === String(this.unitTestActiveRecordId))
        : this.unitTestRecords.find(item => Number(item.status) === 1)
      if (!active) return
      this.unitTestActiveRecordId = active.id
      this.unitTestProgressVisible = true
      const status = Number(active.status)
      if (status === 0) {
        this.unitTestProgressStatus = null
        this.unitTestProgressPercent = Math.max(this.unitTestProgressPercent, 10)
        this.unitTestProgressText = '任务已创建，等待后台开始生成'
      } else if (status === 1) {
        this.pollUnitTestProgress(active.id)
      } else if (status === 2) {
        this.unitTestProgressPercent = 100
        this.unitTestProgressStatus = 'success'
        this.unitTestProgressText = '生成完成，可查看或下载 zip'
      } else if (status === 3) {
        this.unitTestProgressPercent = 100
        this.unitTestProgressStatus = 'exception'
        this.unitTestProgressText = '生成失败或已取消，请查看错误信息'
      }
    },
    pollUnitTestProgress(recordId) {
      getProjectUnitTestProgress({ recordId }).then(res => {
        const data = (res && res.data) || res || {}
        this.unitTestProgressVisible = true
        this.unitTestProgressPercent = Number(data.percent != null ? data.percent : this.unitTestProgressPercent)
        const p = data.progress || {}
        this.unitTestProgressText = p.message || ('进度 ' + (p.done || 0) + '/' + (p.total || 0))
        if (Number(data.status) === 2) {
          this.unitTestProgressPercent = 100
          this.unitTestProgressStatus = 'success'
        } else if (Number(data.status) === 3) {
          this.unitTestProgressPercent = 100
          this.unitTestProgressStatus = 'exception'
          this.unitTestProgressText = data.errorMessage || this.unitTestProgressText
        } else {
          this.unitTestProgressStatus = null
        }
      }).catch(() => {})
    },
    scheduleUnitTestRefresh() {
      if (this.unitTestRefreshTimer) {
        clearTimeout(this.unitTestRefreshTimer)
        this.unitTestRefreshTimer = null
      }
      const hasRunning = this.unitTestRecords.some(item => Number(item.status) === 0 || Number(item.status) === 1)
      const should = hasRunning || (this.unitTestProgressVisible && this.unitTestProgressPercent < 100)
      if (!should) return
      this.unitTestRefreshTimer = setTimeout(() => {
        this.fetchUnitTestRecords(true)
      }, 4000)
    },
    fetchUnitTestRecords(silent) {
      if (!silent) this.unitTestLoading = true
      getProjectUnitTestList({
        projectId: this.getProjectId(),
        pageNo: this.unitTestPageNo,
        pageSize: this.unitTestPageSize
      }).then(res => {
        const data = (res && res.data) || res || {}
        this.unitTestRecords = data.list || data.items || []
        this.unitTestTotal = data.total || data.totalCount || this.unitTestRecords.length
        this.syncUnitTestProgressFromList()
        this.scheduleUnitTestRefresh()
      }).catch(() => {
        this.unitTestRecords = []
        this.unitTestTotal = 0
      }).finally(() => {
        this.unitTestLoading = false
      })
    },
    generateUnitTest() {
      this.ensureUnitTestRepoSelected()
      if (!this.unitTestGitRepoId && !this.gitRepos.length) {
        this.$message.warning('请先添加代码仓库')
        return
      }
      if (!this.unitTestBranch) {
        this.$message.warning('请选择分支')
        return
      }
      this.unitTestGenerating = true
      generateProjectUnitTest({
        projectId: Number(this.getProjectId()),
        gitRepoId: this.unitTestGitRepoId,
        branch: this.unitTestBranch,
        framework: this.unitTestFramework,
        selectedPaths: this.unitTestSelectedPaths,
        promptAppend: this.unitTestPromptAppend,
        commitSha: this.unitTestCommitSha || undefined,
        autoRun: this.unitTestAutoRun
      }).then(res => {
        const data = (res && res.data) || {}
        this.$message.success(this.unitTestCommitSha ? '已按提交启动生成（完成后将自动跑测）' : '单元测试生成任务已启动')
        this.startUnitTestProgress(data.id || data.recordId)
        this.unitTestPageNo = 1
        this.fetchUnitTestRecords()
      }).catch(err => {
        this.unitTestProgressVisible = true
        this.unitTestProgressPercent = 100
        this.unitTestProgressStatus = 'exception'
        this.unitTestProgressText = (err && err.message) || '任务启动失败'
        this.fetchUnitTestRecords()
      }).finally(() => {
        this.unitTestGenerating = false
      })
    },
    cancelUnitTest() {
      if (!this.unitTestActiveRecordId) return
      cancelProjectUnitTest({ recordId: this.unitTestActiveRecordId }).then(() => {
        this.$message.success('已取消')
        this.fetchUnitTestRecords()
      }).catch(err => {
        this.$message.error((err && err.message) || '取消失败')
      })
    },
    unitTestRunStatusLabel(status) {
      const map = { passed: '通过', failed: '失败', error: '执行异常' }
      return map[status] || status || '-'
    },
    unitTestRunStatusType(status) {
      const map = { passed: 'success', failed: 'danger', error: 'warning' }
      return map[status] || 'info'
    },
    openUnitTestDetail(row) {
      const id = row && (row.id || row.recordId)
      if (!id) return
      this.unitTestDetailVisible = true
      this.unitTestDetailLoading = true
      this.unitTestPreviewPath = ''
      this.unitTestPreviewContent = ''
      this.unitTestRunResult = null
      this.unitTestSkippedList = []
      this.unitTestDetailWarning = ''
      this.unitTestHardError = ''
      getProjectUnitTestDetail({ recordId: id }).then(res => {
        this.unitTestDetail = (res && res.data) || res || {}
        this.unitTestDetailFiles = this.unitTestDetail.files || []
        this.unitTestRunResult = this.unitTestDetail.runResult || null
        this.unitTestSkippedList = this.unitTestDetail.skipped || []
        this.unitTestDetailWarning = this.unitTestDetail.warning || ''
        const hard = this.unitTestDetail.error_message || this.unitTestDetail.errorMessage || ''
        // 跑测已通过时，不把历史「部分失败」当主错误
        if (this.unitTestRunResult && this.unitTestRunResult.status === 'passed') {
          this.unitTestHardError = ''
          if (!this.unitTestDetailWarning && /跳过|Vue|部分/.test(hard)) {
            this.unitTestDetailWarning = hard
          } else if (hard && !/跳过|Vue|部分/.test(hard)) {
            this.unitTestHardError = hard
          }
        } else {
          this.unitTestHardError = hard
        }
        if (this.unitTestDetailFiles.length) {
          this.loadUnitTestFile(this.unitTestDetailFiles[0].path)
        }
      }).finally(() => {
        this.unitTestDetailLoading = false
      })
    },
    runUnitTest(row) {
      const id = row && (row.id || row.recordId)
      if (!id) return
      this.unitTestRunning = true
      runProjectUnitTest({ recordId: id, async: true }).then(() => {
        this.$message.success('跑测任务已启动，稍后在详情中查看结果')
        this.unitTestActiveRecordId = id
        this.unitTestProgressVisible = true
        this.unitTestProgressText = '正在执行单测…'
        this.scheduleUnitTestRefresh()
        setTimeout(() => {
          this.fetchUnitTestRecords(true)
          if (this.unitTestDetailVisible) {
            this.openUnitTestDetail({ id })
          }
        }, 2500)
      }).catch(err => {
        this.$message.error((err && err.message) || '跑测启动失败')
      }).finally(() => {
        this.unitTestRunning = false
      })
    },
    loadUnitTestFile(path) {
      const id = this.unitTestDetail.id || this.unitTestDetail.recordId
      if (!id || !path) return
      this.unitTestPreviewPath = path
      getProjectUnitTestFile({ recordId: id, path }).then(res => {
        const data = (res && res.data) || res || {}
        this.unitTestPreviewContent = data.content || ''
      }).catch(() => {
        this.unitTestPreviewContent = '读取失败'
      })
    },
    downloadUnitTestZip(row) {
      const id = row && (row.id || row.recordId)
      if (!id) return
      exportProjectUnitTestZip({ recordId: id }).then(blob => {
        const url = window.URL.createObjectURL(blob)
        const a = document.createElement('a')
        a.href = url
        a.download = 'unit-tests-' + id + '.zip'
        document.body.appendChild(a)
        a.click()
        document.body.removeChild(a)
        window.URL.revokeObjectURL(url)
      })
    },
    handleUnitTestSizeChange(val) {
      this.unitTestPageSize = val
      this.unitTestPageNo = 1
      this.fetchUnitTestRecords()
    },
    handleUnitTestCurrentChange(val) {
      this.unitTestPageNo = val
      this.fetchUnitTestRecords()
    },
    fetchData() {
      const projectId = this.getProjectId()
      getProjectMembers(projectId, {
        pageNo: this.memberPageNo,
        pageSize: this.memberPageSize
      }).then(res => {
        const data = (res && res.data) || res || []
        this.members = data.items || data.list || data.data || data || []
        this.memberTotal = data.total || data.totalCount || this.members.length
      }).catch(() => {
        this.members = []
        this.memberTotal = 0
      })
      getProjectEnvironments(projectId, {
        pageNo: this.environmentPageNo,
        pageSize: this.environmentPageSize
      }).then(res => {
        const data = (res && res.data) || res || []
        this.environments = data.items || data.list || data.data || data || []
        this.environmentTotal = data.total || data.totalCount || this.environments.length
      }).catch(() => {
        this.environments = []
        this.environmentTotal = 0
      })
    },
    openMemberDialog() {
      this.memberDialogVisible = true
      this.userOptions = []
      this.userPageNo = 1
      this.userHasMore = false
      this.$nextTick(() => {
        this.memberForm = getDefaultMemberForm()
        if (this.$refs.memberForm) {
          this.$refs.memberForm.clearValidate()
        }
      })
    },
    resetMemberForm() {
      this.memberForm = getDefaultMemberForm()
      this.memberSubmitting = false
      this.userOptions = []
      this.userPageNo = 1
      this.userHasMore = false
      this.$nextTick(() => {
        if (this.$refs.memberForm) {
          this.$refs.memberForm.resetFields()
        }
      })
    },
    loadMoreUsers() {
      if (this.userHasMore && !this.userLoading) {
        this.userPageNo++
        this.loadUserOptions()
      }
    },
    loadUserOptions() {
      this.userLoading = true
      getUserList({
        pageNo: this.userPageNo,
        pageSize: this.userPageSize,
        keyword: '',
        status: 1
      }).then(res => {
        const data = res && res.data ? res.data : res || {}
        const list = data.list || data.items || data.data || []
        this.userTotal = data.total || data.totalCount || 0
        if (this.userPageNo === 1) {
          this.userOptions = list
        } else {
          this.userOptions = [...this.userOptions, ...list]
        }
        this.userHasMore = this.userOptions.length < this.userTotal
      }).catch(() => {
        this.userOptions = []
        this.userHasMore = false
      }).finally(() => {
        this.userLoading = false
      })
    },
    submitMember() {
      this.$refs.memberForm.validate(valid => {
        if (!valid) {
          return
        }
        if (!this.memberForm.user_ids || this.memberForm.user_ids.length === 0) {
          this.$message.error('请选择用户')
          return
        }
        this.memberSubmitting = true
        createProjectMember({
          project_id: this.getProjectId(),
          user_ids: this.memberForm.user_ids
        }).then(res => {
          const message = (res && res.message) || ''
          if (res && res.code === 20000) {
            this.$message.success(message || '成员新增成功')
            this.memberDialogVisible = false
            this.memberPageNo = 1
            this.fetchData()
            return
          }
          this.$message.error(message || '成员新增失败')
        }).finally(() => {
          this.memberSubmitting = false
        })
      })
    },
    openEnvironmentDialog(row) {
      this.environmentDialogMode = row && row.id ? 'edit' : 'create'
      this.environmentDialogVisible = true
      this.$nextTick(() => {
        if (row && row.id) {
          const variables = row.variables && typeof row.variables === 'object' ? { ...row.variables } : {}
          const db = variables.dbConnection || variables.db_connection || variables.database || {}
          const rest = { ...variables }
          delete rest.dbConnection
          delete rest.db_connection
          delete rest.database
          this.environmentForm = {
            id: row.id,
            name: row.name || '',
            variablesText: JSON.stringify(rest || {}, null, 2),
            dbHost: db.host || '',
            dbPort: db.port ? Number(db.port) : 5432,
            dbName: db.database || db.database_name || db.databaseName || '',
            dbUser: db.user || db.username || '',
            dbPassword: '',
            existingDbPassword: db.password || ''
          }
        } else {
          this.environmentForm = getDefaultEnvironmentForm()
        }
        if (this.$refs.environmentForm) {
          this.$refs.environmentForm.clearValidate()
        }
      })
    },
    resetEnvironmentForm() {
      this.environmentForm = getDefaultEnvironmentForm()
      this.environmentDialogMode = 'create'
      this.environmentSubmitting = false
      this.$nextTick(() => {
        if (this.$refs.environmentForm) {
          this.$refs.environmentForm.resetFields()
        }
      })
    },
    envDbConfig(row) {
      const variables = (row && row.variables) || {}
      if (!variables || typeof variables !== 'object') return null
      return variables.dbConnection || variables.db_connection || variables.database || null
    },
    envDbSummary(row) {
      const db = this.envDbConfig(row)
      if (!db || !db.host) return ''
      const database = db.database || db.database_name || db.databaseName || ''
      return `${db.host}:${db.port || '-'} / ${database || '-'}`
    },
    envVariablesWithoutDb(row) {
      const variables = (row && row.variables && typeof row.variables === 'object')
        ? { ...row.variables }
        : {}
      delete variables.dbConnection
      delete variables.db_connection
      delete variables.database
      return variables
    },
    buildEnvironmentVariables() {
      let variables = {}
      try {
        variables = JSON.parse(this.environmentForm.variablesText || '{}')
      } catch (e) {
        throw new Error('变量JSON格式不正确')
      }
      if (!variables || typeof variables !== 'object' || Array.isArray(variables)) {
        throw new Error('变量JSON须为对象')
      }
      const host = (this.environmentForm.dbHost || '').trim()
      const dbName = (this.environmentForm.dbName || '').trim()
      const dbUser = (this.environmentForm.dbUser || '').trim()
      const passwordInput = this.environmentForm.dbPassword
      const password = passwordInput !== '' && passwordInput != null
        ? passwordInput
        : (this.environmentForm.existingDbPassword || '')
      if (host || dbName || dbUser || passwordInput || this.environmentForm.existingDbPassword) {
        if (!host || !this.environmentForm.dbPort || !dbName || !dbUser) {
          throw new Error('请完整填写数据库主机、端口、库名、用户名')
        }
        if (!password) {
          throw new Error('请填写数据库密码')
        }
        variables.dbConnection = {
          host,
          port: Number(this.environmentForm.dbPort),
          database: dbName,
          user: dbUser,
          password
        }
      } else {
        delete variables.dbConnection
        delete variables.db_connection
        delete variables.database
      }
      return variables
    },
    submitEnvironment() {
      this.$refs.environmentForm.validate(valid => {
        if (!valid) {
          return
        }
        let variables
        try {
          variables = this.buildEnvironmentVariables()
        } catch (e) {
          this.$message.error(e.message || '环境配置不正确')
          return
        }
        this.environmentSubmitting = true
        const isEdit = this.environmentDialogMode === 'edit' && this.environmentForm.id
        const req = isEdit
          ? updateEnvironment({
            environmentId: this.environmentForm.id,
            name: this.environmentForm.name,
            variables
          })
          : createEnvironment({
            project_id: this.getProjectId(),
            name: this.environmentForm.name,
            variables
          })
        req.then(res => {
          const message = (res && res.message) || ''
          if (res && res.code === 20000) {
            this.$message.success(message || (isEdit ? '环境更新成功' : '环境新增成功'))
            this.environmentDialogVisible = false
            this.environmentPageNo = 1
            this.fetchData()
            return
          }
          this.$message.error(message || (isEdit ? '环境更新失败' : '环境新增失败'))
        }).finally(() => {
          this.environmentSubmitting = false
        })
      })
    },
    handleEnvironmentDelete(row) {
      if (!row || !row.id) return
      this.$confirm(`确认删除环境「${row.name}」？`, '提示', { type: 'warning' }).then(() => {
        return deleteEnvironment({ environmentId: row.id })
      }).then(res => {
        if (res && res.code === 20000) {
          this.$message.success('环境已删除')
          this.fetchData()
          return
        }
        this.$message.error((res && res.message) || '删除失败')
      }).catch(() => {})
    },
    handleMemberSizeChange(val) {
      this.memberPageSize = val
      this.memberPageNo = 1
      this.fetchData()
    },
    handleMemberCurrentChange(val) {
      this.memberPageNo = val
      this.fetchData()
    },
    handleEnvironmentSizeChange(val) {
      this.environmentPageSize = val
      this.environmentPageNo = 1
      this.fetchData()
    },
    handleEnvironmentCurrentChange(val) {
      this.environmentPageNo = val
      this.fetchData()
    }
  },
  created() {
    const tab = this.$route.query.tab
    if (tab && ['members', 'environments', 'hooks', 'codePrd'].includes(String(tab))) {
      this.activeTab = String(tab)
    }
    this.fetchData()
    this.fetchHooks()
    this.fetchCodePrdConfig()
    this.fetchCodePrdRecords()
    this.fetchUnitTestRecords()
  },
  beforeDestroy() {
    if (this.codePrdRefreshTimer) {
      clearTimeout(this.codePrdRefreshTimer)
      this.codePrdRefreshTimer = null
    }
    if (this.unitTestRefreshTimer) {
      clearTimeout(this.unitTestRefreshTimer)
      this.unitTestRefreshTimer = null
    }
  }
}
</script>

<style scoped>
.page-wrap {
  padding: 20px;
}

.toolbar-wrap {
  margin-bottom: 16px;
  text-align: right;
}

.hook-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.hook-toolbar-left {
  text-align: left;
}

.code-prd-config {
  padding: 14px 16px 6px;
  margin-bottom: 16px;
  background: #f8fafc;
  border: 1px solid #ebeef5;
  border-radius: 4px;
}

.code-prd-form {
  max-width: 760px;
}

.code-prd-prompt-wrap {
  margin-bottom: 12px;
}

.code-prd-progress-wrap {
  margin-bottom: 12px;
  padding: 10px 12px;
  background: #f8fafc;
  border: 1px solid #ebeef5;
  border-radius: 4px;
}

.code-prd-progress-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 8px;
  color: #303133;
  font-size: 13px;
}

.code-prd-progress-status {
  color: #606266;
  text-align: right;
}

.code-prd-markdown {
  max-height: 560px;
  overflow: auto;
  margin: 0;
  padding: 14px;
  background: #f8fafc;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  color: #303133;
  font-family: Consolas, Monaco, monospace;
  font-size: 12px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}

.code-prd-error {
  margin-bottom: 10px;
  color: #f56c6c;
}

.unit-test-detail-layout {
  display: flex;
  gap: 12px;
  min-height: 360px;
}

.unit-test-file-list {
  width: 280px;
  border: 1px solid #ebeef5;
  overflow: auto;
  max-height: 480px;
}

.unit-test-file-item {
  padding: 8px 10px;
  font-size: 12px;
  color: #606266;
  cursor: pointer;
  border-bottom: 1px solid #f2f3f5;
  word-break: break-all;
}

.unit-test-file-item:hover,
.unit-test-file-item.active {
  background: #ecf5ff;
  color: #409eff;
}

.unit-test-empty {
  padding: 12px;
  color: #909399;
  font-size: 12px;
}

.unit-test-preview {
  flex: 1;
  margin: 0;
  max-height: 480px;
  overflow: auto;
  padding: 12px;
  background: #f8fafc;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  font-family: Consolas, Monaco, monospace;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}

.unit-test-run-box {
  margin-bottom: 12px;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  background: #fafafa;
}

.unit-test-run-head {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 10px;
  font-size: 12px;
  color: #606266;
  flex-wrap: wrap;
}

.unit-test-run-cmd {
  color: #909399;
  word-break: break-all;
}

.unit-test-run-log {
  margin: 0;
  max-height: 220px;
  overflow: auto;
  padding: 10px 12px;
  border-top: 1px solid #ebeef5;
  background: #111827;
  color: #e5e7eb;
  font-family: Consolas, Monaco, monospace;
  font-size: 12px;
  line-height: 1.5;
  white-space: pre-wrap;
  word-break: break-word;
}
</style>
