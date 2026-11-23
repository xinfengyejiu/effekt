# encoding: UTF-8
"""按监控源探测服务器 Agent / Redis（只读）。"""
from __future__ import print_function

import json
from urllib.parse import urlparse

import requests

try:
    import redis as redis_lib
except ImportError:  # pragma: no cover
    redis_lib = None

from app.api.model.performanceModel import PerformanceMonitorSource
from app.api.service.performanceServerMonitorService import PerformanceServerMonitorService

SENSITIVE_AUTH_KEYS = ('password', 'token', 'secret', 'auth', 'passwd', 'accessKey', 'access_key')


class PerformanceMonitorProbeService(object):

    SOURCE_SERVER = 'server_agent'
    SOURCE_REDIS = 'redis'

    @staticmethod
    def mask_auth(auth_config):
        if not isinstance(auth_config, dict):
            return {}
        masked = {}
        for key, value in auth_config.items():
            key_l = str(key).lower()
            if any(s in key_l for s in SENSITIVE_AUTH_KEYS) and value not in (None, ''):
                masked[key] = '******'
            else:
                masked[key] = value
        return masked

    @staticmethod
    def serialize_source(row, mask=True):
        if not row:
            return {}
        data = row.to_dict() if hasattr(row, 'to_dict') else {}
        if not data:
            data = {
                'id': row.id,
                'project_id': getattr(row, 'project_id', None),
                'product_id': getattr(row, 'product_id', None),
                'name': row.name,
                'source_type': row.source_type,
                'env_code': getattr(row, 'env_code', None),
                'endpoint': getattr(row, 'endpoint', None),
                'auth_config_json': getattr(row, 'auth_config_json', None) or {},
                'query_config_json': getattr(row, 'query_config_json', None) or {},
                'enabled': getattr(row, 'enabled', 1),
                'created_time': getattr(row, 'created_time', None),
                'updated_time': getattr(row, 'updated_time', None),
            }
        auth = data.get('auth_config_json') or data.get('authConfigJson') or {}
        if isinstance(auth, str):
            try:
                auth = json.loads(auth)
            except Exception:
                auth = {}
        if mask:
            auth = PerformanceMonitorProbeService.mask_auth(auth)
        data['auth_config_json'] = auth
        data['authConfigJson'] = auth
        data['projectId'] = data.get('project_id')
        data['productId'] = data.get('product_id')
        data['sourceType'] = data.get('source_type')
        data['envCode'] = data.get('env_code')
        data['queryConfigJson'] = data.get('query_config_json') or {}
        return data

    @staticmethod
    def get_source(session, source_id, project_id=None, source_type=None, require_enabled=True):
        if not source_id:
            return None, 'sourceId 为必传参数'
        row = session.query(PerformanceMonitorSource).filter(
            PerformanceMonitorSource.id == int(source_id),
            PerformanceMonitorSource.is_delete == 0,
        ).first()
        if not row:
            return None, '未查询到对应监控源'
        if project_id not in (None, '') and int(row.project_id) != int(project_id):
            return None, '监控源不属于当前项目'
        if source_type and row.source_type != source_type:
            return None, '监控源类型不匹配，期望 {}'.format(source_type)
        if require_enabled and int(getattr(row, 'enabled', 1) or 0) != 1:
            return None, '监控源未启用'
        return row, ''

    @staticmethod
    def _timeout(row, default=5):
        cfg = getattr(row, 'query_config_json', None) or {}
        if isinstance(cfg, str):
            try:
                cfg = json.loads(cfg)
            except Exception:
                cfg = {}
        try:
            return float(cfg.get('timeout') or cfg.get('timeoutSeconds') or default)
        except Exception:
            return default

    @staticmethod
    def _agent_url(endpoint):
        endpoint = (endpoint or '').strip().rstrip('/')
        if not endpoint:
            return ''
        lower = endpoint.lower()
        if lower.endswith('/info'):
            return endpoint
        if 'monitor-agent' in lower:
            return endpoint + '/info'
        return endpoint + '/monitor/info'

    @staticmethod
    def _is_local_platform_agent(url):
        lower = (url or '').lower()
        return ('monitor-agent/info' in lower) or lower.endswith('/monitor-agent/info')

    @staticmethod
    def probe_server(session, source_id, project_id=None):
        row, err = PerformanceMonitorProbeService.get_source(
            session, source_id, project_id=project_id, source_type=PerformanceMonitorProbeService.SOURCE_SERVER
        )
        if err:
            return None, err
        url = PerformanceMonitorProbeService._agent_url(row.endpoint)
        if not url:
            return None, '监控源 endpoint 为空'

        # 指向本平台 Agent 时直接采集，避免自调用再走鉴权
        if PerformanceMonitorProbeService._is_local_platform_agent(url) or str(row.endpoint or '').strip().lower() in (
            'local', 'localhost', 'self', 'builtin'
        ):
            query = getattr(row, 'query_config_json', None) or {}
            if isinstance(query, str):
                try:
                    query = json.loads(query)
                except Exception:
                    query = {}
            demo_profile = query.get('demo_profile') or query.get('demoProfile')
            if demo_profile:
                if not isinstance(demo_profile, dict):
                    demo_profile = {'seed': str(demo_profile)}
                # 用监控源名称增强区分度
                demo_profile = dict(demo_profile)
                demo_profile.setdefault('seed', row.name)
                payload, err = PerformanceServerMonitorService.collect_demo_profile(demo_profile)
                collect_mode = 'demo'
            else:
                payload, err = PerformanceServerMonitorService.collect()
                collect_mode = 'local'
            if err:
                return None, err
            payload = dict(payload)
            payload['sourceId'] = int(row.id)
            payload['sourceName'] = row.name
            payload['endpoint'] = row.endpoint
            payload['collectMode'] = collect_mode
            return payload, ''

        auth = getattr(row, 'auth_config_json', None) or {}
        headers = {}
        token = auth.get('token') or auth.get('accessToken') or auth.get('bearer')
        if token:
            headers['Authorization'] = 'Bearer {}'.format(token)
        timeout = PerformanceMonitorProbeService._timeout(row, default=8)
        try:
            resp = requests.get(url, headers=headers, timeout=timeout)
        except requests.exceptions.Timeout:
            return None, '连接 Agent 超时: {}'.format(url)
        except requests.exceptions.RequestException as exc:
            return None, '连接 Agent 失败: {}'.format(exc)
        if resp.status_code >= 400:
            return None, 'Agent 返回 HTTP {}: {}'.format(resp.status_code, (resp.text or '')[:200])
        try:
            payload = resp.json()
        except Exception:
            return None, 'Agent 返回非 JSON'
        # 兼容 Effekt api_success 包装或直出
        if isinstance(payload, dict) and 'data' in payload and isinstance(payload.get('data'), dict):
            if 'cpu' in payload['data'] or 'mem' in payload['data']:
                payload = payload['data']
        if not isinstance(payload, dict) or 'cpu' not in payload:
            return None, 'Agent 响应缺少 cpu/mem 字段'
        payload['sourceId'] = int(row.id)
        payload['sourceName'] = row.name
        payload['endpoint'] = row.endpoint
        payload['collectMode'] = 'remote'
        return payload, ''

    @staticmethod
    def local_agent_info():
        return PerformanceServerMonitorService.collect()

    @staticmethod
    def _redis_kwargs(row):
        auth = getattr(row, 'auth_config_json', None) or {}
        query = getattr(row, 'query_config_json', None) or {}
        if isinstance(auth, str):
            try:
                auth = json.loads(auth)
            except Exception:
                auth = {}
        if isinstance(query, str):
            try:
                query = json.loads(query)
            except Exception:
                query = {}
        endpoint = (row.endpoint or '').strip()
        host = auth.get('host') or query.get('host')
        port = auth.get('port') or query.get('port') or 6379
        password = auth.get('password') or auth.get('passwd')
        db = auth.get('db') if auth.get('db') is not None else query.get('db', 0)
        username = auth.get('username') or auth.get('user')
        if endpoint and (endpoint.startswith('redis://') or endpoint.startswith('rediss://')):
            return {'url': endpoint, 'password': password, 'db': int(db or 0), 'username': username}
        if not host and endpoint and '://' not in endpoint:
            # host:port 或 host
            if ':' in endpoint:
                host, port_s = endpoint.rsplit(':', 1)
                try:
                    port = int(port_s)
                except Exception:
                    pass
            else:
                host = endpoint
        if not host:
            parsed = urlparse(endpoint) if endpoint else None
            if parsed and parsed.hostname:
                host = parsed.hostname
                port = parsed.port or port
                if parsed.password:
                    password = parsed.password
                if parsed.path and len(parsed.path) > 1 and parsed.path[1:].isdigit():
                    db = int(parsed.path[1:])
        if not host:
            return None
        return {
            'host': host,
            'port': int(port or 6379),
            'password': password,
            'db': int(db or 0),
            'username': username,
        }

    @staticmethod
    def _redis_client(row):
        if redis_lib is None:
            return None, '未安装 redis 客户端库'
        kwargs = PerformanceMonitorProbeService._redis_kwargs(row)
        if not kwargs:
            return None, 'Redis 连接配置不完整（需 host 或 redis:// endpoint）'
        timeout = PerformanceMonitorProbeService._timeout(row, default=5)
        try:
            if kwargs.get('url'):
                client = redis_lib.from_url(
                    kwargs['url'],
                    decode_responses=True,
                    socket_connect_timeout=timeout,
                    socket_timeout=timeout,
                )
            else:
                connect_kwargs = {
                    'host': kwargs['host'],
                    'port': kwargs['port'],
                    'db': kwargs['db'],
                    'password': kwargs.get('password'),
                    'decode_responses': True,
                    'socket_connect_timeout': timeout,
                    'socket_timeout': timeout,
                }
                if kwargs.get('username'):
                    connect_kwargs['username'] = kwargs['username']
                client = redis_lib.Redis(**connect_kwargs)
            client.ping()
            return client, ''
        except Exception as exc:
            return None, '连接 Redis 失败: {}'.format(exc)

    @staticmethod
    def probe_cache(session, source_id, project_id=None):
        row, err = PerformanceMonitorProbeService.get_source(
            session, source_id, project_id=project_id, source_type=PerformanceMonitorProbeService.SOURCE_REDIS
        )
        if err:
            return None, err
        client, err = PerformanceMonitorProbeService._redis_client(row)
        if err:
            return None, err
        try:
            info = client.info()
            try:
                db_size = int(client.dbsize())
            except Exception:
                db_size = 0
            command_stats = []
            try:
                stats = client.info('commandstats') or {}
                for key, value in stats.items():
                    name = key.split('_', 1)[1] if '_' in key else key
                    calls = value.get('calls') if isinstance(value, dict) else value
                    command_stats.append({'name': name, 'value': str(calls)})
            except Exception:
                command_stats = []
            # 精简常用字段
            slim_info = {
                'redis_version': info.get('redis_version'),
                'redis_mode': info.get('redis_mode'),
                'tcp_port': info.get('tcp_port'),
                'connected_clients': info.get('connected_clients'),
                'uptime_in_days': info.get('uptime_in_days'),
                'used_memory_human': info.get('used_memory_human'),
                'used_cpu_user_children': info.get('used_cpu_user_children'),
                'maxmemory_human': info.get('maxmemory_human') or info.get('maxmemory'),
                'aof_enabled': str(info.get('aof_enabled')),
                'rdb_last_bgsave_status': info.get('rdb_last_bgsave_status'),
                'instantaneous_input_kbps': info.get('instantaneous_input_kbps'),
                'instantaneous_output_kbps': info.get('instantaneous_output_kbps'),
            }
            return {
                'info': slim_info,
                'db_size': db_size,
                'command_stats': command_stats,
                'sourceId': int(row.id),
                'sourceName': row.name,
            }, ''
        except Exception as exc:
            return None, '读取 Redis 监控信息失败: {}'.format(exc)
        finally:
            try:
                client.close()
            except Exception:
                pass

    @staticmethod
    def redis_databases(session, source_id, project_id=None):
        row, err = PerformanceMonitorProbeService.get_source(
            session, source_id, project_id=project_id, source_type=PerformanceMonitorProbeService.SOURCE_REDIS
        )
        if err:
            return None, err
        client, err = PerformanceMonitorProbeService._redis_client(row)
        if err:
            return None, err
        try:
            info = client.info('keyspace') or {}
            databases = []
            for key, value in info.items():
                if not str(key).startswith('db'):
                    continue
                try:
                    db_no = int(str(key)[2:])
                except Exception:
                    continue
                keys = 0
                expires = 0
                if isinstance(value, dict):
                    keys = int(value.get('keys') or 0)
                    expires = int(value.get('expires') or 0)
                elif isinstance(value, str):
                    parts = dict(p.split('=') for p in value.split(',') if '=' in p)
                    keys = int(parts.get('keys') or 0)
                    expires = int(parts.get('expires') or 0)
                databases.append({'db': db_no, 'keys': keys, 'expires': expires})
            if not databases:
                databases = [{'db': 0, 'keys': int(client.dbsize() or 0), 'expires': 0}]
            return databases, ''
        except Exception as exc:
            return None, '读取 Redis 逻辑库失败: {}'.format(exc)
        finally:
            try:
                client.close()
            except Exception:
                pass

    @staticmethod
    def redis_scan_keys(session, source_id, project_id=None, db=0, pattern='*', cursor=0, count=50):
        row, err = PerformanceMonitorProbeService.get_source(
            session, source_id, project_id=project_id, source_type=PerformanceMonitorProbeService.SOURCE_REDIS
        )
        if err:
            return None, err
        # 临时切库：重建连接带目标 db
        auth = dict(getattr(row, 'auth_config_json', None) or {})
        auth['db'] = int(db or 0)
        row.auth_config_json = auth
        client, err = PerformanceMonitorProbeService._redis_client(row)
        if err:
            return None, err
        pattern = pattern or '*'
        count = max(1, min(int(count or 50), 200))
        try:
            next_cursor, keys = client.scan(cursor=int(cursor or 0), match=pattern, count=count)
            items = []
            for key in keys:
                try:
                    key_type = client.type(key)
                    ttl = client.ttl(key)
                except Exception:
                    key_type, ttl = 'unknown', -1
                items.append({'key': key, 'type': key_type, 'ttl': ttl})
            return {
                'cursor': int(next_cursor),
                'keys': items,
                'scanned': len(items),
            }, ''
        except Exception as exc:
            return None, 'SCAN Redis Key 失败: {}'.format(exc)
        finally:
            try:
                client.close()
            except Exception:
                pass

    @staticmethod
    def redis_get_value(session, source_id, project_id=None, db=0, key=''):
        if not key:
            return None, 'key 为必传参数'
        row, err = PerformanceMonitorProbeService.get_source(
            session, source_id, project_id=project_id, source_type=PerformanceMonitorProbeService.SOURCE_REDIS
        )
        if err:
            return None, err
        auth = dict(getattr(row, 'auth_config_json', None) or {})
        auth['db'] = int(db or 0)
        row.auth_config_json = auth
        client, err = PerformanceMonitorProbeService._redis_client(row)
        if err:
            return None, err
        try:
            key_type = client.type(key)
            ttl = client.ttl(key)
            truncated = False
            masked = False
            value = None
            size = None
            if key_type == 'string':
                value = client.get(key)
                if isinstance(value, str) and len(value) > 4000:
                    value = value[:4000]
                    truncated = True
                size = len(value) if value is not None else 0
                # 敏感 key 名简单脱敏
                if any(s in key.lower() for s in ('password', 'token', 'secret', 'passwd')):
                    value = '******'
                    masked = True
            elif key_type == 'hash':
                value = client.hgetall(key)
                size = len(value or {})
            elif key_type == 'list':
                value = client.lrange(key, 0, 49)
                truncated = client.llen(key) > 50
                size = client.llen(key)
            elif key_type == 'set':
                value = list(client.sscan_iter(key, count=50))[:50]
                size = client.scard(key)
            elif key_type == 'zset':
                value = client.zrange(key, 0, 49, withscores=True)
                truncated = client.zcard(key) > 50
                size = client.zcard(key)
            else:
                value = None
            return {
                'key': key,
                'type': key_type,
                'ttl': ttl,
                'size': size,
                'value': value,
                'truncated': truncated,
                'masked': masked,
            }, ''
        except Exception as exc:
            return None, '读取 Redis Value 失败: {}'.format(exc)
        finally:
            try:
                client.close()
            except Exception:
                pass
