# encoding: UTF-8
"""根据项目已配置 Git 仓库生成可下载的单元测试源码。"""
from __future__ import unicode_literals

import json
import os
import re
import shutil
import subprocess
import threading
import time
import zipfile
from concurrent.futures import ThreadPoolExecutor, as_completed
from io import BytesIO
from pathlib import Path

from logger import logger
from common.sqlSession import SqlSession
from app.api.dao.projectUnitTestDao import ProjectUnitTestDao
from app.api.model.projectUnitTestModel import ProjectUnitTestRecord
from app.api.model.projectCodePrdModel import ProjectGitRepo
from app.api.service.projectCodePrdService import ProjectCodePrdService
from app.api.service.aiService import AIService


_CANCELLED_IDS = set()
_CANCEL_LOCK = threading.Lock()
_PROGRESS_LOCK = threading.Lock()

MAX_CANDIDATE_FILES = 40
MAX_FILE_CHARS = 8000
MAX_WORKERS = 3
FRAMEWORKS = ('pytest', 'junit5', 'jest')

IGNORE_DIRS = {
    '.git', 'node_modules', 'dist', 'build', '__pycache__', '.venv', 'venv',
    'target', '.idea', '.vscode', 'coverage', '.next', '.nuxt', 'vendor',
    'out', 'bin', 'obj', '.tox', '.mypy_cache', '.pytest_cache',
}

TEST_DIR_MARKERS = ('__tests__', 'src/test', 'tests/', 'test/', 'spec/')
LANG_EXTS = {
    'python': {'.py'},
    'java': {'.java'},
    'javascript': {'.js', '.jsx', '.mjs', '.cjs'},
    'typescript': {'.ts', '.tsx', '.vue'},
}

# 按提交推断框架时用的扩展名优先级
COMMIT_EXT_FRAMEWORK = {
    '.py': 'pytest',
    '.java': 'junit5',
    '.ts': 'jest',
    '.tsx': 'jest',
    '.vue': 'jest',
    '.js': 'jest',
    '.jsx': 'jest',
    '.mjs': 'jest',
    '.cjs': 'jest',
}


class ProjectUnitTestService(object):

    @staticmethod
    def ensure_tables(session):
        # SqlSession.execute 内部会再包 text()，这里必须传裸 SQL 字符串
        stmts = [
            """
            CREATE TABLE IF NOT EXISTS public.project_unit_test_record (
                id BIGSERIAL PRIMARY KEY,
                project_id BIGINT NOT NULL,
                git_repo_id BIGINT,
                repo_url VARCHAR(512) NOT NULL,
                branch VARCHAR(128) NOT NULL,
                commit_sha VARCHAR(64),
                framework VARCHAR(32) NOT NULL DEFAULT 'pytest',
                status SMALLINT NOT NULL DEFAULT 0,
                selected_paths JSONB NOT NULL DEFAULT '[]'::jsonb,
                summary TEXT,
                artifact_meta JSONB NOT NULL DEFAULT '{}'::jsonb,
                error_message TEXT,
                created_by BIGINT,
                is_delete INTEGER NOT NULL DEFAULT 0,
                created_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE INDEX IF NOT EXISTS idx_project_unit_test_record_project
            ON public.project_unit_test_record(project_id, created_time DESC)
            WHERE is_delete = 0
            """,
            """
            ALTER TABLE public.project_unit_test_record
            ADD COLUMN IF NOT EXISTS commit_sha VARCHAR(64)
            """,
        ]
        for sql in stmts:
            try:
                session.execute(sql)
                session.commit()
            except Exception as e:
                logger.warning('ensure project_unit_test_record failed: %s', e)
                try:
                    session.rollback()
                except Exception:
                    pass

    @staticmethod
    def create(session, add_info):
        return ProjectUnitTestDao.create(session, ProjectUnitTestRecord, add_info)

    @staticmethod
    def update_by_id(session, obj_id, update_info):
        return ProjectUnitTestDao.update_by_id(session, ProjectUnitTestRecord, obj_id, update_info)

    @staticmethod
    def get_by_id(session, obj_id):
        return ProjectUnitTestDao.get_by_id(session, ProjectUnitTestRecord, obj_id)

    @staticmethod
    def list_records(session, project_id, page_no=1, page_size=10):
        return ProjectUnitTestDao.list_by_filters(
            session,
            ProjectUnitTestRecord,
            [ProjectUnitTestRecord.project_id == int(project_id)],
            int(page_no),
            int(page_size),
            ProjectUnitTestRecord.created_time,
        )

    @staticmethod
    def artifact_root(project_id, record_id):
        root = Path(__file__).resolve().parents[3] / 'downloads-unit-tests' / str(project_id) / str(record_id)
        root.mkdir(parents=True, exist_ok=True)
        return root

    @staticmethod
    def _mark_cancelled(record_id):
        with _CANCEL_LOCK:
            _CANCELLED_IDS.add(int(record_id))

    @staticmethod
    def _clear_cancelled(record_id):
        with _CANCEL_LOCK:
            _CANCELLED_IDS.discard(int(record_id))

    @staticmethod
    def _is_cancelled(record_id):
        with _CANCEL_LOCK:
            return int(record_id) in _CANCELLED_IDS

    @staticmethod
    def cancel(session, record_id):
        record = ProjectUnitTestService.get_by_id(session, record_id)
        if not record:
            return 0, '未查询到生成记录'
        if int(record.status or 0) not in (0, 1):
            return 0, '当前状态不可取消'
        ProjectUnitTestService._mark_cancelled(record_id)
        ProjectUnitTestService.update_by_id(session, record_id, {
            'status': 3,
            'error_message': '用户取消生成',
        })
        return int(record_id), ''

    @staticmethod
    def _resolve_repo(session, project_id, git_repo_id=None, repo_url=None, branch=None):
        repo_obj = None
        if git_repo_id not in (None, ''):
            repo_obj = session.query(ProjectGitRepo).filter(
                ProjectGitRepo.id == int(git_repo_id),
                ProjectGitRepo.project_id == int(project_id),
                ProjectGitRepo.is_delete == 0,
            ).first()
        if not repo_obj and not repo_url:
            repos = ProjectCodePrdService.list_git_repos(session, project_id, enabled_only=True)
            primary = None
            for item in repos:
                if getattr(item, 'is_primary', 0):
                    primary = item
                    break
            repo_obj = primary or (repos[0] if repos else None)
        if repo_obj:
            repo_url = repo_url or repo_obj.repo_url
            branch = branch or repo_obj.default_branch or 'master'
            git_repo_id = repo_obj.id
        if not repo_url:
            config = ProjectCodePrdService.get_config_by_project(session, project_id)
            if config:
                repo_url = config.repo_url
                branch = branch or config.default_branch or 'master'
        branch = branch or 'master'
        return git_repo_id, repo_url, branch

    @staticmethod
    def _sync_work_dir(session, project_id, repo_url, branch, repo_label='', commit_sha=None):
        if not ProjectCodePrdService._is_safe_git_url(repo_url):
            return None, 'Git仓库地址格式不正确'
        repo_dir = ProjectCodePrdService._get_repo_work_dir(session, project_id, branch, repo_label=repo_label)
        err = ProjectCodePrdService._sync_repo(repo_url, branch, repo_dir)
        if err:
            return None, err
        commit_sha = ProjectUnitTestService._normalize_commit(commit_sha)
        if commit_sha:
            err = ProjectUnitTestService._checkout_commit(repo_dir, commit_sha)
            if err:
                return None, err
        return Path(repo_dir), ''

    @staticmethod
    def _normalize_commit(commit_sha):
        sha = (commit_sha or '').strip().lower()
        if not sha:
            return ''
        if not re.match(r'^[0-9a-f]{7,40}$', sha):
            return ''
        return sha

    @staticmethod
    def _run_git_text(cmd, cwd, timeout=60):
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(cwd) if cwd else None,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=timeout,
                shell=False,
            )
            return proc.returncode, proc.stdout or '', proc.stderr or ''
        except Exception as e:
            return 1, '', str(e)

    @staticmethod
    def _checkout_commit(repo_dir, commit_sha):
        # fetch enough history for shallow clones
        code, out, err = ProjectUnitTestService._run_git_text(
            ['git', 'fetch', '--depth', '50', 'origin', commit_sha], repo_dir, timeout=300
        )
        if code != 0:
            # fallback: deepen branch then try checkout
            ProjectUnitTestService._run_git_text(
                ['git', 'fetch', '--deepen', '50', 'origin'], repo_dir, timeout=300
            )
        code, out, err = ProjectUnitTestService._run_git_text(
            ['git', 'checkout', '--force', commit_sha], repo_dir, timeout=120
        )
        if code != 0:
            return '切换到提交失败: %s' % ((err or out or '')[:300])
        return ''

    @staticmethod
    def list_commits(session, project_id, git_repo_id=None, repo_url=None, branch=None, limit=30):
        ProjectUnitTestService.ensure_tables(session)
        git_repo_id, repo_url, branch = ProjectUnitTestService._resolve_repo(
            session, project_id, git_repo_id, repo_url, branch
        )
        if not repo_url:
            return {}, '请先配置 Git 仓库地址'
        label = 'repo-%s' % git_repo_id if git_repo_id else ''
        repo_dir, err = ProjectUnitTestService._sync_work_dir(
            session, project_id, repo_url, branch, repo_label=label
        )
        if err:
            return {}, err
        limit = max(1, min(int(limit or 30), 100))
        # 浅克隆默认 depth=1，需要加深才能列出多提交
        ProjectUnitTestService._run_git_text(
            ['git', 'fetch', '--deepen', str(max(limit, 30)), 'origin'],
            repo_dir,
            timeout=300,
        )
        code, out, err_out = ProjectUnitTestService._run_git_text(
            [
                'git', 'log', 'origin/%s' % branch, '-n', str(limit),
                '--pretty=format:%H%x09%h%x09%an%x09%ad%x09%s', '--date=iso',
            ],
            repo_dir,
            timeout=60,
        )
        if code != 0:
            code, out, err_out = ProjectUnitTestService._run_git_text(
                ['git', 'log', '-n', str(limit), '--pretty=format:%H%x09%h%x09%an%x09%ad%x09%s', '--date=iso'],
                repo_dir,
                timeout=60,
            )
        if code != 0:
            return {}, '获取提交列表失败: %s' % ((err_out or out or '')[:300])
        commits = []
        for line in (out or '').splitlines():
            parts = line.split('\t')
            if len(parts) < 5:
                continue
            commits.append({
                'sha': parts[0],
                'shortSha': parts[1],
                'author': parts[2],
                'date': parts[3],
                'message': '\t'.join(parts[4:]),
            })
        return {
            'projectId': int(project_id),
            'gitRepoId': int(git_repo_id) if git_repo_id not in (None, '') else None,
            'repoUrl': repo_url,
            'branch': branch,
            'list': commits,
        }, ''

    @staticmethod
    def list_commit_changed_files(repo_dir, commit_sha, framework=None, language=None, auto_switch=True):
        commit_sha = ProjectUnitTestService._normalize_commit(commit_sha)
        raw_paths, err = ProjectUnitTestService._list_commit_raw_paths(repo_dir, commit_sha)
        if err:
            return [], err, framework
        inferred = ProjectUnitTestService._infer_framework_from_paths(raw_paths)
        framework = (framework or '').strip().lower()
        if auto_switch and inferred and framework and framework != inferred:
            # 用户选了与提交不匹配的框架时，自动切到提交语言对应框架
            framework = inferred
        elif not framework:
            framework = inferred or 'pytest'
        exts = ProjectUnitTestService._exts_for_framework(framework, language)
        scored = []
        skipped = []
        for rel_path in raw_paths:
            if ProjectUnitTestService._is_test_path(rel_path):
                continue
            ext = os.path.splitext(rel_path)[1].lower()
            if ext not in exts:
                skipped.append(rel_path)
                continue
            abs_path = Path(repo_dir) / rel_path
            if not abs_path.is_file():
                continue
            try:
                text = abs_path.read_text(encoding='utf-8', errors='ignore')[:MAX_FILE_CHARS]
            except Exception:
                text = ''
            score = ProjectUnitTestService._score_source_file(rel_path, text)
            if score < 0:
                continue
            scored.append({
                'path': rel_path,
                'score': score + 20,  # prefer commit-changed files
                'chars': len(text or ''),
                'head': (text or '')[:240],
                'fromCommit': True,
            })
        scored.sort(key=lambda x: (-x['score'], x['path']))
        if not scored:
            sample = '、'.join(raw_paths[:6]) or '无'
            hint = inferred or '未知'
            return [], (
                '该提交无匹配框架「%s」的源码变更。提交改动文件：%s。建议框架：%s'
                % (framework, sample, hint)
            ), framework
        return scored[:MAX_CANDIDATE_FILES], '', framework

    @staticmethod
    def _commit_message(repo_dir, commit_sha):
        code, out, _ = ProjectUnitTestService._run_git_text(
            ['git', 'log', '-1', '--pretty=%s', commit_sha], repo_dir, timeout=30
        )
        return (out or '').strip() if code == 0 else ''

    @staticmethod
    def _commit_diff_snippet(repo_dir, commit_sha, rel_path, max_chars=3500):
        code, out, _ = ProjectUnitTestService._run_git_text(
            ['git', 'show', '--unified=3', '--format=', commit_sha, '--', rel_path],
            repo_dir,
            timeout=60,
        )
        if code != 0:
            return ''
        return (out or '')[:max_chars]

    @staticmethod
    def _is_test_path(rel_path):
        p = (rel_path or '').replace('\\', '/').lower()
        name = os.path.basename(p)
        if any(m in p for m in TEST_DIR_MARKERS):
            return True
        if name.startswith('test_') or name.endswith('_test.py'):
            return True
        if name.endswith('test.java') or name.endswith('tests.java'):
            return True
        if '.test.' in name or '.spec.' in name:
            return True
        return False

    @staticmethod
    def _score_source_file(rel_path, text):
        score = 0
        base = os.path.basename(rel_path)
        if base.startswith('.') or base in ('setup.py', 'manage.py'):
            return -1
        # Prefer files with definitions / exports
        patterns = [
            r'\bdef\s+\w+', r'\bclass\s+\w+', r'\bpublic\s+(?:static\s+)?(?:class|interface|enum)\b',
            r'\bexport\s+(?:default\s+)?(?:function|class|const|async)\b',
            r'\bfunction\s+\w+', r'\bexport\s+\{',
        ]
        for pat in patterns:
            if re.search(pat, text or ''):
                score += 3
        # Prefer shallower paths
        depth = rel_path.count('/')
        score += max(0, 6 - depth)
        score += min(len(text or '') // 400, 5)
        return score

    @staticmethod
    def _vue_skip_reason(rel_path, source_code):
        """Vue SFC 无导出符号时无法直接单测，应跳过而非记为失败。"""
        path = (rel_path or '').replace('\\', '/')
        if not path.lower().endswith('.vue'):
            return ''
        text = source_code or ''
        # script setup 内部函数默认不导出
        has_export = bool(re.search(
            r'\bexport\s+(?:default\s+)?(?:function|class|const|let|async|\{)',
            text,
        ))
        if has_export:
            return ''
        if re.search(r'<script\b[^>]*\bsetup\b', text, flags=re.I):
            return 'Vue SFC（script setup）无导出符号，跳过组件挂载单测；请覆盖同提交中的 util/.ts'
        # 普通 vue 也无 export 时同样跳过
        if '<script' in text.lower() and not has_export:
            return 'Vue SFC 无可导入的导出符号，已跳过'
        return 'Vue SFC 无可测导出逻辑，已跳过'

    @staticmethod
    def _is_untestable_model_reply(err_or_raw):
        text = (err_or_raw or '').lower()
        keys = (
            'not exported', 'internal, not exported', 'can\'t import', 'cannot import',
            '无法导入', '未导出', '不能直接', 'no json object', '不是合法 json',
            'json 根节点必须是数组', '未解析到任何测试文件',
        )
        return any(k in text for k in keys)

    @staticmethod
    def _detect_language(repo_dir):
        counts = {'python': 0, 'java': 0, 'javascript': 0, 'typescript': 0}
        markers = {
            'python': 0,
            'java': 0,
            'javascript': 0,
            'typescript': 0,
        }
        for root, dirs, files in os.walk(repo_dir):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
            for filename in files:
                lower = filename.lower()
                if lower in ('pyproject.toml', 'requirements.txt', 'setup.py', 'setup.cfg'):
                    markers['python'] += 5
                elif lower in ('pom.xml', 'build.gradle', 'build.gradle.kts'):
                    markers['java'] += 5
                elif lower == 'package.json':
                    markers['javascript'] += 3
                    markers['typescript'] += 2
                elif lower in ('tsconfig.json',):
                    markers['typescript'] += 5
                ext = os.path.splitext(filename)[1].lower()
                for lang, exts in LANG_EXTS.items():
                    if ext in exts:
                        counts[lang] += 1
        scores = {k: counts.get(k, 0) + markers.get(k, 0) for k in counts}
        # Prefer typescript over js if both present with ts higher
        lang = max(scores, key=scores.get)
        if scores[lang] <= 0:
            return 'python', 'pytest', scores
        framework = {
            'python': 'pytest',
            'java': 'junit5',
            'javascript': 'jest',
            'typescript': 'jest',
        }.get(lang, 'pytest')
        return lang, framework, scores

    @staticmethod
    def _exts_for_framework(framework, language=None):
        if framework == 'junit5':
            return {'.java'}
        if framework == 'jest':
            if language == 'javascript':
                return {'.js', '.jsx', '.mjs', '.cjs', '.vue'}
            return {'.ts', '.tsx', '.js', '.jsx', '.mjs', '.cjs', '.vue'}
        return {'.py'}

    @staticmethod
    def _infer_framework_from_paths(paths):
        """根据变更文件扩展名推断最合适的单测框架。"""
        counts = {'pytest': 0, 'junit5': 0, 'jest': 0}
        for p in paths or []:
            ext = os.path.splitext(str(p).replace('\\', '/'))[1].lower()
            fw = COMMIT_EXT_FRAMEWORK.get(ext)
            if fw:
                counts[fw] += 1
        best = max(counts, key=counts.get)
        if counts[best] <= 0:
            return ''
        return best

    @staticmethod
    def _list_commit_raw_paths(repo_dir, commit_sha):
        commit_sha = ProjectUnitTestService._normalize_commit(commit_sha)
        if not commit_sha:
            return [], 'commitSha 无效'
        code, out, err = ProjectUnitTestService._run_git_text(
            ['git', 'diff-tree', '--no-commit-id', '--name-only', '-r', '--diff-filter=ACMR', commit_sha],
            repo_dir,
            timeout=60,
        )
        if code != 0:
            return [], '获取提交变更文件失败: %s' % ((err or out or '')[:300])
        paths = []
        for rel in (out or '').splitlines():
            rel_path = (rel or '').strip().replace('\\', '/')
            if rel_path:
                paths.append(rel_path)
        return paths, ''

    @staticmethod
    def scan_candidates(repo_dir, framework, language=None, max_files=MAX_CANDIDATE_FILES):
        exts = ProjectUnitTestService._exts_for_framework(framework, language)
        scored = []
        for root, dirs, files in os.walk(repo_dir):
            dirs[:] = [d for d in dirs if d not in IGNORE_DIRS]
            for filename in files:
                ext = os.path.splitext(filename)[1].lower()
                if ext not in exts:
                    continue
                path = os.path.join(root, filename)
                rel_path = os.path.relpath(path, repo_dir).replace('\\', '/')
                if ProjectUnitTestService._is_test_path(rel_path):
                    continue
                try:
                    with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                        text = f.read(MAX_FILE_CHARS)
                except Exception:
                    text = ''
                score = ProjectUnitTestService._score_source_file(rel_path, text)
                if score < 0:
                    continue
                scored.append({
                    'path': rel_path,
                    'score': score,
                    'chars': len(text or ''),
                    'head': (text or '')[:240],
                })
        scored.sort(key=lambda x: (-x['score'], x['path']))
        return scored[:max_files]

    @staticmethod
    def detect(session, project_id, git_repo_id=None, repo_url=None, branch=None, framework=None, commit_sha=None):
        ProjectUnitTestService.ensure_tables(session)
        git_repo_id, repo_url, branch = ProjectUnitTestService._resolve_repo(
            session, project_id, git_repo_id, repo_url, branch
        )
        if not repo_url:
            return {}, '请先在代码仓库中配置 Git 地址'
        label = ''
        if git_repo_id:
            label = 'repo-%s' % git_repo_id
        commit_sha = ProjectUnitTestService._normalize_commit(commit_sha)
        repo_dir, err = ProjectUnitTestService._sync_work_dir(
            session, project_id, repo_url, branch, repo_label=label, commit_sha=commit_sha
        )
        if err:
            return {}, err
        language, guessed_fw, scores = ProjectUnitTestService._detect_language(repo_dir)
        framework = (framework or guessed_fw or 'pytest').strip().lower()
        if framework not in FRAMEWORKS:
            return {}, '不支持的框架，仅支持: %s' % ', '.join(FRAMEWORKS)
        commit_message = ''
        framework_switched = False
        if commit_sha:
            candidates, cerr, resolved_fw = ProjectUnitTestService.list_commit_changed_files(
                repo_dir, commit_sha, framework, language, auto_switch=True
            )
            if cerr:
                return {}, cerr
            if resolved_fw and resolved_fw != framework:
                framework_switched = True
            framework = resolved_fw or framework
            commit_message = ProjectUnitTestService._commit_message(repo_dir, commit_sha)
            if not candidates:
                return {}, '该提交没有匹配当前框架的源码变更文件'
        else:
            candidates = ProjectUnitTestService.scan_candidates(repo_dir, framework, language)
        return {
            'projectId': int(project_id),
            'gitRepoId': int(git_repo_id) if git_repo_id not in (None, '') else None,
            'repoUrl': repo_url,
            'branch': branch,
            'commitSha': commit_sha or '',
            'commitMessage': commit_message,
            'language': language,
            'framework': framework,
            'frameworkSwitched': framework_switched,
            'guessedFramework': guessed_fw,
            'languageScores': scores,
            'candidates': [{'path': c['path'], 'score': c['score'], 'chars': c['chars'], 'fromCommit': bool(c.get('fromCommit'))} for c in candidates],
            'maxFiles': MAX_CANDIDATE_FILES,
        }, ''

    @staticmethod
    def start_generate(record_id):
        def run():
            session = SqlSession()
            try:
                ProjectUnitTestService.ensure_tables(session)
                ProjectUnitTestService.generate(session, record_id)
            except Exception as e:
                logger.error('后台生成单元测试失败: %s', e)
                try:
                    ProjectUnitTestService.update_by_id(session, record_id, {
                        'status': 3,
                        'error_message': '后台生成单元测试失败: %s' % e,
                    })
                except Exception as update_err:
                    logger.error('更新单元测试失败状态失败: %s', update_err)
            finally:
                session.close()
                ProjectUnitTestService._clear_cancelled(record_id)

        threading.Thread(target=run, daemon=True).start()

    @staticmethod
    def create_and_start(session, req):
        ProjectUnitTestService.ensure_tables(session)
        project_id = req.get('project_id')
        git_repo_id = req.get('git_repo_id')
        repo_url = req.get('repo_url')
        branch = req.get('branch')
        framework = (req.get('framework') or '').strip().lower()
        selected_paths = req.get('selected_paths') or []
        created_by = req.get('created_by')
        prompt_append = (req.get('prompt_append') or '').strip()
        commit_sha = ProjectUnitTestService._normalize_commit(req.get('commit_sha'))
        auto_run = req.get('auto_run')
        if auto_run in (None, ''):
            auto_run = True if commit_sha else False
        else:
            auto_run = str(auto_run).lower() in ('1', 'true', 'yes', 'y')

        git_repo_id, repo_url, branch = ProjectUnitTestService._resolve_repo(
            session, project_id, git_repo_id, repo_url, branch
        )
        if not repo_url:
            return 0, '请先配置 Git 仓库地址'
        if not branch:
            return 0, '请选择 Git 分支'
        if framework and framework not in FRAMEWORKS:
            return 0, '不支持的框架'
        label = 'repo-%s' % git_repo_id if git_repo_id else ''
        # 有提交时先同步并按变更自动纠正框架（如前端仓误选 pytest）
        if commit_sha or not framework:
            repo_dir, err = ProjectUnitTestService._sync_work_dir(
                session, project_id, repo_url, branch, repo_label=label, commit_sha=commit_sha
            )
            if err:
                return 0, err
            if commit_sha:
                raw_paths, _ = ProjectUnitTestService._list_commit_raw_paths(repo_dir, commit_sha)
                inferred = ProjectUnitTestService._infer_framework_from_paths(raw_paths)
                if inferred:
                    framework = inferred
            if not framework:
                _, framework, _ = ProjectUnitTestService._detect_language(repo_dir)

        if isinstance(selected_paths, str):
            try:
                selected_paths = json.loads(selected_paths)
            except Exception:
                selected_paths = [p.strip() for p in selected_paths.split(',') if p.strip()]
        selected_paths = [str(p).replace('\\', '/').lstrip('/') for p in (selected_paths or []) if p]

        record_id, err = ProjectUnitTestService.create(session, {
            'project_id': int(project_id),
            'git_repo_id': int(git_repo_id) if git_repo_id not in (None, '') else None,
            'repo_url': repo_url,
            'branch': branch,
            'commit_sha': commit_sha or None,
            'framework': framework,
            'status': 0,
            'selected_paths': selected_paths,
            'summary': '',
            'artifact_meta': {
                'progress': {'total': 0, 'done': 0, 'failed': 0, 'current': '', 'message': '任务已创建'},
                'files': [],
                'promptAppend': prompt_append,
                'autoRun': auto_run,
                'commitSha': commit_sha or '',
            },
            'error_message': '',
            'created_by': int(created_by) if created_by not in (None, '') else None,
            'is_delete': 0,
        })
        if err:
            return 0, err
        ProjectUnitTestService.start_generate(record_id)
        return record_id, ''

    @staticmethod
    def _safe_rel_path(path):
        raw = (path or '').replace('\\', '/').strip()
        if not raw or raw.startswith('/') or '..' in raw.split('/'):
            return ''
        return raw

    @staticmethod
    def map_test_path(source_path, framework):
        source_path = ProjectUnitTestService._safe_rel_path(source_path)
        if not source_path:
            return ''
        base = os.path.basename(source_path)
        name, ext = os.path.splitext(base)
        parent = os.path.dirname(source_path).replace('\\', '/')
        if framework == 'pytest':
            if parent.startswith('src/'):
                rest = parent[4:]
                return ('tests/%s/test_%s.py' % (rest, name)).replace('//', '/')
            if parent:
                return ('tests/%s/test_%s.py' % (parent, name)).replace('//', '/')
            return 'tests/test_%s.py' % name
        if framework == 'junit5':
            # src/main/java/.../Foo.java -> src/test/java/.../FooTest.java
            if '/main/java/' in source_path:
                return source_path.replace('/main/java/', '/test/java/').rsplit('.', 1)[0] + 'Test.java'
            if parent:
                return ('src/test/java/%s/%sTest.java' % (parent, name)).replace('//', '/')
            return 'src/test/java/%sTest.java' % name
        # jest：vue 组件测试文件用 .test.ts，避免 .test.vue
        test_ext = '.ts' if ext in ('.vue', '.tsx') else (ext or '.ts')
        if ext == '.jsx':
            test_ext = '.jsx'
        if parent:
            return ('%s/__tests__/%s.test%s' % (parent, name, test_ext)).replace('//', '/')
        return '__tests__/%s.test%s' % (name, test_ext)

    @staticmethod
    def _load_skill_text(framework=None):
        base = Path(__file__).resolve().parents[3] / 'config' / 'skills' / 'unit-test-generator'
        chunks = []
        try:
            skill_path = base / 'SKILL.md'
            if skill_path.exists():
                chunks.append(skill_path.read_text(encoding='utf-8')[:5000])
            fw = (framework or '').strip().lower()
            prompt_path = base / 'prompts' / ('%s.md' % fw)
            if fw and prompt_path.exists():
                chunks.append(prompt_path.read_text(encoding='utf-8')[:2000])
        except Exception as e:
            logger.warning('读取 unit-test-generator skill 失败: %s', e)
        return '\n\n'.join(chunks)

    @staticmethod
    def _build_prompt(framework, source_path, source_code, test_path, prompt_append='', skill_text='',
                      commit_sha='', commit_message='', diff_snippet='', js_runner=''):
        runner = (js_runner or '').strip().lower()
        if framework in ('jest', 'vitest') and runner == 'vitest':
            display_fw = 'vitest'
            fw_hint = (
                '必须使用 Vitest：从 vitest 导入 { describe, it/test, expect, vi, beforeEach }；'
                'mock 用 vi.mock / vi.fn / vi.mocked，禁止 jest.mock / jest.fn。'
                'Vue SFC(.vue) 优先测 script 中可导出的纯函数/计算逻辑；不要强依赖组件挂载。'
                '文件 *.test.ts。'
            )
        elif framework in ('jest', 'vitest'):
            display_fw = 'jest'
            fw_hint = (
                '使用 Jest：describe/test/expect；mock 用 jest.mock/jest.fn。'
                'Vue SFC 优先测纯逻辑。文件 *.test.ts/js。'
            )
        else:
            display_fw = framework
            fw_hint = {
                'pytest': '使用 pytest，必要时可用 unittest.mock。文件名与路径遵循 pytest 惯例。',
                'junit5': '使用 JUnit 5（org.junit.jupiter.api），必要时 Mockito。类名以 Test 结尾。',
            }.get(framework, '')
        append_block = ''
        if prompt_append:
            append_block = '\n<user-prompt-append>\n%s\n</user-prompt-append>\n' % prompt_append
        skill_block = ''
        if skill_text:
            skill_block = '\n<skill>\n%s\n</skill>\n' % skill_text
        commit_block = ''
        if commit_sha:
            commit_block = (
                '\n<commit>\nsha: {sha}\nmessage: {msg}\n</commit>\n'
                '请重点覆盖该提交新增/修改的行为，优先验证 diff 中的新增逻辑。\n'
            ).format(sha=commit_sha, msg=commit_message or '')
        diff_block = ''
        if diff_snippet:
            diff_block = '\n<diff>\n%s\n</diff>\n' % diff_snippet
        return '''你是资深工程师，根据给定源码生成高质量单元测试。

框架：{display_fw}
要求：{fw_hint}
{skill_block}{commit_block}{diff_block}
<source-path>{source_path}</source-path>
<suggested-test-path>{test_path}</suggested-test-path>
<source-code>
{source_code}
</source-code>
{append_block}
硬性规则：
1. 只测试源码中真实出现的函数/类/方法，禁止杜撰 API。
2. 覆盖正常路径、边界与至少一种异常/失败路径（若源码支持）。
3. 输出必须是且只能是一个 JSON 数组，不要 Markdown、不要解释、不要思考过程。格式：[{{"path":"相对路径","content":"完整文件内容"}}]
4. path 建议使用 suggested-test-path；最多 3 个文件。
5. content 内若含双引号必须正确 JSON 转义；不要把 content 再包一层代码围栏。
6. 若源码是 .vue 且几乎无可测纯函数，可输出针对同目录相关 util 的最小可运行测试，但仍必须是合法 JSON 数组。
'''.format(
            display_fw=display_fw,
            fw_hint=fw_hint,
            skill_block=skill_block,
            commit_block=commit_block,
            diff_block=diff_block,
            source_path=source_path,
            test_path=test_path,
            source_code=source_code,
            append_block=append_block,
        ).strip()

    @staticmethod
    def _normalize_js_test_content(content, js_runner='vitest'):
        """把 Jest API 改写成 Vitest，并补齐 vitest 导入，避免 0 tests。"""
        text = content if isinstance(content, str) else str(content or '')
        if (js_runner or '').lower() != 'vitest':
            return text
        text = text.replace('jest.mock', 'vi.mock')
        text = text.replace('jest.fn', 'vi.fn')
        text = text.replace('jest.spyOn', 'vi.spyOn')
        text = text.replace('jest.mocked', 'vi.mocked')
        text = text.replace('jest.clearAllMocks', 'vi.clearAllMocks')
        text = text.replace('jest.resetAllMocks', 'vi.resetAllMocks')
        text = text.replace('jest.Mock', 'ReturnType<typeof vi.fn>')
        text = re.sub(r'\bas jest\.Mock\b', 'as ReturnType<typeof vi.fn>', text)
        text = re.sub(r':\s*jest\.Mock\b', ': ReturnType<typeof vi.fn>', text)
        # 去掉错误的 jest 全局类型引用后仍缺 import
        needs = []
        for name in ('describe', 'it', 'test', 'expect', 'vi', 'beforeEach', 'afterEach'):
            if re.search(r'\b%s\b' % name, text):
                needs.append(name)
        # 统一用 test（若只有 it 也可保留 it）
        import_names = []
        for name in ('describe', 'test', 'it', 'expect', 'vi', 'beforeEach', 'afterEach'):
            if name in needs and name not in import_names:
                # 同时有 test/it 时都导入
                import_names.append(name)
        if not import_names:
            return text
        if re.search(r"from ['\"]vitest['\"]", text):
            return text
        # 去掉可能存在的错误 jest 导入
        text = re.sub(r"import\s*\{[^}]*\}\s*from\s*['\"]@jest/globals['\"];?\s*", '', text)
        text = re.sub(r"import\s*\{[^}]*\}\s*from\s*['\"]jest['\"];?\s*", '', text)
        import_line = "import { %s } from 'vitest'\n" % ', '.join(import_names)
        return import_line + text.lstrip()

    @staticmethod
    def _strip_fence(text):
        text = (text or '').strip()
        # 去掉模型思考标签 / Markdown 围栏
        text = re.sub(r'<think>[\s\S]*?</think>', '', text, flags=re.I)
        text = re.sub(r'<thinking>[\s\S]*?</thinking>', '', text, flags=re.I)
        if '```' in text:
            fenced = re.findall(r'```(?:json)?\s*([\s\S]*?)```', text, flags=re.I)
            if fenced:
                # 优先取看起来像 JSON 数组的块
                for block in fenced:
                    if '[' in block and ']' in block:
                        text = block.strip()
                        break
                else:
                    text = fenced[-1].strip()
        return text.strip()

    @staticmethod
    def _loads_json_loose(text):
        text = (text or '').strip()
        if not text:
            raise ValueError('empty')
        try:
            return json.loads(text)
        except Exception:
            pass
        # 从第一个 [ 或 { 开始 raw_decode
        for i, ch in enumerate(text):
            if ch in '[{':
                try:
                    data, _ = json.JSONDecoder().raw_decode(text[i:])
                    return data
                except Exception:
                    continue
        raise ValueError('no json object/array')

    @staticmethod
    def _parse_files(raw_text):
        text = ProjectUnitTestService._strip_fence(raw_text)
        try:
            data = ProjectUnitTestService._loads_json_loose(text)
        except Exception as e:
            preview = (raw_text or '')[:120].replace('\n', ' ')
            return [], '解析 JSON 失败: %s；输出摘要: %s' % (e, preview)
        if isinstance(data, dict) and 'files' in data:
            data = data['files']
        if isinstance(data, dict) and ('path' in data or 'content' in data):
            data = [data]
        if not isinstance(data, list):
            return [], 'JSON 根节点必须是数组'
        files = []
        for item in data:
            if not isinstance(item, dict):
                continue
            path = ProjectUnitTestService._safe_rel_path(item.get('path') or item.get('file') or '')
            content = item.get('content') or item.get('code') or ''
            if path and content is not None:
                files.append({'path': path, 'content': str(content)})
        if not files:
            return [], '未解析到任何测试文件'
        return files[:3], ''

    @staticmethod
    def _request_unit_tests(prompt, user_id=None):
        try:
            from openai import OpenAI
            from config.ai_config import AIConfig
            import httpx
            import time

            model_setting = AIService.resolve_model_setting({}, user_id=user_id)
            api_key = (
                model_setting.get('apiKey')
                or model_setting.get('api_key')
                or AIConfig.get_api_key()
            )
            api_base = model_setting.get('apiBase') or model_setting.get('api_base') or AIConfig.get_api_base()
            model = model_setting.get('model') or AIConfig.get_model()
            temperature = float(
                model_setting.get('temperature')
                if model_setting.get('temperature') is not None
                else 0.2
            )
            max_tokens = 4000
            if model_setting.get('maxTokens') or model_setting.get('max_tokens'):
                try:
                    max_tokens = int(model_setting.get('maxTokens') or model_setting.get('max_tokens'))
                except (TypeError, ValueError):
                    pass
            if not api_key or api_key == '请替换为你的Meteor API Key':
                return '', '未配置API密钥，请在个人中心配置 Key，或在.env中配置系统默认密钥'
            is_plan_key = '/plan/' in (api_base or '')
            request_base = AIService._normalize_plan_api_base(api_base) if is_plan_key else AIService._normalize_api_base(api_base)
            read_timeout = max(AIConfig.READ_TIMEOUT, 300)
            timeout = httpx.Timeout(
                connect=AIConfig.CONNECT_TIMEOUT,
                read=read_timeout,
                write=read_timeout,
                pool=AIConfig.CONNECT_TIMEOUT,
            )
            gateway_retry_count = 0
            gateway_retry_delay = max(1.0, getattr(AIConfig, 'GATEWAY_RETRY_DELAY', 30.0))
            gateway_max_retries = max(0, getattr(AIConfig, 'GATEWAY_MAX_RETRIES', 0))
            while True:
                try:
                    result = AIService._request_model(
                        OpenAI, AIConfig, api_key, request_base, model, is_plan_key, prompt, timeout, httpx,
                        max_retries=1,
                        max_tokens=max_tokens,
                        temperature=temperature,
                        system_prompt='你是资深测试工程师。只输出合法 JSON 数组，不要 Markdown 解释。',
                    )
                    return result, ''
                except Exception as request_err:
                    err_str = str(request_err)
                    gateway_error = AIService._is_gateway_error(err_str)
                    retry_available = gateway_max_retries == 0 or gateway_retry_count < gateway_max_retries
                    if gateway_error and retry_available:
                        gateway_retry_count += 1
                        logger.warning(
                            '单元测试 AI 网关超时，等待%s秒后重试，retry=%s: %s',
                            gateway_retry_delay, gateway_retry_count, err_str[:200],
                        )
                        time.sleep(gateway_retry_delay)
                        continue
                    raise
        except Exception as e:
            logger.error('AI生成单元测试失败: %s', e)
            return '', 'AI生成单元测试失败: %s' % e

    @staticmethod
    def _update_progress(session, record_id, meta, **progress_fields):
        with _PROGRESS_LOCK:
            meta = dict(meta or {})
            progress = dict(meta.get('progress') or {})
            progress.update(progress_fields)
            meta['progress'] = progress
            ProjectUnitTestService.update_by_id(session, record_id, {'artifact_meta': meta})
            return meta

    @staticmethod
    def _write_artifact(out_root, rel_path, content):
        safe = ProjectUnitTestService._safe_rel_path(rel_path)
        if not safe:
            return None, '非法路径'
        target = (out_root / safe).resolve()
        if not str(target).startswith(str(out_root.resolve())):
            return None, '路径越界'
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content if isinstance(content, str) else str(content), encoding='utf-8')
        return {
            'path': safe,
            'bytes': target.stat().st_size,
        }, ''

    @staticmethod
    def generate(session, record_id):
        record = ProjectUnitTestService.get_by_id(session, record_id)
        if not record:
            return 0, '未查询到生成记录'
        if ProjectUnitTestService._is_cancelled(record_id):
            return 0, '已取消'

        ProjectUnitTestService.update_by_id(session, record_id, {
            'status': 1,
            'error_message': '',
        })
        meta = dict(record.artifact_meta or {})
        prompt_append = (meta.get('promptAppend') or '').strip()
        framework = (record.framework or 'pytest').strip().lower()
        skill_text = ProjectUnitTestService._load_skill_text(framework)
        commit_sha = ProjectUnitTestService._normalize_commit(
            getattr(record, 'commit_sha', None) or meta.get('commitSha')
        )
        label = 'repo-%s' % record.git_repo_id if record.git_repo_id else ''
        repo_dir, err = ProjectUnitTestService._sync_work_dir(
            session, record.project_id, record.repo_url, record.branch,
            repo_label=label, commit_sha=commit_sha,
        )
        if err:
            ProjectUnitTestService.update_by_id(session, record_id, {'status': 3, 'error_message': err})
            return 0, err

        language, guessed_fw, scores = ProjectUnitTestService._detect_language(repo_dir)
        commit_message = ProjectUnitTestService._commit_message(repo_dir, commit_sha) if commit_sha else ''
        selected = list(record.selected_paths or [])
        if commit_sha:
            candidates, cerr, resolved_fw = ProjectUnitTestService.list_commit_changed_files(
                repo_dir, commit_sha, framework, language, auto_switch=True
            )
            if cerr and not selected:
                ProjectUnitTestService.update_by_id(session, record_id, {'status': 3, 'error_message': cerr})
                return 0, cerr
            if resolved_fw:
                framework = resolved_fw
                skill_text = ProjectUnitTestService._load_skill_text(framework)
            if not selected:
                selected = [c['path'] for c in candidates]
        elif not selected:
            candidates = ProjectUnitTestService.scan_candidates(repo_dir, framework, language)
            selected = [c['path'] for c in candidates]
        selected = [ProjectUnitTestService._safe_rel_path(p) for p in selected]
        selected = [p for p in selected if p][:MAX_CANDIDATE_FILES]
        if not selected:
            msg = '未找到可生成单元测试的源文件'
            if commit_sha:
                raw_paths, _ = ProjectUnitTestService._list_commit_raw_paths(repo_dir, commit_sha)
                inferred = ProjectUnitTestService._infer_framework_from_paths(raw_paths) or '未知'
                msg = '该提交无匹配框架「%s」的源码。改动：%s。建议改用「%s」' % (
                    framework, '、'.join(raw_paths[:6]) or '无', inferred
                )
            ProjectUnitTestService.update_by_id(session, record_id, {
                'status': 3,
                'error_message': msg,
                'summary': json.dumps({
                    'language': language,
                    'guessedFramework': guessed_fw,
                    'languageScores': scores,
                    'selectedCount': 0,
                    'commitSha': commit_sha or '',
                    'commitMessage': commit_message,
                }, ensure_ascii=False),
            })
            return 0, msg

        ProjectUnitTestService.update_by_id(session, record_id, {
            'selected_paths': selected,
            'commit_sha': commit_sha or None,
            'framework': framework,
            'summary': json.dumps({
                'language': language,
                'guessedFramework': guessed_fw,
                'languageScores': scores,
                'selectedCount': len(selected),
                'commitSha': commit_sha or '',
                'commitMessage': commit_message,
                'framework': framework,
            }, ensure_ascii=False),
        })
        meta = ProjectUnitTestService._update_progress(
            session, record_id, meta,
            total=len(selected), done=0, failed=0, current='', message='开始生成',
        )

        out_root = ProjectUnitTestService.artifact_root(record.project_id, record_id)
        # clear previous artifacts
        for old in out_root.rglob('*'):
            if old.is_file():
                try:
                    old.unlink()
                except Exception:
                    pass

        js_runner = ''
        if framework in ('jest', 'vitest'):
            workdir, _ = ProjectUnitTestService._find_js_workdir(repo_dir, selected)
            pkg = ProjectUnitTestService._read_package_json(workdir)
            js_runner = ProjectUnitTestService._js_runner_from_package(pkg) if pkg else 'vitest'
            meta['jsRunner'] = js_runner
            ProjectUnitTestService.update_by_id(session, record_id, {'artifact_meta': meta})

        tasks = []
        for src in selected:
            abs_src = (repo_dir / src).resolve()
            if not str(abs_src).startswith(str(repo_dir.resolve())) or not abs_src.is_file():
                continue
            try:
                code = abs_src.read_text(encoding='utf-8', errors='ignore')[:MAX_FILE_CHARS]
            except Exception:
                code = ''
            test_path = ProjectUnitTestService.map_test_path(src, framework)
            diff_snippet = ''
            if commit_sha:
                diff_snippet = ProjectUnitTestService._commit_diff_snippet(repo_dir, commit_sha, src)
            tasks.append({
                'source_path': src,
                'source_code': code,
                'test_path': test_path,
                'diff_snippet': diff_snippet,
            })

        artifact_files = []
        failed = 0
        skipped = 0
        done = 0
        errors = []
        skip_notes = []
        user_id = getattr(record, 'created_by', None)

        # 先过滤无可测导出的 Vue SFC，避免无效 LLM 调用和红色「部分失败」
        runnable_tasks = []
        for task in tasks:
            skip_reason = ProjectUnitTestService._vue_skip_reason(task['source_path'], task.get('source_code'))
            if skip_reason:
                skipped += 1
                skip_notes.append('%s: %s' % (task['source_path'], skip_reason))
            else:
                runnable_tasks.append(task)
        tasks = runnable_tasks
        meta['skipped'] = skip_notes
        meta = ProjectUnitTestService._update_progress(
            session, record_id, meta,
            total=len(tasks) + skipped, done=skipped, failed=0, current='',
            message='已跳过 %s 个 Vue 组件，开始生成 %s 个文件' % (skipped, len(tasks)),
        )

        def run_one(task):
            if ProjectUnitTestService._is_cancelled(record_id):
                return {'ok': False, 'cancelled': True, 'source_path': task['source_path']}
            prompt = ProjectUnitTestService._build_prompt(
                framework, task['source_path'], task['source_code'], task['test_path'],
                prompt_append=prompt_append, skill_text=skill_text,
                commit_sha=commit_sha, commit_message=commit_message,
                diff_snippet=task.get('diff_snippet') or '',
                js_runner=js_runner,
            )
            raw, err_msg = ProjectUnitTestService._request_unit_tests(prompt, user_id=user_id)
            if err_msg:
                return {'ok': False, 'source_path': task['source_path'], 'error': err_msg}
            files, parse_err = ProjectUnitTestService._parse_files(raw)
            if parse_err:
                # Vue/模型拒绝生成时记为跳过，避免误报失败
                if task['source_path'].lower().endswith('.vue') or ProjectUnitTestService._is_untestable_model_reply(
                    '%s %s' % (parse_err, raw)
                ):
                    return {
                        'ok': False,
                        'skipped': True,
                        'source_path': task['source_path'],
                        'error': parse_err,
                    }
                return {'ok': False, 'source_path': task['source_path'], 'error': parse_err}
            written = []
            for f in files:
                # ensure path looks like a test file
                path = f['path']
                if not ProjectUnitTestService._is_test_path(path) and not path.startswith(('tests/', 'src/test/', '__tests__/')):
                    path = task['test_path'] or path
                content = f['content']
                if framework in ('jest', 'vitest') or path.endswith(('.ts', '.tsx', '.js', '.jsx')):
                    content = ProjectUnitTestService._normalize_js_test_content(content, js_runner or 'vitest')
                info, werr = ProjectUnitTestService._write_artifact(out_root, path, content)
                if werr:
                    return {'ok': False, 'source_path': task['source_path'], 'error': werr}
                info['source_path'] = task['source_path']
                written.append(info)
            if not written:
                return {
                    'ok': False,
                    'skipped': True,
                    'source_path': task['source_path'],
                    'error': '模型未产出可落盘测试文件',
                }
            return {'ok': True, 'source_path': task['source_path'], 'files': written}

        with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
            futures = {pool.submit(run_one, t): t for t in tasks}
            for fut in as_completed(futures):
                if ProjectUnitTestService._is_cancelled(record_id):
                    break
                task = futures[fut]
                try:
                    result = fut.result()
                except Exception as e:
                    result = {'ok': False, 'source_path': task['source_path'], 'error': str(e)}
                done += 1
                if result.get('cancelled'):
                    break
                if result.get('ok'):
                    artifact_files.extend(result.get('files') or [])
                elif result.get('skipped'):
                    skipped += 1
                    skip_notes.append('%s: %s' % (result.get('source_path'), result.get('error') or '已跳过'))
                else:
                    failed += 1
                    errors.append('%s: %s' % (result.get('source_path'), result.get('error') or '失败'))
                meta['files'] = artifact_files
                meta['skipped'] = skip_notes
                meta = ProjectUnitTestService._update_progress(
                    session, record_id, meta,
                    total=len(tasks) + len([x for x in skip_notes]),
                    done=done + skipped,
                    failed=failed,
                    current=result.get('source_path') or '',
                    message='已完成 %s/%s（跳过 %s）' % (done, len(tasks), skipped),
                )

        if ProjectUnitTestService._is_cancelled(record_id):
            ProjectUnitTestService.update_by_id(session, record_id, {
                'status': 3,
                'error_message': '用户取消生成',
                'artifact_meta': meta,
            })
            return 0, '用户取消生成'

        if not artifact_files:
            err_msg = '；'.join(errors[:5]) or '；'.join(skip_notes[:5]) or '未生成任何测试文件'
            ProjectUnitTestService.update_by_id(session, record_id, {
                'status': 3,
                'error_message': err_msg,
                'artifact_meta': meta,
            })
            return 0, err_msg

        meta['files'] = artifact_files
        meta['skipped'] = skip_notes
        meta['commitSha'] = commit_sha or ''
        meta['commitMessage'] = commit_message
        meta = ProjectUnitTestService._update_progress(
            session, record_id, meta,
            total=done + skipped, done=done + skipped, failed=failed, current='',
            message='生成完成：%s 个测试文件，跳过 %s，失败 %s' % (len(artifact_files), skipped, failed),
        )
        status = 2
        # 跳过不记入 error_message，避免详情页大红报错掩盖跑测通过
        if failed:
            err_message = '部分生成失败: ' + '；'.join(errors[:5])
        elif skip_notes:
            err_message = ''
            meta['warning'] = '已跳过 %s 个无可直接单测的文件（多为 script setup 的 Vue 组件）' % skipped
        else:
            err_message = ''
        ProjectUnitTestService.update_by_id(session, record_id, {
            'status': status,
            'error_message': err_message,
            'artifact_meta': meta,
        })

        auto_run = bool(meta.get('autoRun'))
        if auto_run and not ProjectUnitTestService._is_cancelled(record_id):
            try:
                ProjectUnitTestService._update_progress(
                    session, record_id, meta,
                    message='生成完成，正在执行单测…',
                )
                ProjectUnitTestService.run_tests(session, record_id)
            except Exception as run_err:
                logger.warning('自动执行单测失败 record_id=%s: %s', record_id, run_err)
        return record_id, ''

    @staticmethod
    def _copy_artifacts_into_repo(out_root, repo_dir, js_runner=''):
        copied = []
        for f in Path(out_root).rglob('*'):
            if not f.is_file():
                continue
            rel = f.relative_to(out_root).as_posix()
            safe = ProjectUnitTestService._safe_rel_path(rel)
            if not safe:
                continue
            target = (Path(repo_dir) / safe).resolve()
            if not str(target).startswith(str(Path(repo_dir).resolve())):
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            # 跑测前把历史产物中的 jest API 改成 vitest，避免 0 tests
            if js_runner == 'vitest' and safe.endswith(('.ts', '.tsx', '.js', '.jsx', '.mjs', '.cjs')):
                try:
                    raw = f.read_text(encoding='utf-8', errors='replace')
                    fixed = ProjectUnitTestService._normalize_js_test_content(raw, 'vitest')
                    target.write_text(fixed, encoding='utf-8')
                    if fixed != raw:
                        f.write_text(fixed, encoding='utf-8')
                except Exception:
                    shutil.copy2(str(f), str(target))
            else:
                shutil.copy2(str(f), str(target))
            copied.append(safe)
        return copied

    @staticmethod
    def _resolve_executable(name):
        """Windows 下 npx/npm 实际是 .cmd，subprocess(shell=False) 需解析真实路径。"""
        found = shutil.which(name)
        if found:
            return found
        if os.name == 'nt':
            for ext in ('.cmd', '.bat', '.exe'):
                found = shutil.which(name + ext)
                if found:
                    return found
            # 常见安装目录兜底
            for base in (
                os.environ.get('ProgramFiles', r'C:\Program Files'),
                r'D:\Program Files\nodejs2',
                r'C:\Program Files\nodejs',
            ):
                for ext in ('.cmd', '.exe'):
                    candidate = Path(base) / (name + ext)
                    if candidate.exists():
                        return str(candidate)
        return name

    @staticmethod
    def _find_js_workdir(repo_dir, test_paths):
        """定位含 package.json 的工作目录（如 monorepo 的 client/）。"""
        repo_dir = Path(repo_dir)
        candidates = []
        for p in test_paths or []:
            cur = (repo_dir / p).resolve().parent
            root = repo_dir.resolve()
            while True:
                if (cur / 'package.json').exists():
                    candidates.append(cur)
                    break
                if cur == root or cur.parent == cur:
                    break
                cur = cur.parent
        if (repo_dir / 'package.json').exists():
            candidates.append(repo_dir)
        if (repo_dir / 'client' / 'package.json').exists():
            candidates.append(repo_dir / 'client')
        # 选最短路径（更靠近测试文件）
        if not candidates:
            return repo_dir, ''
        best = min(candidates, key=lambda x: len(str(x)))
        return best, ''

    @staticmethod
    def _read_package_json(pkg_dir):
        path = Path(pkg_dir) / 'package.json'
        if not path.exists():
            return {}
        try:
            return json.loads(path.read_text(encoding='utf-8'))
        except Exception:
            return {}

    @staticmethod
    def _js_runner_from_package(pkg):
        deps = {}
        deps.update(pkg.get('devDependencies') or {})
        deps.update(pkg.get('dependencies') or {})
        if 'vitest' in deps:
            return 'vitest'
        if 'jest' in deps:
            return 'jest'
        scripts = pkg.get('scripts') or {}
        test_script = str(scripts.get('test') or '')
        if 'vitest' in test_script:
            return 'vitest'
        if 'jest' in test_script:
            return 'jest'
        return 'vitest'  # 现代前端默认 vitest

    @staticmethod
    def _rel_to_workdir(repo_dir, workdir, rel_path):
        abs_path = (Path(repo_dir) / rel_path).resolve()
        try:
            return abs_path.relative_to(Path(workdir).resolve()).as_posix()
        except Exception:
            return rel_path

    @staticmethod
    def _build_run_command(framework, repo_dir, test_paths):
        repo_dir = Path(repo_dir)
        if framework == 'pytest':
            py = ProjectUnitTestService._resolve_executable('python')
            cmd = [py, '-m', 'pytest', '-q', '--tb=short']
            cmd.extend(test_paths[:40] or ['tests'])
            return cmd, str(repo_dir), ''
        if framework in ('jest', 'vitest'):
            workdir, _ = ProjectUnitTestService._find_js_workdir(repo_dir, test_paths)
            pkg = ProjectUnitTestService._read_package_json(workdir)
            if not pkg:
                return None, '', '未找到 package.json，无法执行前端单测'
            if not (Path(workdir) / 'node_modules').exists():
                return None, '', (
                    '前端依赖未安装：请在「%s」执行 npm install 后再跑测'
                    % Path(workdir).as_posix()
                )
            runner = ProjectUnitTestService._js_runner_from_package(pkg)
            npx = ProjectUnitTestService._resolve_executable('npx')
            rel_tests = [
                ProjectUnitTestService._rel_to_workdir(repo_dir, workdir, p)
                for p in (test_paths[:40] or [])
            ]
            if runner == 'vitest':
                cmd = [npx, '--yes', 'vitest', 'run']
                cmd.extend(rel_tests)
            else:
                cmd = [npx, '--yes', 'jest', '--colors=false']
                cmd.extend(rel_tests or ['--passWithNoTests'])
            return cmd, str(workdir), ''
        if framework == 'junit5':
            if (repo_dir / 'pom.xml').exists():
                names = []
                for p in test_paths:
                    base = os.path.basename(p)
                    if base.endswith('.java'):
                        names.append(base[:-5])
                mvn = ProjectUnitTestService._resolve_executable('mvn')
                if names:
                    return [mvn, '-q', '-Dtest=%s' % ','.join(names[:20]), 'test'], str(repo_dir), ''
                return [mvn, '-q', 'test'], str(repo_dir), ''
            if (repo_dir / 'build.gradle').exists() or (repo_dir / 'build.gradle.kts').exists():
                gradle = ProjectUnitTestService._resolve_executable('gradle')
                return [gradle, 'test', '-q'], str(repo_dir), ''
            return None, '', '未找到 Maven/Gradle 工程，无法自动执行 JUnit'
        return None, '', '不支持的框架'

    @staticmethod
    def run_tests(session, record_id):
        """将生成的测试拷入仓库工作区并执行，结果写入 artifact_meta.runResult。"""
        record = ProjectUnitTestService.get_by_id(session, record_id)
        if not record:
            return {}, '未查询到生成记录'
        if int(record.status or 0) not in (2, 1):
            # allow run when success; also tolerate in-progress edge
            if int(record.status or 0) != 2:
                return {}, '请先成功生成单元测试后再执行'
        meta = dict(record.artifact_meta or {})
        files = meta.get('files') or []
        if not files:
            return {}, '暂无测试文件可执行'
        framework = (record.framework or 'pytest').strip().lower()
        commit_sha = ProjectUnitTestService._normalize_commit(
            getattr(record, 'commit_sha', None) or meta.get('commitSha')
        )
        label = 'repo-%s' % record.git_repo_id if record.git_repo_id else ''
        repo_dir, err = ProjectUnitTestService._sync_work_dir(
            session, record.project_id, record.repo_url, record.branch,
            repo_label=label, commit_sha=commit_sha,
        )
        if err:
            return {}, err

        out_root = ProjectUnitTestService.artifact_root(record.project_id, record.id)
        js_runner = ''
        if framework in ('jest', 'vitest'):
            workdir, _ = ProjectUnitTestService._find_js_workdir(repo_dir, [x.get('path') for x in files if isinstance(x, dict)])
            pkg = ProjectUnitTestService._read_package_json(workdir)
            js_runner = ProjectUnitTestService._js_runner_from_package(pkg) if pkg else 'vitest'
        copied = ProjectUnitTestService._copy_artifacts_into_repo(out_root, repo_dir, js_runner=js_runner)
        if not copied:
            return {}, '拷贝测试文件到仓库失败'

        cmd, cwd, build_err = ProjectUnitTestService._build_run_command(framework, repo_dir, copied)
        if not cmd:
            result = {
                'status': 'error',
                'exitCode': -1,
                'command': '',
                'stdout': '',
                'stderr': build_err or '无法构建执行命令',
                'durationMs': 0,
                'copiedFiles': copied,
            }
            meta['runResult'] = result
            ProjectUnitTestService.update_by_id(session, record_id, {'artifact_meta': meta})
            return result, build_err

        started = time.time()
        meta = ProjectUnitTestService._update_progress(
            session, record_id, meta,
            message='正在执行: %s' % ' '.join(cmd),
        )
        env = os.environ.copy()
        # 确保 node 目录在 PATH（uvicorn 子进程有时拿不到交互式 PATH）
        node_dir = str(Path(ProjectUnitTestService._resolve_executable('node')).parent)
        if node_dir and node_dir not in (env.get('PATH') or ''):
            env['PATH'] = node_dir + os.pathsep + (env.get('PATH') or '')
        try:
            proc = subprocess.run(
                cmd,
                cwd=cwd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                encoding='utf-8',
                errors='replace',
                timeout=180,
                shell=False,
                env=env,
            )
            stdout = (proc.stdout or '')[-12000:]
            stderr = (proc.stderr or '')[-8000:]
            exit_code = proc.returncode
            status = 'passed' if exit_code == 0 else 'failed'
        except subprocess.TimeoutExpired as e:
            stdout = ((e.stdout or '') if isinstance(e.stdout, str) else '')[-8000:]
            stderr = '执行超时（180s）'
            exit_code = -1
            status = 'error'
        except FileNotFoundError as e:
            stdout = ''
            stderr = (
                '命令不存在。Jest/Vitest 需要 Node.js（含 npx）。'
                '本机若已安装 Node，可能是服务进程 PATH 未包含 node 目录。详情: %s'
            ) % e
            exit_code = -1
            status = 'error'
        except Exception as e:
            stdout = ''
            stderr = str(e)
            exit_code = -1
            status = 'error'

        duration_ms = int((time.time() - started) * 1000)
        result = {
            'status': status,
            'exitCode': exit_code,
            'command': ' '.join(cmd),
            'stdout': stdout,
            'stderr': stderr,
            'durationMs': duration_ms,
            'copiedFiles': copied,
            'framework': framework,
            'commitSha': commit_sha or '',
        }
        meta['runResult'] = result
        meta = ProjectUnitTestService._update_progress(
            session, record_id, meta,
            message='单测执行%s（exit=%s，%sms）' % (status, exit_code, duration_ms),
        )
        ProjectUnitTestService.update_by_id(session, record_id, {'artifact_meta': meta})
        return result, ''

    @staticmethod
    def start_run_tests(record_id):
        def run():
            session = SqlSession()
            try:
                ProjectUnitTestService.run_tests(session, record_id)
            except Exception as e:
                logger.error('后台执行单测失败: %s', e)
            finally:
                session.close()
        threading.Thread(target=run, daemon=True).start()

    @staticmethod
    def progress(session, record_id):
        record = ProjectUnitTestService.get_by_id(session, record_id)
        if not record:
            return {}, '未查询到生成记录'
        meta = dict(record.artifact_meta or {})
        progress = dict(meta.get('progress') or {})
        total = int(progress.get('total') or 0)
        done = int(progress.get('done') or 0)
        percent = 0
        if int(record.status or 0) == 2:
            percent = 100
        elif int(record.status or 0) == 3:
            percent = 100
        elif total > 0:
            percent = min(99, max(5, int(done * 100 / total)))
        elif int(record.status or 0) == 1:
            percent = 15
        elif int(record.status or 0) == 0:
            percent = 5
        return {
            'recordId': record.id,
            'status': record.status,
            'percent': percent,
            'progress': progress,
            'framework': record.framework,
            'errorMessage': record.error_message or '',
            'fileCount': len(meta.get('files') or []),
        }, ''

    @staticmethod
    def read_file(session, record_id, rel_path):
        record = ProjectUnitTestService.get_by_id(session, record_id)
        if not record:
            return {}, '未查询到生成记录'
        safe = ProjectUnitTestService._safe_rel_path(rel_path)
        if not safe:
            return {}, '非法路径'
        root = ProjectUnitTestService.artifact_root(record.project_id, record.id)
        target = (root / safe).resolve()
        if not str(target).startswith(str(root.resolve())):
            return {}, '路径越界'
        if not target.is_file():
            return {}, '文件不存在'
        try:
            content = target.read_text(encoding='utf-8', errors='replace')
        except Exception as e:
            return {}, '读取失败: %s' % e
        return {'path': safe, 'content': content}, ''

    @staticmethod
    def build_zip(session, record_id):
        record = ProjectUnitTestService.get_by_id(session, record_id)
        if not record:
            return None, '', '未查询到生成记录'
        root = ProjectUnitTestService.artifact_root(record.project_id, record.id)
        files = list(root.rglob('*'))
        files = [f for f in files if f.is_file()]
        if not files:
            return None, '', '暂无生成产物可下载'
        buf = BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            for f in files:
                arc = f.relative_to(root).as_posix()
                zf.write(str(f), arcname=arc)
        buf.seek(0)
        filename = 'unit-tests-%s-%s.zip' % (record.id, record.framework or 'code')
        return buf, filename, ''
