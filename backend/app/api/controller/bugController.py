# encoding: UTF-8
import csv
import io
import os
import re
import uuid
from datetime import datetime
from flask import current_app, g

from .baseCrudController import BaseCrudController
from ..model.bugModel import Bug, BugComment
from ..model.productModel import Product
from ..model.projectModel import Project
from ..model.userModel import User
from ..model.caseModel import Module, TestCase
from ..service.bugService import BugService
from ..service.userService import UserService


class BugUploadController(BaseCrudController):
    UPLOAD_FOLDER = 'attachment/bug_picture'
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'bmp'}

    def allowed_file(self, filename):
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in self.ALLOWED_EXTENSIONS

    def bug_upload(self):
        if 'file' not in self.req_data.files:
            return '', '未找到上传文件'

        file = self.req_data.files['file']
        if file.filename == '':
            return '', '文件名不能为空'

        if not self.allowed_file(file.filename):
            return '', '不支持的文件格式，仅支持：png, jpg, jpeg, gif, bmp'

        try:
            os.makedirs(self.UPLOAD_FOLDER, exist_ok=True)
            timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
            ext = file.filename.rsplit('.', 1)[1].lower()
            new_filename = f'bug-{timestamp}-{uuid.uuid4().hex[:8]}.{ext}'
            file_path = os.path.join(self.UPLOAD_FOLDER, new_filename)
            file.save(file_path)

            file_url = f'/uploads/{new_filename}'
            return file_url, ''
        except Exception as e:
            return '', f'文件上传失败：{str(e)}'


class BugController(BaseCrudController):
    def bug_list(self):
        filters = []
        product_id = self._get(self.req_data, 'productId', 'product_id')
        project_id = self._get(self.req_data, 'projectId', 'project_id')
        module_id = self._get(self.req_data, 'moduleId', 'module_id')
        bug_type = self._get(self.req_data, 'bugType', 'bug_type')
        severity = self._get(self.req_data, 'severity')
        priority = self._get(self.req_data, 'priority')
        status = self._get(self.req_data, 'status')
        assignee_id = self._get(self.req_data, 'assigneeId', 'assignee_id')
        reporter_id = self._get(self.req_data, 'reporterId', 'reporter_id')
        resolved_by = self._get(self.req_data, 'resolvedBy', 'resolved_by')
        reproduce_rate = self._get(self.req_data, 'reproduceRate', 'reproduce_rate')
        keyword = self._get(self.req_data, 'keyword')

        if product_id:
            filters.append(Bug.product_id == int(product_id))
        if project_id:
            filters.append(Bug.project_id == int(project_id))
        if module_id:
            filters.append(Bug.module_id == int(module_id))
        if bug_type not in (None, ''):
            filters.append(Bug.bug_type == int(bug_type))
        if severity not in (None, ''):
            filters.append(Bug.severity == int(severity))
        if priority not in (None, ''):
            filters.append(Bug.priority == int(priority))
        if status not in (None, ''):
            filters.append(Bug.status == int(status))
        if assignee_id:
            filters.append(Bug.assignee_id == int(assignee_id))
        if reporter_id:
            filters.append(Bug.reporter_id == int(reporter_id))
        if resolved_by:
            filters.append(Bug.resolved_by == int(resolved_by))
        if reproduce_rate not in (None, ''):
            filters.append(Bug.reproduce_rate == int(reproduce_rate))
        if keyword:
            filters.append(Bug.title.like(f'%{keyword}%') | Bug.description.like(f'%{keyword}%'))

        items, total = BugService.list_by_filters(
            self.session, Bug, filters,
            self._get(self.req_data, 'pageNo', 'page', default=1),
            self._get(self.req_data, 'pageSize', 'size', default=20),
            Bug.created_time
        )
        
        user_ids = []
        for item in items:
            if item.assignee_id:
                user_ids.append(item.assignee_id)
            if item.reporter_id:
                user_ids.append(item.reporter_id)
            if item.resolved_by:
                user_ids.append(item.resolved_by)
        
        user_info_map = UserService.get_user_info_map(self.session, user_ids) if user_ids else {}
        
        result_list = []
        for item in items:
            bug_dict = item.to_dict()
            if item.assignee_id and item.assignee_id in user_info_map:
                bug_dict['assignee_name'] = user_info_map[item.assignee_id].get('real_name', '')
            else:
                bug_dict['assignee_name'] = ''
            if item.reporter_id and item.reporter_id in user_info_map:
                bug_dict['reporter_name'] = user_info_map[item.reporter_id].get('real_name', '')
            else:
                bug_dict['reporter_name'] = ''
            if item.resolved_by and item.resolved_by in user_info_map:
                bug_dict['resolved_by_name'] = user_info_map[item.resolved_by].get('real_name', '')
            else:
                bug_dict['resolved_by_name'] = ''
            result_list.append(bug_dict)
        
        return {'list': result_list, 'total': total}

    def bug_detail(self):
        bug_id = self._get(self.req_data, 'bugId', 'id')
        if not bug_id:
            return {}, 'bugId 为必传参数'
        item = BugService.get_by_id(self.session, Bug, bug_id)
        if not item:
            return {}, '未查询到对应 Bug！'
        ret = self.serialize(item, ['is_delete'])
        
        if item.product_id:
            product = self.session.query(Product).filter(Product.id == item.product_id, Product.is_delete == 0).first()
            ret['product_name'] = product.name if product else ''
        
        if item.project_id:
            project = self.session.query(Project).filter(Project.id == item.project_id, Project.is_delete == 0).first()
            ret['project_name'] = project.name if project else ''
        
        if item.reporter_id:
            reporter = self.session.query(User).filter(User.id == item.reporter_id, User.is_delete == 0).first()
            ret['reporter_name'] = reporter.real_name if reporter else ''
        
        if item.assignee_id:
            assignee = self.session.query(User).filter(User.id == item.assignee_id, User.is_delete == 0).first()
            ret['assignee_name'] = assignee.real_name if assignee else ''
        
        if item.module_id:
            module = self.session.query(Module).filter(Module.id == item.module_id, Module.is_delete == 0).first()
            ret['module_name'] = module.name if module else ''

        if item.case_id:
            case = self.session.query(TestCase).filter(TestCase.id == item.case_id, TestCase.is_delete == 0).first()
            ret['case_key'] = case.case_key if case else ''
            ret['case_title'] = case.title if case else ''
        
        if item.resolved_by:
            resolved_by_user = self.session.query(User).filter(User.id == item.resolved_by, User.is_delete == 0).first()
            ret['resolved_by_name'] = resolved_by_user.real_name if resolved_by_user else ''
        
        comments = BugService.get_comments(self.session, bug_id)
        comment_user_ids = [c.user_id for c in comments if c.user_id]
        user_info_map = UserService.get_user_info_map(self.session, comment_user_ids) if comment_user_ids else {}
        serialized_comments = []
        for comment in comments:
            comment_dict = comment.to_dict()
            if comment.user_id and comment.user_id in user_info_map:
                comment_dict['user_name'] = user_info_map[comment.user_id].get('real_name', '')
            else:
                comment_dict['user_name'] = ''
            serialized_comments.append(comment_dict)
        ret['comments'] = serialized_comments
        
        history_items = BugService.get_history(self.session, bug_id)
        user_ids = set()
        for h in history_items:
            if h.operator_id:
                user_ids.add(h.operator_id)
            if h.field_name in ('assignee_id', 'reporter_id', 'user_id', 'resolved_by'):
                if h.old_value:
                    try:
                        user_ids.add(int(h.old_value))
                    except (ValueError, TypeError):
                        pass
                if h.new_value:
                    try:
                        user_ids.add(int(h.new_value))
                    except (ValueError, TypeError):
                        pass
        
        user_info_map = UserService.get_user_info_map(self.session, list(user_ids)) if user_ids else {}
        
        serialized_history = []
        for h in history_items:
            h_dict = h.to_dict()
            if h.operator_id:
                h_dict['operator_id'] = user_info_map.get(h.operator_id, {}).get('real_name', h.operator_id)
            if h.field_name in ('assignee_id', 'reporter_id', 'user_id', 'resolved_by'):
                if h.old_value:
                    try:
                        old_uid = int(h.old_value)
                        h_dict['old_value'] = user_info_map.get(old_uid, {}).get('real_name', h.old_value)
                    except (ValueError, TypeError):
                        pass
                if h.new_value:
                    try:
                        new_uid = int(h.new_value)
                        h_dict['new_value'] = user_info_map.get(new_uid, {}).get('real_name', h.new_value)
                    except (ValueError, TypeError):
                        pass
            serialized_history.append(h_dict)
        
        ret['history'] = serialized_history
        return ret, ''

    def bug_create(self):
        title = self._get(self.req_data, 'title')
        product_id = self._get(self.req_data, 'productId', 'product_id')
        project_id = self._get(self.req_data, 'projectId', 'project_id')
        if not title or not product_id or not project_id:
            return 0, 'title、productId、projectId 为必传参数'

        bug_key = BugService.generate_bug_key(self.session)
        add_info = {
            'bug_key': bug_key,
            'title': title,
            'description': self._get(self.req_data, 'description'),
            'bug_type': int(self._get(self.req_data, 'bugType', 'bug_type', default=1)),
            'severity': int(self._get(self.req_data, 'severity', default=2)),
            'priority': int(self._get(self.req_data, 'priority', default=2)),
            'status': 0,
            'reporter_id': self._get(self.req_data, 'reporterId', 'reporter_id'),
            'assignee_id': self._get(self.req_data, 'assigneeId', 'assignee_id'),
            'product_id': product_id,
            'project_id': project_id,
            'module_id': self._get(self.req_data, 'moduleId', 'module_id'),
            'case_id': self._get(self.req_data, 'caseId', 'case_id'),
            'plan_id': self._get(self.req_data, 'planId', 'plan_id'),
            'environment': self._get(self.req_data, 'environment'),
            'steps': self._get(self.req_data, 'steps'),
            'solution': self._get(self.req_data, 'solution'),
            'resolve_version': self._get(self.req_data, 'resolveVersion', 'resolve_version'),
            'resolved_by': self._get(self.req_data, 'resolvedBy', 'resolved_by'),
            'reproduce_rate': self._get(self.req_data, 'reproduceRate', 'reproduce_rate'),
            'is_delete': 0
        }
        return BugService.create(self.session, Bug, add_info)

    def bug_update(self):
        bug_id = self._get(self.req_data, 'bugId', 'id')
        if not bug_id:
            return 0, 'bugId 为必传参数'

        update_info = {}
        field_mapping = [
            (('title',), 'title'),
            (('description',), 'description'),
            (('bugType', 'bug_type'), 'bug_type'),
            (('severity',), 'severity'),
            (('priority',), 'priority'),
            (('status',), 'status'),
            (('assigneeId', 'assignee_id'), 'assignee_id'),
            (('reporterId', 'reporter_id'), 'reporter_id'),
            (('moduleId', 'module_id'), 'module_id'),
            (('caseId', 'case_id'), 'case_id'),
            (('planId', 'plan_id'), 'plan_id'),
            (('environment',), 'environment'),
            (('steps',), 'steps'),
            (('solution',), 'solution'),
            (('resolveVersion', 'resolve_version'), 'resolve_version'),
            (('resolvedBy', 'resolved_by'), 'resolved_by'),
            (('reproduceRate', 'reproduce_rate'), 'reproduce_rate')
        ]

        for req_keys, column_key in field_mapping:
            value = self._get(self.req_data, *req_keys)
            if value is not None:
                update_info[column_key] = value

        result = BugService.update_by_id(self.session, Bug, bug_id, update_info)
        
        comment = self._get(self.req_data, 'comment')
        user_id = self._get(self.req_data, 'user_id', 'userId')
        if comment and user_id:
            BugService.add_comment(self.session, bug_id, comment, user_id)
        
        return result

    def bug_delete(self):
        bug_id = self._get(self.req_data, 'bugId', 'id')
        if not bug_id:
            return 0, 'bugId 为必传参数'
        return BugService.delete_by_id(self.session, Bug, bug_id)

    def bug_history_add(self):
        bug_id = self._get(self.req_data, 'bugId', 'id')
        field_name = self._get(self.req_data, 'fieldName', 'field_name')
        old_value = self._get(self.req_data, 'oldValue', 'old_value')
        new_value = self._get(self.req_data, 'newValue', 'new_value')
        operator_id = self._get(self.req_data, 'operatorId', 'operator_id', 'user_id', 'userId')
        
        if not bug_id:
            return 0, 'bugId 为必传参数'
        if not field_name:
            return 0, 'fieldName 为必传参数'
        if not operator_id:
            return 0, 'operatorId 为必传参数'
        
        success = BugService.add_history(self.session, bug_id, field_name, old_value, new_value, operator_id)
        return 1 if success else 0, '' if success else '添加历史记录失败'

    def bug_comment_add(self):
        user_id = self._get(self.req_data, 'user_id', 'reporter_id', 'reporterId')
        bug_id = self._get(self.req_data, 'bugId')
        content = self._get(self.req_data, 'content')
        if not bug_id:
            return 0, 'bugId 为必传参数'
        if not content:
            return 0, 'content 为必传参数'
        return BugService.add_comment(self.session, bug_id, content, user_id)

    def bug_import(self, file_path, project_id, product_id=None, current_user_id=None):
        if not os.path.exists(file_path):
            return 0, '文件不存在'
        if not project_id:
            return 0, 'projectId 为必传参数'

        try:
            project_id_int = int(project_id)
            product_id_int = int(product_id) if product_id not in (None, '') else None
        except (TypeError, ValueError):
            return 0, '产品或项目参数格式不正确'

        project = self.session.query(Project).filter(Project.id == project_id_int, Project.is_delete == 0).first()
        if not project:
            return 0, '项目不存在或已删除'
        if product_id_int is not None and int(project.product_id or 0) != product_id_int:
            return 0, '项目不属于所选产品'
        product_id_int = product_id_int or int(project.product_id or 0)
        if not product_id_int:
            return 0, '项目未关联产品，无法导入 Bug'

        table, err = self._load_bug_import_table(file_path)
        if err:
            return 0, err
        headers = table['headers']
        rows = table['rows']

        # 平台模板(标题) + 禅道导出(Bug标题) 均支持
        title_col = self._header_col(headers, '标题', 'Bug标题', 'bug标题', 'title')
        if title_col is None:
            return 0, '缺少必要列: 标题 / Bug标题'

        is_zentao = self._is_zentao_bug_headers(headers)
        module_map = self._build_module_name_map(project_id_int)
        user_map = self._build_user_name_map()
        if current_user_id in (None, ''):
            current_user_id = getattr(g, 'current_user_id', None)
        success_count = 0
        fail_count = 0
        fail_messages = []

        for row_no, values in rows:
            try:
                title = self._value_by_headers(headers, values, '标题', 'Bug标题', 'bug标题', 'title')
                if not title:
                    if not self._row_values_have_value(values):
                        continue
                    fail_count += 1
                    fail_messages.append(f'第{row_no}行：标题为空')
                    continue

                reporter_id = self._parse_user_id(
                    self._value_by_headers(
                        headers, values, '创建人', '由谁创建', '报告人', '反馈者', 'reporter'
                    ),
                    user_map,
                ) or current_user_id
                if not reporter_id:
                    fail_count += 1
                    fail_messages.append(f'第{row_no}行：创建人为空，且当前登录用户不存在')
                    continue

                steps = self._value_by_headers(
                    headers, values, '复现步骤', '重现步骤', '步骤', 'steps'
                )
                description = self._value_by_headers(
                    headers, values, '描述', '问题描述', 'description', '关键词'
                )
                if not description and steps:
                    description = steps

                env = self._value_by_headers(headers, values, '环境', '测试环境', 'environment')
                if not env:
                    os_name = self._value_by_headers(headers, values, '操作系统')
                    browser = self._value_by_headers(headers, values, '浏览器')
                    env = ' / '.join([x for x in (os_name, browser) if x])

                resolve_version = self._clean_zentao_label(
                    self._value_by_headers(headers, values, '解决版本', '修复版本', 'resolve_version')
                )
                module_raw = self._clean_zentao_label(
                    self._value_by_headers(headers, values, '模块', '所属模块')
                )

                bug_key = BugService.generate_bug_key(self.session)
                bug = Bug(
                    bug_key=bug_key,
                    title=title[:256],
                    description=description or None,
                    bug_type=self._parse_bug_type(
                        self._value_by_headers(headers, values, '类型', 'Bug类型', 'bug_type')
                    ),
                    severity=self._parse_severity(
                        self._value_by_headers(headers, values, '严重程度', '严重级别', 'severity'),
                        is_zentao=is_zentao,
                    ),
                    priority=self._parse_priority(
                        self._value_by_headers(headers, values, '优先级', 'priority'),
                        is_zentao=is_zentao,
                    ),
                    status=self._parse_status(
                        self._value_by_headers(headers, values, '状态', 'Bug状态', 'status')
                    ),
                    assignee_id=self._parse_user_id(
                        self._value_by_headers(
                            headers, values, '当前指派', '指派给', '处理人', 'assignee'
                        ),
                        user_map,
                    ),
                    reporter_id=reporter_id,
                    product_id=product_id_int,
                    project_id=project_id_int,
                    module_id=self._parse_module_id(module_raw, module_map),
                    environment=(env[:64] if env else None),
                    steps=steps or None,
                    solution=self._value_by_headers(headers, values, '解决方案', 'solution') or None,
                    resolve_version=(resolve_version[:64] if resolve_version else None),
                    resolved_by=self._parse_user_id(
                        self._value_by_headers(
                            headers, values, '解决人', '解决者', 'resolved_by'
                        ),
                        user_map,
                    ),
                    reproduce_rate=self._parse_enum(
                        self._value_by_headers(headers, values, '复现率', 'reproduce_rate'),
                        {'必现': 1, '偶现': 2, '仅一次': 3, '难重现': 4, '高': 1, '低': 3, '无法复现': 4},
                        None,
                    ),
                    is_delete=0
                )
                self.session.add(bug)
                self.session.flush()
                success_count += 1
            except Exception as e:
                fail_count += 1
                fail_messages.append(f'第{row_no}行：导入失败 - {str(e)}')

        try:
            self.session.commit()
            msg = f'导入完成：成功{success_count}条，失败{fail_count}条'
            if fail_messages:
                msg += f'。失败详情：{"; ".join(fail_messages[:10])}'
                if len(fail_messages) > 10:
                    msg += f'...（共{len(fail_messages)}条）'
            return success_count, msg
        except Exception as e:
            self.session.rollback()
            return 0, f'提交失败：{str(e)}'

    def _load_bug_import_table(self, file_path):
        lower = str(file_path or '').lower()
        if lower.endswith('.csv'):
            return self._read_bug_import_csv(file_path)
        if lower.endswith('.xlsx'):
            return self._read_bug_import_xlsx(file_path)
        return None, '仅支持 xlsx / csv 文件'

    def _read_bug_import_xlsx(self, file_path):
        try:
            from openpyxl import load_workbook
        except ImportError:
            return None, '请先安装 openpyxl 依赖'

        wb = load_workbook(file_path, data_only=True)
        sheet = wb.active
        headers = {}
        max_col = sheet.max_column or 0
        for col in range(1, max_col + 1):
            header = self._normalize_cell_text(sheet.cell(row=1, column=col).value)
            if header:
                headers[header] = col - 1

        rows = []
        for row in range(2, (sheet.max_row or 1) + 1):
            values = [
                self._normalize_cell_text(sheet.cell(row=row, column=col).value)
                for col in range(1, max_col + 1)
            ]
            rows.append((row, values))
        return {'headers': headers, 'rows': rows}, None

    def _read_bug_import_csv(self, file_path):
        raw = None
        for encoding in ('utf-8-sig', 'utf-8', 'gbk', 'gb2312'):
            try:
                with open(file_path, 'r', encoding=encoding, newline='') as fp:
                    raw = fp.read()
                break
            except UnicodeDecodeError:
                continue
        if raw is None:
            return None, 'CSV 编码无法识别，请使用 UTF-8 或 GBK'

        # 禅道导出多为标准逗号分隔且含多行单元格，优先 excel 方言，失败再 sniff
        dialect = csv.excel
        sample = raw[:8192]
        if 'Bug标题' not in sample and 'Bug编号' not in sample:
            try:
                dialect = csv.Sniffer().sniff(sample, delimiters=',\t;')
            except csv.Error:
                dialect = csv.excel

        reader = csv.reader(io.StringIO(raw), dialect)
        try:
            header_row = next(reader)
        except StopIteration:
            return None, 'CSV 文件为空'

        headers = {}
        for idx, cell in enumerate(header_row):
            header = self._normalize_cell_text(cell)
            if header:
                headers[header] = idx

        rows = []
        for offset, row in enumerate(reader, start=2):
            values = [self._normalize_cell_text(cell) for cell in row]
            width = max(len(header_row), len(values))
            if len(values) < width:
                values.extend([''] * (width - len(values)))
            rows.append((offset, values))
        return {'headers': headers, 'rows': rows}, None

    @staticmethod
    def _normalize_cell_text(value):
        return str(value).strip() if value not in (None, '') else ''

    @staticmethod
    def _is_zentao_bug_headers(headers):
        keys = set(headers or {})
        return ('Bug编号' in keys) or ('重现步骤' in keys) or ('由谁创建' in keys and 'Bug标题' in keys)

    @staticmethod
    def _clean_zentao_label(value):
        text = str(value or '').strip()
        if not text:
            return ''
        # joymeet(#9) / 主干(#trunk) → joymeet / 主干
        text = re.sub(r'\(#.*?\)', '', text).strip()
        return text

    @staticmethod
    def _header_col(headers, *names):
        for name in names:
            if name in headers:
                return headers[name]
        return None

    def _value_by_headers(self, headers, values, *names):
        col = self._header_col(headers, *names)
        if col is None or col < 0 or col >= len(values):
            return ''
        return values[col] or ''

    @staticmethod
    def _row_values_have_value(values):
        return any(v not in (None, '') for v in (values or []))

    def _parse_bug_type(self, value):
        mapping = {
            '功能': 1, '功能缺陷': 1, '代码错误': 1,
            'UI问题': 2, 'UI': 2,
            '性能': 3, '性能问题': 3,
            '安全': 4, '安全漏洞': 4,
            '兼容性问题': 5, '兼容性': 5,
            '前端bug': 6, '前端代码错误': 6, '前端': 6,
            '后端bug': 7, '后端代码错误': 7, '后端': 7, '接口': 7,
            '配置问题': 8, '配置': 8,
            '产品设计缺陷': 9, '设计如此': 9, '设计缺陷': 9,
            '产品优化': 10, '优化': 10,
            '其他': 11,
        }
        return self._parse_enum(value, mapping, 1)

    def _parse_severity(self, value, is_zentao=False):
        # 与前端 SEVERITY_MAP 对齐：1致命 2严重 3中等 4轻微；禅道同为 1-4
        mapping = {
            '致命': 1, '严重': 2, '中等': 3, '一般': 3, '轻微': 4, '提示': 4,
        }
        text = str(value or '').strip()
        if not text:
            return 3
        if text in mapping:
            return mapping[text]
        if text.isdigit():
            num = int(text)
            if is_zentao and 1 <= num <= 4:
                return num
            if 1 <= num <= 4:
                return num
            if 0 <= num <= 3:
                return num + 1
        return 3

    def _parse_priority(self, value, is_zentao=False):
        # 与前端 PRIORITY_MAP 对齐：1高 2中 3低
        mapping = {
            '高': 1, '中': 2, '低': 3,
            'P0': 1, 'P1': 1, 'P2': 2, 'P3': 3,
            '紧急': 1, '最高': 1,
        }
        text = str(value or '').strip()
        if not text:
            return 2
        upper = text.upper()
        if text in mapping:
            return mapping[text]
        if upper in mapping:
            return mapping[upper]
        if text.isdigit():
            num = int(text)
            if is_zentao:
                # 禅道 1最高 2高 3中 4低 → 平台 1/1/2/3
                return {1: 1, 2: 1, 3: 2, 4: 3}.get(num, 2)
            if 1 <= num <= 3:
                return num
            if 0 <= num <= 3:
                return {0: 1, 1: 1, 2: 2, 3: 3}.get(num, 2)
        return 2

    def _parse_status(self, value):
        # 与前端 STATUS_MAP 对齐
        mapping = {
            '新建': 0, '待处理': 1, '进行中': 2, '处理中': 2,
            '已解决': 3, '已关闭': 4, '已拒绝': 5, '重新打开': 1,
            '激活': 1, 'active': 1, 'closed': 4, 'resolved': 3,
        }
        return self._parse_enum(value, mapping, 0)

    def _build_module_name_map(self, project_id):
        modules = self.session.query(Module).filter(Module.project_id == project_id, Module.is_delete == 0).all()
        result = {}
        for module in modules:
            if module.name:
                result.setdefault(module.name.strip(), module.id)
            if module.path:
                result.setdefault(module.path.strip('/'), module.id)
                result.setdefault(module.path.strip(), module.id)
        return result

    def _build_user_name_map(self):
        users = self.session.query(User).filter(User.is_delete == 0).all()
        result = {}
        for user in users:
            if user.id is not None:
                result[str(user.id)] = user.id
            for attr in ('real_name', 'username', 'name'):
                value = getattr(user, attr, None)
                if value:
                    result[str(value).strip()] = user.id
        return result

    @staticmethod
    def _parse_enum(value, mapping, default):
        text = str(value or '').strip()
        if not text:
            return default
        if text in mapping:
            return mapping[text]
        upper_text = text.upper()
        if upper_text in mapping:
            return mapping[upper_text]
        return int(text) if text.isdigit() else default

    @staticmethod
    def _parse_user_id(value, user_map):
        text = str(value or '').strip()
        if not text:
            return None
        lower = text.lower()
        if lower in ('closed', 'active', 'system', 'guest'):
            return None
        if text in user_map:
            return user_map[text]
        # 禅道常见「姓名-角色」
        if '-' in text:
            base = text.split('-', 1)[0].strip()
            if base and base in user_map:
                return user_map[base]
        if text.isdigit():
            return int(text)
        return None

    @staticmethod
    def _parse_module_id(value, module_map):
        text = str(value or '').strip().strip('/')
        if not text:
            return None
        if text in module_map:
            return module_map[text]
        cleaned = re.sub(r'\(#.*?\)', '', text).strip().strip('/')
        if cleaned and cleaned in module_map:
            return module_map[cleaned]
        return int(text) if text.isdigit() else None

    def bug_stats(self):
        product_id = self._get(self.req_data, 'productId', 'product_id')
        project_id = self._get(self.req_data, 'projectId', 'project_id')
        return BugService.get_stats(self.session, product_id, project_id)
