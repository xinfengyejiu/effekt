# encoding: UTF-8
"""接口自动化工作室：多文档源导入 → 在线调试 → 步骤资产。"""
from __future__ import unicode_literals

import json
import logging
import re
import time
from urllib.parse import urljoin, urlparse

import requests

from pathlib import Path

from app.api.model.apiAutoModel import ApiAutoAsset, ApiAutoOperation, ApiAutoSession, ApiAutoStep
from app.api.model.mockModel import MockDocument, MockInterface
from app.api.model.caseModel import TestCase
from app.api.service.mockParserService import MockParserService
from app.api.service.mockService import MockService

logger = logging.getLogger(__name__)

WEB_AUTOTEST_ROOT = Path(__file__).resolve().parents[3] / 'web-autotest'
API_AUTOTEST_SUBDIR = 'api'

_MAX_RESP_BYTES = 1024 * 1024
_BLOCKED_HOST_PATTERNS = (
    r'^localhost$',
    r'^127\.',
    r'^0\.0\.0\.0$',
    r'^10\.',
    r'^192\.168\.',
    r'^172\.(1[6-9]|2[0-9]|3[0-1])\.',
    r'^169\.254\.',
    r'^::1$',
    r'^fc00:',
    r'^fe80:',
)


def _camel_session(row, case=None, extra=None):
    data = {
        'sessionId': row.id,
        'projectId': row.project_id,
        'caseId': row.case_id,
        'sourceType': row.source_type,
        'sourceRef': row.source_ref,
        'baseUrl': row.base_url or '',
        'authConfig': row.auth_config or {},
        'fetchAuth': row.fetch_auth or {},
        'model': row.model,
        'prompt': row.prompt,
        'status': row.status,
        'meta': row.meta or {},
    }
    if case is not None:
        data['caseTitle'] = case.title
        data['caseKey'] = case.case_key
        data['caseSteps'] = case.steps
        data['expectedResults'] = case.expected_results
    if extra:
        data.update(extra)
    return data


def _camel_operation(row):
    return {
        'id': row.id,
        'sessionId': row.session_id,
        'name': row.name,
        'method': row.method,
        'path': row.path,
        'tag': row.tag or '',
        'description': row.description or '',
        'headersSchema': row.headers_schema or [],
        'querySchema': row.query_schema or [],
        'bodySchema': row.body_schema or {},
        'responseSchema': row.response_schema or {},
    }


def _camel_step(row):
    return {
        'id': row.id,
        'sessionId': row.session_id,
        'seq': row.seq,
        'name': row.name,
        'method': row.method,
        'path': row.path,
        'headers': row.headers or {},
        'query': row.query or {},
        'body': row.body,
        'bodyType': row.body_type or 'json',
        'extracts': row.extracts or [],
        'asserts': row.asserts or [],
        'source': row.source,
        'operationId': row.operation_id,
        'debugResult': row.debug_result or {},
    }


def _example_from_schema(schema):
    """从简化 schema 生成可编辑示例值。"""
    if not isinstance(schema, dict):
        return {}
    if schema.get('type') == 'array':
        item = _example_from_schema(schema.get('items') or {})
        return [item] if item != {} else []
    if schema.get('type') == 'object' or schema.get('properties'):
        props = schema.get('properties') or {}
        out = {}
        for key, val in props.items():
            out[key] = _example_from_schema(val) if isinstance(val, dict) else val
        return out
    if 'example' in schema and schema.get('example') is not None:
        return schema.get('example')
    enum = schema.get('enum') or []
    if enum:
        return enum[0]
    t = (schema.get('type') or 'string').lower()
    if t in ('integer', 'number'):
        return 0
    if t == 'boolean':
        return False
    return ''


def _fields_to_map(fields):
    out = {}
    for item in fields or []:
        if not isinstance(item, dict):
            continue
        name = item.get('name')
        if not name:
            continue
        if item.get('example') is not None:
            out[name] = item.get('example')
        else:
            out[name] = ''
    return out


def _host_blocked(url, allow_private=False):
    if allow_private:
        return False
    try:
        host = (urlparse(url).hostname or '').lower()
    except Exception:
        return True
    if not host:
        return True
    for pat in _BLOCKED_HOST_PATTERNS:
        if re.search(pat, host, re.I):
            return True
    return False


_VAR_PATTERN = re.compile(r'\{\{\s*([a-zA-Z_][\w]*)\s*\}\}')


def _jsonpath_get(data, expr):
    """极简 JSONPath：支持 $.a.b / $.a[0].b / a.b"""
    if expr is None:
        return None
    path = str(expr).strip()
    if path.startswith('$.'):
        path = path[2:]
    elif path.startswith('$'):
        path = path[1:].lstrip('.')
    if not path:
        return data
    cur = data
    for part in path.split('.'):
        if cur is None:
            return None
        m = re.match(r'^([^\[]+)(\[(\d+)\])?$', part)
        if not m:
            return None
        key = m.group(1)
        idx = m.group(3)
        if isinstance(cur, dict):
            cur = cur.get(key)
        else:
            return None
        if idx is not None:
            try:
                cur = cur[int(idx)]
            except Exception:
                return None
    return cur


def _substitute_vars(obj, variables):
    """递归替换字符串中的 {{var}}。"""
    if obj is None:
        return None
    if isinstance(obj, str):
        def repl(m):
            name = m.group(1)
            if name in (variables or {}):
                val = variables.get(name)
                return '' if val is None else str(val)
            return m.group(0)
        return _VAR_PATTERN.sub(repl, obj)
    if isinstance(obj, list):
        return [_substitute_vars(x, variables) for x in obj]
    if isinstance(obj, dict):
        return {k: _substitute_vars(v, variables) for k, v in obj.items()}
    return obj


def _run_asserts(asserts, status_code, body):
    results = []
    all_ok = True
    for item in asserts or []:
        if not isinstance(item, dict):
            continue
        atype = str(item.get('type') or 'status').lower()
        ok = False
        detail = ''
        if atype == 'status':
            expected = item.get('expected', 200)
            try:
                ok = int(status_code) == int(expected)
            except Exception:
                ok = False
            detail = 'status {} == {}'.format(status_code, expected)
        elif atype == 'jsonpath':
            expr = item.get('expr') or item.get('path') or ''
            op = str(item.get('op') or 'eq').lower()
            expected = item.get('expected')
            actual = _jsonpath_get(body, expr)
            if op == 'exists':
                ok = actual is not None
                detail = '{} exists -> {}'.format(expr, ok)
            elif op == 'contains':
                ok = expected is not None and actual is not None and str(expected) in str(actual)
                detail = '{} contains {!r} (actual={!r})'.format(expr, expected, actual)
            else:
                ok = actual == expected or str(actual) == str(expected)
                detail = '{} {} {!r} (actual={!r})'.format(expr, op, expected, actual)
        else:
            detail = 'unsupported assert type {}'.format(atype)
            ok = False
        results.append({'type': atype, 'ok': ok, 'detail': detail, 'raw': item})
        if not ok:
            all_ok = False
    return all_ok, results


def _apply_extracts(extracts, body, headers=None):
    vars_out = {}
    for item in extracts or []:
        if not isinstance(item, dict):
            continue
        name = str(item.get('name') or '').strip()
        if not name:
            continue
        src = str(item.get('from') or 'body').lower()
        expr = item.get('expr') or item.get('path') or ''
        if src == 'header' or src == 'headers':
            val = None
            if isinstance(headers, dict):
                val = headers.get(expr) or headers.get(str(expr).lower())
        else:
            val = _jsonpath_get(body, expr)
        vars_out[name] = val
    return vars_out


class ApiAutoService(object):

    @staticmethod
    def _get_session(session, session_id, project_id=None):
        q = session.query(ApiAutoSession).filter(
            ApiAutoSession.id == int(session_id),
            ApiAutoSession.is_delete == 0,
        )
        if project_id not in (None, ''):
            q = q.filter(ApiAutoSession.project_id == int(project_id))
        return q.first()

    @staticmethod
    def _next_seq(session, session_id):
        last = session.query(ApiAutoStep).filter(
            ApiAutoStep.session_id == int(session_id),
            ApiAutoStep.is_delete == 0,
        ).order_by(ApiAutoStep.seq.desc()).first()
        return (last.seq + 1) if last else 1

    @staticmethod
    def create_session(session, body, user_id=None):
        project_id = (body or {}).get('projectId') or (body or {}).get('project_id')
        case_id = (body or {}).get('caseId') or (body or {}).get('case_id')
        if not project_id or not case_id:
            return None, 'projectId、caseId 必填'
        case = session.query(TestCase).filter(
            TestCase.id == int(case_id),
            TestCase.project_id == int(project_id),
            TestCase.is_delete == 0,
        ).first()
        if not case:
            return None, '用例不存在或不属于当前项目'
        source_type = str((body or {}).get('sourceType') or (body or {}).get('source_type') or 'openapi').lower()
        if source_type == 'swagger':
            source_type = 'openapi'
        base_url = ApiAutoService._normalize_base_url(
            (body or {}).get('baseUrl') or (body or {}).get('base_url') or ''
        )
        source_ref = (body or {}).get('sourceRef') or (body or {}).get('source_ref') or (body or {}).get('url') or ''
        if source_type == 'mock_document':
            source_ref = str((body or {}).get('mockDocumentId') or (body or {}).get('mock_document_id') or source_ref or '')
        if not base_url and source_ref and str(source_ref).startswith('http'):
            base_url = ApiAutoService._origin_base_url(source_ref)
        row = ApiAutoSession(
            project_id=int(project_id),
            case_id=int(case_id),
            source_type=source_type,
            source_ref=str(source_ref or '')[:2048] or None,
            base_url=base_url or '',
            auth_config=(body or {}).get('authConfig') or (body or {}).get('auth_config') or {},
            fetch_auth=(body or {}).get('fetchAuth') or (body or {}).get('fetch_auth') or {},
            model=((body or {}).get('model') or '').strip() or None,
            prompt=((body or {}).get('prompt') or '').strip() or None,
            status='open',
            meta={
                'caseTitle': case.title,
                'caseKey': case.case_key,
                'rawContent': (body or {}).get('raw') or (body or {}).get('content'),
            },
            created_by=int(user_id) if user_id not in (None, '') else None,
        )
        session.add(row)
        session.commit()
        # 若已带文档源，立即导入
        if source_type == 'mock_document' or source_ref or (body or {}).get('raw') or (body or {}).get('content'):
            data, err = ApiAutoService.import_doc(session, row.id, body or {}, project_id=project_id)
            if err:
                # 会话已建，导入失败仍返回会话，前端可重试
                detail, _ = ApiAutoService.session_detail(session, row.id, project_id)
                if detail:
                    detail['importError'] = err
                    return detail, ''
                return None, err
            return data, ''
        return ApiAutoService.session_detail(session, row.id, project_id)

    @staticmethod
    def session_detail(session, session_id, project_id=None):
        row = ApiAutoService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        case = session.query(TestCase).filter(TestCase.id == row.case_id).first()
        steps = session.query(ApiAutoStep).filter(
            ApiAutoStep.session_id == row.id,
            ApiAutoStep.is_delete == 0,
        ).order_by(ApiAutoStep.seq.asc()).all()
        op_count = session.query(ApiAutoOperation).filter(
            ApiAutoOperation.session_id == row.id,
            ApiAutoOperation.is_delete == 0,
        ).count()
        return _camel_session(row, case, {
            'steps': [_camel_step(s) for s in steps],
            'operationCount': op_count,
        }), ''

    @staticmethod
    def list_mock_documents(session, project_id):
        if not project_id:
            return None, 'projectId 必填'
        rows = session.query(MockDocument).filter(
            MockDocument.project_id == int(project_id),
            MockDocument.is_delete == 0,
        ).order_by(MockDocument.id.desc()).limit(100).all()
        return {
            'list': [{
                'id': r.id,
                'name': r.name,
                'sourceType': r.source_type,
                'source': r.source,
            } for r in rows]
        }, ''

    @staticmethod
    def import_doc(session, session_id, body, project_id=None):
        row = ApiAutoService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        source_type = str(
            (body or {}).get('sourceType') or (body or {}).get('source_type') or row.source_type or 'openapi'
        ).lower()
        if source_type == 'swagger':
            source_type = 'openapi'
        parse_type = source_type
        if source_type in ('openapi', 'apifox'):
            parse_type = 'openapi'
        interfaces = []
        issues = []
        source_ref = row.source_ref
        allow_private = bool((body or {}).get('allowPrivate') or (row.meta or {}).get('allowPrivate'))

        if source_type == 'mock_document':
            doc_id = (body or {}).get('mockDocumentId') or (body or {}).get('mock_document_id') or row.source_ref
            if not doc_id:
                return None, '请选择 Mock 文档'
            doc = session.query(MockDocument).filter(
                MockDocument.id == int(doc_id),
                MockDocument.project_id == row.project_id,
                MockDocument.is_delete == 0,
            ).first()
            if not doc:
                return None, 'Mock 文档不存在'
            source_ref = str(doc.id)
            ifaces = session.query(MockInterface).filter(
                MockInterface.document_id == doc.id,
                MockInterface.is_delete == 0,
            ).all()
            for it in ifaces:
                interfaces.append({
                    'name': it.name,
                    'path': it.path,
                    'method': it.method,
                    'description': it.description or '',
                    'headers': json.loads(it.headers_schema) if isinstance(it.headers_schema, str) else (it.headers_schema or []),
                    'query': json.loads(it.query_schema) if isinstance(it.query_schema, str) else (it.query_schema or []),
                    'body': json.loads(it.body_schema) if isinstance(it.body_schema, str) else (it.body_schema or {}),
                    'response': json.loads(it.response_schema) if isinstance(it.response_schema, str) else (it.response_schema or {}),
                    'sourceType': 'mock_document',
                    'tag': '',
                    'raw': {},
                })
        else:
            raw = (body or {}).get('raw') or (body or {}).get('content')
            url = (body or {}).get('url') or (body or {}).get('sourceRef') or row.source_ref
            fetch_auth = (body or {}).get('fetchAuth') or (body or {}).get('fetch_auth') or row.fetch_auth or {}
            if raw in (None, '') and url:
                if _host_blocked(url, allow_private=allow_private):
                    return None, '文档地址主机受限（内网/本机）。如确需访问请开启 allowPrivate 或改用粘贴 JSON'
                content, fetch_err = ApiAutoService._fetch_doc(url, fetch_auth)
                if fetch_err:
                    return None, fetch_err
                raw = content
                source_ref = url
            if raw in (None, ''):
                return None, '请提供文档 URL 或粘贴 JSON 内容'
            if isinstance(raw, (dict, list)):
                content = raw
            else:
                content = raw
            interfaces, issues = MockParserService.parse(parse_type, content, source_ref)
            if not interfaces and issues:
                msg = issues[0].get('error_message') or '文档解析失败'
                return None, msg

        # 替换旧操作列表
        session.query(ApiAutoOperation).filter(
            ApiAutoOperation.session_id == row.id,
            ApiAutoOperation.is_delete == 0,
        ).update({'is_delete': 1})
        for item in interfaces:
            tag = ''
            raw_op = item.get('raw') or {}
            if isinstance(raw_op, dict):
                tags = raw_op.get('tags') or []
                if tags:
                    tag = str(tags[0])
            op = ApiAutoOperation(
                session_id=row.id,
                name=item.get('name') or '{} {}'.format(item.get('method'), item.get('path')),
                method=str(item.get('method') or 'GET').upper(),
                path=str(item.get('path') or ''),
                tag=tag or item.get('tag') or '',
                description=item.get('description') or '',
                headers_schema=item.get('headers') or [],
                query_schema=item.get('query') or [],
                body_schema=item.get('body') or {},
                response_schema=item.get('response') or {},
                raw_schema=item.get('raw') or item,
            )
            session.add(op)

        base_url = ApiAutoService._normalize_base_url(
            (body or {}).get('baseUrl') or (body or {}).get('base_url') or row.base_url or ''
        )
        # Base URL 未填时，用文档地址的 origin 兜底（不要用 /docs 当调试 host 路径）
        if not base_url and source_ref and str(source_ref).startswith('http'):
            base_url = ApiAutoService._origin_base_url(source_ref)
        row.source_type = source_type
        row.source_ref = str(source_ref or '')[:2048] or None
        if base_url:
            row.base_url = base_url
        if (body or {}).get('fetchAuth') or (body or {}).get('fetch_auth'):
            row.fetch_auth = (body or {}).get('fetchAuth') or (body or {}).get('fetch_auth')
        meta = dict(row.meta or {})
        meta['importIssues'] = issues[:20]
        meta['importedAt'] = int(time.time())
        meta.pop('rawContent', None)
        row.meta = meta
        row.status = 'ready'
        session.commit()
        detail, err = ApiAutoService.session_detail(session, row.id, project_id)
        if err:
            return None, err
        detail['imported'] = len(interfaces)
        detail['issues'] = issues[:10]
        return detail, ''

    @staticmethod
    def _doc_url_candidates(url):
        """把 Swagger UI 地址展开成可能的 OpenAPI JSON 地址。"""
        raw = str(url or '').strip()
        if not raw:
            return []
        out = [raw]
        normalized = raw.rstrip('/')
        # FastAPI / Starlette 常见：/docs → /openapi.json；/redoc 同理
        suffixes = (
            ('/docs', '/openapi.json'),
            ('/redoc', '/openapi.json'),
            ('/swagger-ui.html', '/v2/api-docs'),
            ('/swagger-ui/index.html', '/v2/api-docs'),
            ('/swagger/index.html', '/v2/api-docs'),
        )
        for old, new in suffixes:
            if normalized.lower().endswith(old):
                candidate = normalized[: -len(old)] + new
                if candidate not in out:
                    out.append(candidate)
                # 带前缀的 FastAPI：/api/v1/docs → /api/v1/openapi.json 已覆盖；再试根路径
                root = '{uri.scheme}://{uri.netloc}/openapi.json'.format(uri=urlparse(normalized))
                if root not in out:
                    out.append(root)
        if '/api-docs' not in normalized and normalized.endswith('/v3/api-docs') is False:
            # SpringDoc 常见
            spring = normalized
            if '/docs' in spring:
                pass
            else:
                for extra in ('/v3/api-docs', '/v2/api-docs'):
                    try:
                        base = '{uri.scheme}://{uri.netloc}'.format(uri=urlparse(normalized))
                        cand = base + extra
                        if cand not in out:
                            out.append(cand)
                    except Exception:
                        pass
        return out

    @staticmethod
    def _origin_base_url(url):
        try:
            parsed = urlparse(str(url or '').strip())
            if parsed.scheme and parsed.netloc:
                return '{}://{}'.format(parsed.scheme, parsed.netloc)
        except Exception:
            pass
        return ''

    @staticmethod
    def _normalize_base_url(url):
        """去掉误填的文档页路径，只保留网关 origin，避免拼出 /docs/业务path。"""
        raw = str(url or '').strip().rstrip('/')
        if not raw:
            return ''
        if not (raw.startswith('http://') or raw.startswith('https://')):
            return raw
        lowered = raw.lower()
        path = (urlparse(raw).path or '').lower()
        doc_markers = (
            '/docs', '/redoc', 'swagger-ui', 'openapi.json', 'swagger.json',
            '/v3/api-docs', '/v2/api-docs',
        )
        if any(m in lowered or m in path for m in doc_markers):
            return ApiAutoService._origin_base_url(raw) or raw
        return raw

    @staticmethod
    def _apply_path_params(path, query=None, body=None):
        """把 path 里的 {id} 用 query/body 同名字段替换，并从未使用的 query 中移除。"""
        path = str(path or '')
        query = dict(query or {})
        values = {}
        if isinstance(body, dict):
            values.update({str(k): body.get(k) for k in body.keys()})
        values.update({str(k): query.get(k) for k in query.keys()})

        def repl(match):
            key = match.group(1)
            if key in values and values.get(key) not in (None, ''):
                query.pop(key, None)
                return str(values.get(key))
            return match.group(0)

        new_path = re.sub(r'\{([^{}/]+)\}', repl, path)
        return new_path, query

    @staticmethod
    def _fetch_one(url, headers, timeout=30):
        """直连拉取（禁用系统代理），SSL 失败时降级 verify=False。"""
        proxies = {'http': None, 'https': None}
        last_err = None
        for verify in (True, False):
            try:
                resp = requests.get(
                    url,
                    headers=headers,
                    timeout=timeout,
                    verify=verify,
                    proxies=proxies,
                    allow_redirects=True,
                )
                resp.raise_for_status()
                return resp, ''
            except requests.exceptions.ProxyError as exc:
                last_err = '代理连接失败（已尝试直连仍失败）: {}'.format(exc)
            except requests.exceptions.SSLError as exc:
                last_err = 'HTTPS 证书校验失败: {}'.format(exc)
                continue
            except requests.exceptions.ConnectionError as exc:
                last_err = '无法连接文档地址（网络不通或 DNS/防火墙拦截）: {}'.format(exc)
            except requests.exceptions.Timeout:
                last_err = '拉取超时（{}s）'.format(timeout)
            except requests.exceptions.HTTPError as exc:
                resp = getattr(exc, 'response', None)
                code = resp.status_code if resp is not None else '?'
                last_err = 'HTTP {}，请确认地址可访问且不需登录，或填写拉取 Token'.format(code)
            except Exception as exc:
                last_err = str(exc)
            break
        return None, last_err or '拉取失败'

    @staticmethod
    def _parse_fetched_response(resp):
        content_type = (resp.headers.get('Content-Type') or '').lower()
        text = resp.text or ''
        head = text[:500].lower()
        if 'text/html' in content_type or '<html' in head or '<!doctype html' in head:
            return None, (
                '拉取到的是 HTML 页面（多为 Swagger UI），不是接口定义 JSON。'
                '请改用 OpenAPI JSON 地址，例如把 /docs 换成 /openapi.json，或导出 JSON 后粘贴导入。'
            )
        if 'json' in content_type or text.strip().startswith(('{', '[')):
            try:
                return resp.json(), ''
            except Exception:
                return text, ''
        return None, '返回内容不是 JSON，请确认是 OpenAPI/YApi 导出地址'

    @staticmethod
    def _fetch_doc(url, fetch_auth=None):
        fetch_auth = fetch_auth or {}
        headers = {
            'Accept': 'application/json,text/plain,*/*',
            'User-Agent': 'Effekt-ApiAuto/1.0',
        }
        token = fetch_auth.get('token') or fetch_auth.get('Token')
        if token:
            headers['Authorization'] = token if str(token).lower().startswith('bearer ') else 'Bearer {}'.format(token)
        extra = fetch_auth.get('headers') or {}
        if isinstance(extra, dict):
            headers.update({str(k): str(v) for k, v in extra.items()})

        candidates = ApiAutoService._doc_url_candidates(url)
        errors = []
        for cand in candidates:
            resp, err = ApiAutoService._fetch_one(cand, headers)
            if err:
                errors.append('{} -> {}'.format(cand, err))
                continue
            content, perr = ApiAutoService._parse_fetched_response(resp)
            if perr:
                errors.append('{} -> {}'.format(cand, perr))
                continue
            return content, ''
        hint = (
            '拉取接口文档失败。常见原因：1) 填的是 /docs 页面而非 /openapi.json；'
            '2) 本机代理/网络不通；3) 需要登录 Token。'
        )
        detail = errors[0] if errors else '未知错误'
        return None, '{} 详情：{}'.format(hint, detail)

    @staticmethod
    def list_operations(session, session_id, project_id=None, keyword=None, tag=None, page_no=1, page_size=50):
        row = ApiAutoService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        q = session.query(ApiAutoOperation).filter(
            ApiAutoOperation.session_id == row.id,
            ApiAutoOperation.is_delete == 0,
        )
        if keyword:
            kw = '%{}%'.format(str(keyword).strip())
            q = q.filter(
                (ApiAutoOperation.name.ilike(kw))
                | (ApiAutoOperation.path.ilike(kw))
                | (ApiAutoOperation.method.ilike(kw))
            )
        if tag:
            q = q.filter(ApiAutoOperation.tag == str(tag))
        total = q.count()
        page_no = max(1, int(page_no or 1))
        page_size = min(200, max(1, int(page_size or 50)))
        rows = q.order_by(ApiAutoOperation.id.asc()).offset((page_no - 1) * page_size).limit(page_size).all()
        tags = session.query(ApiAutoOperation.tag).filter(
            ApiAutoOperation.session_id == row.id,
            ApiAutoOperation.is_delete == 0,
            ApiAutoOperation.tag != '',
            ApiAutoOperation.tag.isnot(None),
        ).distinct().all()
        return {
            'list': [_camel_operation(r) for r in rows],
            'total': total,
            'pageNo': page_no,
            'pageSize': page_size,
            'tags': sorted({t[0] for t in tags if t and t[0]}),
        }, ''

    @staticmethod
    def add_steps_from_operations(session, session_id, operation_ids, project_id=None):
        row = ApiAutoService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        if not operation_ids:
            return None, '请选择接口'
        ops = session.query(ApiAutoOperation).filter(
            ApiAutoOperation.session_id == row.id,
            ApiAutoOperation.is_delete == 0,
            ApiAutoOperation.id.in_([int(x) for x in operation_ids]),
        ).all()
        if not ops:
            return None, '未找到选中的接口'
        created = []
        for op in ops:
            seq = ApiAutoService._next_seq(session, row.id)
            step = ApiAutoStep(
                session_id=row.id,
                seq=seq,
                name=op.name,
                method=op.method,
                path=op.path,
                headers=_fields_to_map(op.headers_schema),
                query=_fields_to_map(op.query_schema),
                body=_example_from_schema(op.body_schema or {}),
                body_type='json',
                extracts=[],
                asserts=[{'type': 'status', 'expected': 200}],
                source=row.source_type or 'doc',
                operation_id=op.id,
                debug_result={},
            )
            session.add(step)
            session.flush()
            created.append(_camel_step(step))
        session.commit()
        return {'list': created}, ''

    @staticmethod
    def add_manual_step(session, session_id, payload, project_id=None):
        row = ApiAutoService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        method = str((payload or {}).get('method') or 'GET').upper()
        path = str((payload or {}).get('path') or '').strip()
        if not path:
            return None, 'path 必填'
        seq = ApiAutoService._next_seq(session, row.id)
        step = ApiAutoStep(
            session_id=row.id,
            seq=seq,
            name=(payload or {}).get('name') or '{} {}'.format(method, path),
            method=method,
            path=path,
            headers=(payload or {}).get('headers') or {},
            query=(payload or {}).get('query') or {},
            body=(payload or {}).get('body'),
            body_type=(payload or {}).get('bodyType') or 'json',
            extracts=(payload or {}).get('extracts') or [],
            asserts=(payload or {}).get('asserts') or [{'type': 'status', 'expected': 200}],
            source='manual',
            debug_result={},
        )
        session.add(step)
        session.commit()
        return {'step': _camel_step(step)}, ''

    @staticmethod
    def update_step(session, session_id, step_id, payload, project_id=None):
        row = ApiAutoService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        step = session.query(ApiAutoStep).filter(
            ApiAutoStep.id == int(step_id),
            ApiAutoStep.session_id == row.id,
            ApiAutoStep.is_delete == 0,
        ).first()
        if not step:
            return None, '步骤不存在'
        payload = payload or {}
        for field, attr in (
            ('name', 'name'),
            ('method', 'method'),
            ('path', 'path'),
            ('headers', 'headers'),
            ('query', 'query'),
            ('body', 'body'),
            ('bodyType', 'body_type'),
            ('extracts', 'extracts'),
            ('asserts', 'asserts'),
        ):
            if field in payload:
                val = payload.get(field)
                if field == 'method' and val:
                    val = str(val).upper()
                setattr(step, attr, val)
        session.commit()
        return {'step': _camel_step(step)}, ''

    @staticmethod
    def delete_step(session, session_id, step_id, project_id=None):
        row = ApiAutoService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        step = session.query(ApiAutoStep).filter(
            ApiAutoStep.id == int(step_id),
            ApiAutoStep.session_id == row.id,
            ApiAutoStep.is_delete == 0,
        ).first()
        if not step:
            return None, '步骤不存在'
        step.is_delete = 1
        session.commit()
        return {'ok': True}, ''

    @staticmethod
    def move_step(session, session_id, step_id, direction, project_id=None):
        row = ApiAutoService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        steps = session.query(ApiAutoStep).filter(
            ApiAutoStep.session_id == row.id,
            ApiAutoStep.is_delete == 0,
        ).order_by(ApiAutoStep.seq.asc()).all()
        idx = None
        for i, s in enumerate(steps):
            if int(s.id) == int(step_id):
                idx = i
                break
        if idx is None:
            return None, '步骤不存在'
        direction = str(direction or '').lower()
        swap_idx = idx - 1 if direction in ('up', 'prev', '-1') else idx + 1
        if swap_idx < 0 or swap_idx >= len(steps):
            return {'list': [_camel_step(s) for s in steps]}, ''
        a, b = steps[idx], steps[swap_idx]
        a.seq, b.seq = b.seq, a.seq
        session.commit()
        steps = sorted(steps, key=lambda x: x.seq)
        return {'list': [_camel_step(s) for s in steps]}, ''

    @staticmethod
    def update_session(session, session_id, payload, project_id=None):
        row = ApiAutoService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        payload = payload or {}
        if 'baseUrl' in payload or 'base_url' in payload:
            raw_base = str(payload.get('baseUrl') if 'baseUrl' in payload else payload.get('base_url') or '')
            row.base_url = ApiAutoService._normalize_base_url(raw_base)
        if 'authConfig' in payload or 'auth_config' in payload:
            row.auth_config = payload.get('authConfig') if 'authConfig' in payload else payload.get('auth_config')
        session.commit()
        return ApiAutoService.session_detail(session, row.id, project_id)

    @staticmethod
    def debug_request(session, session_id, payload, project_id=None):
        row = ApiAutoService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        payload = payload or {}
        step = None
        step_id = payload.get('stepId') or payload.get('step_id')
        if step_id:
            step = session.query(ApiAutoStep).filter(
                ApiAutoStep.id == int(step_id),
                ApiAutoStep.session_id == row.id,
                ApiAutoStep.is_delete == 0,
            ).first()
            if not step:
                return None, '步骤不存在'
            # 表单字段优先（前端调试台当前编辑值）
            method = str(payload.get('method') or step.method or 'GET').upper()
            path = str(payload.get('path') if payload.get('path') is not None else step.path or '').strip()
            headers = payload.get('headers') if 'headers' in payload else dict(step.headers or {})
            query = payload.get('query') if 'query' in payload else dict(step.query or {})
            body = payload.get('body') if 'body' in payload else step.body
        else:
            method = str(payload.get('method') or 'GET').upper()
            path = str(payload.get('path') or '').strip()
            headers = payload.get('headers') or {}
            query = payload.get('query') or {}
            body = payload.get('body')
            if not path:
                return None, 'path 必填'

        base_url = ApiAutoService._normalize_base_url(
            payload.get('baseUrl') or row.base_url or ''
        )
        # 若仍误填文档页，尝试用文档源 origin
        if not base_url or any(x in base_url.lower() for x in ('/docs', '/redoc')):
            fallback = ApiAutoService._origin_base_url(row.source_ref or row.base_url or '')
            if fallback:
                base_url = fallback
        if base_url and base_url != (row.base_url or ''):
            row.base_url = base_url
            session.flush()

        if not base_url:
            return None, '请先填写 Base URL（填网关根地址，如 https://einseo.best-envision.com，不要填 /docs）'
        if not (base_url.startswith('http://') or base_url.startswith('https://')):
            return None, 'Base URL 需以 http:// 或 https:// 开头'
        allow_private = bool(payload.get('allowPrivate') or (row.meta or {}).get('allowPrivate'))
        if _host_blocked(base_url, allow_private=allow_private):
            return None, '调试地址主机受限（内网/本机）。确认安全后可传 allowPrivate=true'

        # 会话变量 + 前置步骤提取
        meta = dict(row.meta or {})
        variables = dict(meta.get('vars') or {})
        if step is not None:
            prev_steps = session.query(ApiAutoStep).filter(
                ApiAutoStep.session_id == row.id,
                ApiAutoStep.is_delete == 0,
                ApiAutoStep.seq < step.seq,
            ).order_by(ApiAutoStep.seq.asc()).all()
            for ps in prev_steps:
                dbg = ps.debug_result or {}
                extracted = dbg.get('extractedVars') or {}
                if isinstance(extracted, dict):
                    variables.update(extracted)

        # 调试台临时 overrides
        if isinstance(payload.get('variables'), dict):
            variables.update(payload.get('variables'))

        headers = dict(headers or {})
        query = dict(query or {}) if isinstance(query, dict) else {}
        path = _substitute_vars(path, variables)
        headers = _substitute_vars(headers, variables)
        query = _substitute_vars(query, variables)
        body = _substitute_vars(body, variables)

        # 合并会话鉴权（在变量替换之后，避免盖掉 Authorization）
        auth = row.auth_config or {}
        if auth.get('type') == 'bearer' and auth.get('token'):
            token = _substitute_vars(str(auth.get('token')), variables)
            headers.setdefault('Authorization', 'Bearer {}'.format(token))
        elif isinstance(auth.get('headers'), dict):
            merged = _substitute_vars(dict(auth.get('headers')), variables)
            merged.update(headers)
            headers = merged

        path, query = ApiAutoService._apply_path_params(path, query, body if isinstance(body, dict) else None)
        # 仅匹配单层 {id}，忽略 {{var}}
        leftover = [m for m in re.findall(r'(?<!\{)\{([^{}/]+)\}(?!\})', path or '')]
        if leftover:
            return None, '路径参数未填写：{}。请在 Query 或 Body 中提供同名字段，或使用 {{{{var}}}}'.format(', '.join(leftover))

        if path.startswith('http://') or path.startswith('https://'):
            url = path
        else:
            url = urljoin(base_url.rstrip('/') + '/', path.lstrip('/'))

        timeout = min(60, max(3, int(payload.get('timeout') or 30)))
        start = time.time()
        proxies = {'http': None, 'https': None}
        last_exc = None
        resp = None
        for verify in (True, False):
            try:
                req_kwargs = {
                    'method': method,
                    'url': url,
                    'headers': {str(k): str(v) for k, v in (headers or {}).items() if k},
                    'params': query or None,
                    'timeout': timeout,
                    'verify': verify,
                    'proxies': proxies,
                    'allow_redirects': True,
                }
                if method in ('POST', 'PUT', 'PATCH', 'DELETE') and body is not None:
                    if isinstance(body, (dict, list)):
                        req_kwargs['json'] = body
                    else:
                        req_kwargs['data'] = body
                resp = requests.request(**req_kwargs)
                last_exc = None
                break
            except requests.exceptions.SSLError as exc:
                last_exc = exc
                continue
            except Exception as exc:
                last_exc = exc
                break

        duration_ms = int((time.time() - start) * 1000)
        extracts_cfg = payload.get('extracts') if 'extracts' in payload else (step.extracts if step else [])
        asserts_cfg = payload.get('asserts') if 'asserts' in payload else (step.asserts if step else [])

        if last_exc is not None or resp is None:
            err = str(last_exc or '请求失败')
            if 'ProxyError' in err or 'Cannot connect to proxy' in err:
                err = '代理导致连接失败（已强制直连）。请检查本机代理设置，或确认目标网关可访问。原始错误: {}'.format(err)
            elif 'SSLEOFError' in err or 'SSL' in err:
                err = 'HTTPS/SSL 握手失败。请确认 Base URL 是 API 网关而不是 /docs 页面。原始错误: {}'.format(err)
            result = {
                'ok': False,
                'status': 0,
                'durationMs': duration_ms,
                'url': url,
                'baseUrlUsed': base_url,
                'error': err,
                'body': None,
                'variables': variables,
                'assertResults': [],
                'extractedVars': {},
            }
        else:
            raw = resp.content or b''
            truncated = len(raw) > _MAX_RESP_BYTES
            text = raw[:_MAX_RESP_BYTES].decode(resp.encoding or 'utf-8', errors='replace')
            body_out = text
            try:
                body_out = json.loads(text) if text.strip().startswith(('{', '[')) else text
            except Exception:
                body_out = text
            resp_headers = dict(list(resp.headers.items())[:40])
            extracted = _apply_extracts(extracts_cfg, body_out, resp_headers)
            variables.update(extracted)
            assert_ok, assert_results = _run_asserts(asserts_cfg, resp.status_code, body_out)
            http_ok = 200 <= resp.status_code < 400
            result = {
                'ok': http_ok and assert_ok,
                'status': resp.status_code,
                'durationMs': duration_ms,
                'url': url,
                'baseUrlUsed': base_url,
                'request': {
                    'method': method,
                    'headers': headers,
                    'query': query,
                    'body': body,
                },
                'responseHeaders': resp_headers,
                'body': body_out,
                'truncated': truncated,
                'variables': variables,
                'extractedVars': extracted,
                'assertResults': assert_results,
                'assertOk': assert_ok,
            }

        meta['vars'] = variables
        row.meta = meta

        if step is not None:
            step.debug_result = result
            if payload.get('syncStep'):
                if 'method' in payload and payload.get('method'):
                    step.method = str(payload.get('method')).upper()
                if 'path' in payload and payload.get('path') is not None:
                    step.path = payload.get('path')
                if 'headers' in payload:
                    step.headers = payload.get('headers') or {}
                if 'query' in payload:
                    step.query = payload.get('query') or {}
                if 'body' in payload:
                    step.body = payload.get('body')
                if 'extracts' in payload:
                    step.extracts = payload.get('extracts') or []
                if 'asserts' in payload:
                    step.asserts = payload.get('asserts') or []
            session.commit()
            result['step'] = _camel_step(step)
            result['baseUrl'] = base_url
        else:
            session.commit()
            result['baseUrl'] = base_url
        return result, ''

    @staticmethod
    def preview_script(session, session_id, project_id=None):
        row = ApiAutoService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        steps = session.query(ApiAutoStep).filter(
            ApiAutoStep.session_id == row.id,
            ApiAutoStep.is_delete == 0,
        ).order_by(ApiAutoStep.seq.asc()).all()
        if not steps:
            return None, '没有步骤'
        script = ApiAutoService._render_pytest_script(
            project_id=row.project_id,
            case_id=row.case_id,
            base_url=row.base_url or '',
            steps=steps,
        )
        return {'script': script, 'stepCount': len(steps), 'engine': 'pytest'}, ''

    @staticmethod
    def save_asset(session, session_id, export_script=True, user_id=None, project_id=None):
        row = ApiAutoService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        steps = session.query(ApiAutoStep).filter(
            ApiAutoStep.session_id == row.id,
            ApiAutoStep.is_delete == 0,
        ).order_by(ApiAutoStep.seq.asc()).all()
        if not steps:
            return None, '没有可保存的步骤'
        step_json = [_camel_step(s) for s in steps]
        session.query(ApiAutoAsset).filter(
            ApiAutoAsset.case_id == row.case_id,
            ApiAutoAsset.is_delete == 0,
            ApiAutoAsset.status == 'active',
        ).update({'status': 'archived'})
        last = session.query(ApiAutoAsset).filter(
            ApiAutoAsset.case_id == row.case_id,
            ApiAutoAsset.is_delete == 0,
        ).order_by(ApiAutoAsset.version.desc()).first()
        version = (last.version + 1) if last else 1
        script_path = ''
        if export_script:
            script_path, export_err = ApiAutoService.export_pytest_script(
                row.project_id, row.case_id, row.base_url or '', steps, version
            )
            if export_err:
                logger.warning('export api pytest failed: %s', export_err)
                script_path = ''
        asset = ApiAutoAsset(
            project_id=row.project_id,
            case_id=row.case_id,
            engine='pytest',
            steps_json=step_json,
            script_path=script_path or None,
            version=version,
            source_type=row.source_type,
            source_ref=row.source_ref,
            base_url=row.base_url,
            status='active',
            model=row.model,
            session_id=row.id,
            created_by=int(user_id) if user_id not in (None, '') else None,
        )
        session.add(asset)
        case = session.query(TestCase).filter(
            TestCase.id == row.case_id,
            TestCase.is_delete == 0,
        ).first()
        if case:
            case.is_auto = 1
        row.status = 'saved'
        session.commit()
        return {
            'assetId': asset.id,
            'caseId': row.case_id,
            'projectId': row.project_id,
            'version': version,
            'scriptPath': script_path,
            'stepCount': len(step_json),
            'isAuto': 1,
            'runHint': '/test-platform/plan/automation?projectId={}&caseId={}'.format(
                row.project_id, row.case_id
            ),
        }, ''

    @staticmethod
    def export_pytest_script(project_id, case_id, base_url, steps, version=1):
        try:
            root = WEB_AUTOTEST_ROOT / API_AUTOTEST_SUBDIR / 'project_{}'.format(project_id)
            root.mkdir(parents=True, exist_ok=True)
            filename = 'case_{}_v{}.py'.format(case_id, version)
            path = root / filename
            content = ApiAutoService._render_pytest_script(project_id, case_id, base_url, steps)
            path.write_text(content, encoding='utf-8')
            rel = 'web-autotest/{}/{}/{}'.format(API_AUTOTEST_SUBDIR, 'project_{}'.format(project_id), filename)
            return rel.replace('\\', '/'), ''
        except Exception as exc:
            return '', str(exc)

    @staticmethod
    def _render_pytest_script(project_id, case_id, base_url, steps):
        lines = [
            '# -*- coding: utf-8 -*-',
            '"""Auto-generated API test for case {} (project {})."""'.format(case_id, project_id),
            'from __future__ import unicode_literals',
            '',
            'import json',
            'import re',
            'import requests',
            '',
            'BASE_URL = {}'.format(json.dumps(base_url or '', ensure_ascii=False)),
            '',
            '',
            'def _jp(data, expr):',
            "    path = (expr or '').strip()",
            "    if path.startswith('$.'):",
            '        path = path[2:]',
            "    elif path.startswith('$'):",
            "        path = path[1:].lstrip('.')",
            '    cur = data',
            "    for part in path.split('.') if path else []:",
            '        if not isinstance(cur, dict):',
            '            return None',
            '        m = re.match(r"^([^\\[]+)(?:\\[(\\d+)\\])?$", part)',
            '        if not m:',
            '            return None',
            '        cur = cur.get(m.group(1))',
            '        if m.group(2) is not None:',
            '            try:',
            '                cur = cur[int(m.group(2))]',
            '            except Exception:',
            '                return None',
            '    return cur',
            '',
            '',
            'def _sub(obj, variables):',
            "    pat = re.compile(r'\\{\\{\\s*([a-zA-Z_][\\w]*)\\s*\\}\\}')",
            '    if isinstance(obj, str):',
            "        return pat.sub(lambda m: str(variables.get(m.group(1), m.group(0))), obj)",
            '    if isinstance(obj, list):',
            '        return [_sub(x, variables) for x in obj]',
            '    if isinstance(obj, dict):',
            '        return {k: _sub(v, variables) for k, v in obj.items()}',
            '    return obj',
            '',
            '',
            'def test_case_{}_api():'.format(case_id),
            '    variables = {}',
            '    session = requests.Session()',
            '    session.trust_env = False',
        ]
        for s in steps:
            method = (s.method if hasattr(s, 'method') else s.get('method')) or 'GET'
            path = (s.path if hasattr(s, 'path') else s.get('path')) or '/'
            name = (s.name if hasattr(s, 'name') else s.get('name')) or path
            headers = s.headers if hasattr(s, 'headers') else s.get('headers') or {}
            query = s.query if hasattr(s, 'query') else s.get('query') or {}
            body = s.body if hasattr(s, 'body') else s.get('body')
            extracts = s.extracts if hasattr(s, 'extracts') else s.get('extracts') or []
            asserts = s.asserts if hasattr(s, 'asserts') else s.get('asserts') or []
            lines.append('    # step: {}'.format(str(name).replace('\n', ' ')))
            lines.append('    headers = _sub({}, variables)'.format(json.dumps(headers or {}, ensure_ascii=False)))
            lines.append('    params = _sub({}, variables)'.format(json.dumps(query or {}, ensure_ascii=False)))
            lines.append('    path = _sub({}, variables)'.format(json.dumps(path, ensure_ascii=False)))
            lines.append("    url = path if str(path).startswith('http') else BASE_URL.rstrip('/') + '/' + str(path).lstrip('/')")
            if body is None:
                lines.append("    resp = session.request('{}', url, headers=headers, params=params, timeout=30, verify=False)".format(str(method).upper()))
            else:
                lines.append('    body = _sub({}, variables)'.format(json.dumps(body, ensure_ascii=False)))
                lines.append("    resp = session.request('{}', url, headers=headers, params=params, json=body, timeout=30, verify=False)".format(str(method).upper()))
            lines.append('    try:')
            lines.append('        data = resp.json()')
            lines.append('    except Exception:')
            lines.append('        data = resp.text')
            for ex in extracts or []:
                if not isinstance(ex, dict) or not ex.get('name'):
                    continue
                lines.append("    variables[{}] = _jp(data, {})".format(
                    json.dumps(ex.get('name'), ensure_ascii=False),
                    json.dumps(ex.get('expr') or ex.get('path') or '', ensure_ascii=False),
                ))
            has_status = False
            for a in asserts or []:
                if not isinstance(a, dict):
                    continue
                atype = str(a.get('type') or 'status').lower()
                if atype == 'status':
                    has_status = True
                    lines.append('    assert resp.status_code == {}'.format(int(a.get('expected', 200))))
                elif atype == 'jsonpath':
                    op = str(a.get('op') or 'eq').lower()
                    expr = json.dumps(a.get('expr') or a.get('path') or '', ensure_ascii=False)
                    if op == 'exists':
                        lines.append('    assert _jp(data, {}) is not None'.format(expr))
                    elif op == 'contains':
                        lines.append('    assert {} in str(_jp(data, {}))'.format(
                            json.dumps(str(a.get('expected', '')), ensure_ascii=False), expr
                        ))
                    else:
                        lines.append('    assert _jp(data, {}) == {}'.format(
                            expr, json.dumps(a.get('expected'), ensure_ascii=False)
                        ))
            if not has_status and not asserts:
                lines.append('    assert 200 <= resp.status_code < 400')
            lines.append('')
        lines.append('')
        return '\n'.join(lines)
