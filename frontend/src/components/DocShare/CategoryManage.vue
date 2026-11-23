<template>
  <div class="page-wrap">
    <page-section title="分类管理">
      <template slot="extra">
        <el-button type="primary" size="small" @click="openEdit()">新增分类</el-button>
        <el-button size="small" @click="fetchList">刷新</el-button>
      </template>

      <el-table v-loading="loading" :data="rows" border>
        <el-table-column prop="id" label="ID" width="70" />
        <el-table-column prop="name" label="名称" min-width="140" />
        <el-table-column prop="code" label="编码" min-width="120" />
        <el-table-column prop="sort" label="排序" width="80" />
        <el-table-column label="状态" width="90">
          <template slot-scope="scope">
            <el-tag :type="scope.row.status===1 ? 'success' : 'info'" size="mini">
              {{ scope.row.status===1 ? '启用' : '禁用' }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="操作" width="180">
          <template slot-scope="scope">
            <el-button type="text" @click="openEdit(scope.row)">编辑</el-button>
            <el-button type="text" style="color:#f56c6c;" @click="onDelete(scope.row)">删除</el-button>
          </template>
        </el-table-column>
      </el-table>
    </page-section>

    <el-dialog :title="form.id ? '编辑分类' : '新增分类'" :visible.sync="dialogVisible" width="480px">
      <el-form label-width="80px" size="small">
        <el-form-item label="名称" required>
          <el-input v-model="form.name" maxlength="64" />
        </el-form-item>
        <el-form-item label="编码" required>
          <el-input v-model="form.code" maxlength="64" />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="form.sort" :min="0" :max="9999" />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="form.status" :active-value="1" :inactive-value="0" />
        </el-form-item>
      </el-form>
      <span slot="footer">
        <el-button size="small" @click="dialogVisible=false">取消</el-button>
        <el-button type="primary" size="small" :loading="saving" @click="onSave">保存</el-button>
      </span>
    </el-dialog>
  </div>
</template>

<script>
import PageSection from '@/components/TestPlatform/common/PageSection'
import {
  getDocShareCategories,
  createDocShareCategory,
  updateDocShareCategory,
  deleteDocShareCategory
} from '@/api/docShareApi'

export default {
  name: 'DocShareCategoryManage',
  components: { PageSection },
  data () {
    return {
      loading: false,
      saving: false,
      rows: [],
      dialogVisible: false,
      form: { id: null, name: '', code: '', sort: 0, status: 1 }
    }
  },
  created () { this.fetchList() },
  methods: {
    dataOf (res) { return (res && res.data) || res || {} },
    fetchList () {
      this.loading = true
      getDocShareCategories({ include_disabled: 1 }).then(res => {
        const d = this.dataOf(res)
        this.rows = Array.isArray(d) ? d : (d.items || [])
      }).finally(() => { this.loading = false })
    },
    openEdit (row) {
      if (row) {
        this.form = {
          id: row.id,
          name: row.name,
          code: row.code,
          sort: row.sort || 0,
          status: row.status
        }
      } else {
        this.form = { id: null, name: '', code: '', sort: 0, status: 1 }
      }
      this.dialogVisible = true
    },
    onSave () {
      if (!this.form.name || !this.form.code) {
        this.$message.warning('请填写名称和编码')
        return
      }
      this.saving = true
      const payload = {
        name: this.form.name,
        code: this.form.code,
        sort: this.form.sort,
        status: this.form.status
      }
      const req = this.form.id
        ? updateDocShareCategory(this.form.id, payload)
        : createDocShareCategory(payload)
      req.then(() => {
        this.$message.success('已保存')
        this.dialogVisible = false
        this.fetchList()
      }).finally(() => { this.saving = false })
    },
    onDelete (row) {
      this.$confirm('确认删除分类「' + row.name + '」？', '提示', { type: 'warning' }).then(() => {
        return deleteDocShareCategory(row.id)
      }).then(() => {
        this.$message.success('已删除')
        this.fetchList()
      }).catch(() => {})
    }
  }
}
</script>
