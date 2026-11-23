# encoding: UTF-8
from .baseCrudController import BaseCrudController
from app.api.service.projectUnitTestService import ProjectUnitTestService


class ProjectUnitTestController(BaseCrudController):
    def detect(self):
        ProjectUnitTestService.ensure_tables(self.session)
        project_id = self._get(self.req_data, 'projectId', 'project_id')
        if not project_id:
            return {}, 'projectId 为必传参数'
        return ProjectUnitTestService.detect(
            self.session,
            project_id,
            git_repo_id=self._get(self.req_data, 'gitRepoId', 'git_repo_id'),
            repo_url=self._get(self.req_data, 'repoUrl', 'repo_url'),
            branch=self._get(self.req_data, 'branch'),
            framework=self._get(self.req_data, 'framework'),
            commit_sha=self._get(self.req_data, 'commitSha', 'commit_sha'),
        )

    def commits(self):
        ProjectUnitTestService.ensure_tables(self.session)
        project_id = self._get(self.req_data, 'projectId', 'project_id')
        if not project_id:
            return {}, 'projectId 为必传参数'
        return ProjectUnitTestService.list_commits(
            self.session,
            project_id,
            git_repo_id=self._get(self.req_data, 'gitRepoId', 'git_repo_id'),
            repo_url=self._get(self.req_data, 'repoUrl', 'repo_url'),
            branch=self._get(self.req_data, 'branch'),
            limit=self._get(self.req_data, 'limit', default=30),
        )

    def generate(self):
        ProjectUnitTestService.ensure_tables(self.session)
        project_id = self._get(self.req_data, 'projectId', 'project_id')
        if not project_id:
            return 0, 'projectId 为必传参数'
        created_by = self._get(self.req_data, 'createdBy', 'created_by')
        if created_by in (None, ''):
            try:
                from flask import g
                created_by = getattr(g, 'current_user_id', None)
            except Exception:
                created_by = None
        selected = self._get(self.req_data, 'selectedPaths', 'selected_paths', default=[])
        return ProjectUnitTestService.create_and_start(self.session, {
            'project_id': project_id,
            'git_repo_id': self._get(self.req_data, 'gitRepoId', 'git_repo_id'),
            'repo_url': self._get(self.req_data, 'repoUrl', 'repo_url'),
            'branch': self._get(self.req_data, 'branch'),
            'framework': self._get(self.req_data, 'framework'),
            'selected_paths': selected,
            'prompt_append': self._get(self.req_data, 'promptAppend', 'prompt_append', default=''),
            'created_by': created_by,
            'commit_sha': self._get(self.req_data, 'commitSha', 'commit_sha'),
            'auto_run': self._get(self.req_data, 'autoRun', 'auto_run', default=True),
        })

    def record_list(self):
        ProjectUnitTestService.ensure_tables(self.session)
        project_id = self._get(self.req_data, 'projectId', 'project_id')
        if not project_id:
            return {'list': [], 'total': 0}, 'projectId 为必传参数'
        items, total = ProjectUnitTestService.list_records(
            self.session,
            project_id,
            self._get(self.req_data, 'pageNo', 'page', default=1),
            self._get(self.req_data, 'pageSize', 'size', default=10),
        )
        return {'list': self.serialize_list(items), 'total': total}, ''

    def record_detail(self):
        ProjectUnitTestService.ensure_tables(self.session)
        record_id = self._get(self.req_data, 'recordId', 'id')
        if not record_id:
            return {}, 'recordId 为必传参数'
        item = ProjectUnitTestService.get_by_id(self.session, record_id)
        if not item:
            return {}, '未查询到对应记录'
        data = self.serialize(item)
        meta = data.get('artifact_meta') or data.get('artifactMeta') or {}
        if isinstance(meta, str):
            try:
                import json
                meta = json.loads(meta)
            except Exception:
                meta = {}
        data['files'] = (meta or {}).get('files') or []
        data['progress'] = (meta or {}).get('progress') or {}
        data['runResult'] = (meta or {}).get('runResult') or {}
        data['skipped'] = (meta or {}).get('skipped') or []
        data['warning'] = (meta or {}).get('warning') or ''
        data['commitSha'] = data.get('commit_sha') or data.get('commitSha') or (meta or {}).get('commitSha') or ''
        # 跑测已通过时，不把跳过说明当成硬错误展示给前端主错误位
        run = data.get('runResult') or {}
        if run.get('status') == 'passed' and not (data.get('error_message') or data.get('errorMessage')):
            data['error_message'] = ''
            data['errorMessage'] = ''
        return data, ''

    def progress(self):
        ProjectUnitTestService.ensure_tables(self.session)
        record_id = self._get(self.req_data, 'recordId', 'id')
        if not record_id:
            return {}, 'recordId 为必传参数'
        return ProjectUnitTestService.progress(self.session, record_id)

    def read_file(self):
        ProjectUnitTestService.ensure_tables(self.session)
        record_id = self._get(self.req_data, 'recordId', 'id')
        rel_path = self._get(self.req_data, 'path', 'filePath', 'file_path')
        if not record_id:
            return {}, 'recordId 为必传参数'
        if not rel_path:
            return {}, 'path 为必传参数'
        return ProjectUnitTestService.read_file(self.session, record_id, rel_path)

    def export_zip(self):
        ProjectUnitTestService.ensure_tables(self.session)
        record_id = self._get(self.req_data, 'recordId', 'id')
        if not record_id:
            return None, '', 'recordId 为必传参数'
        return ProjectUnitTestService.build_zip(self.session, record_id)

    def cancel(self):
        ProjectUnitTestService.ensure_tables(self.session)
        record_id = self._get(self.req_data, 'recordId', 'id')
        if not record_id:
            return 0, 'recordId 为必传参数'
        return ProjectUnitTestService.cancel(self.session, record_id)

    def run_tests(self):
        ProjectUnitTestService.ensure_tables(self.session)
        record_id = self._get(self.req_data, 'recordId', 'id')
        if not record_id:
            return {}, 'recordId 为必传参数'
        async_mode = self._get(self.req_data, 'async', 'asyncMode', default=True)
        async_mode = str(async_mode).lower() in ('1', 'true', 'yes', 'y')
        if async_mode:
            item = ProjectUnitTestService.get_by_id(self.session, record_id)
            if not item:
                return {}, '未查询到生成记录'
            ProjectUnitTestService.start_run_tests(record_id)
            return {'id': int(record_id), 'message': '单测执行任务已启动'}, ''
        return ProjectUnitTestService.run_tests(self.session, record_id)
