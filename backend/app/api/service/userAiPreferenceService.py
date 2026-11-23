# encoding: UTF-8
"""用户个人中心：支持多套供应商配置，其中一套 is_active 供全局对话/生图使用。"""
from __future__ import unicode_literals

from datetime import datetime

from sqlalchemy import text

from config.ai_config import AIConfig
from logger import logger
from ..model.userAiPreferenceModel import UserAiPreference

PASSWORD_MASK = '******'

DEFAULT_MODEL_OPTIONS = [
    {'value': 'gpt-4o', 'label': 'GPT-4o'},
    {'value': 'gpt-4.1', 'label': 'GPT-4.1'},
    {'value': 'gpt-4.1-mini', 'label': 'GPT-4.1 Mini'},
    {'value': 'gpt-5.5', 'label': 'GPT-5.5'},
    {'value': 'claude-sonnet-4', 'label': 'Claude Sonnet 4'},
    {'value': 'claude-3-5-sonnet', 'label': 'Claude 3.5 Sonnet'},
    {'value': 'deepseek-chat', 'label': 'DeepSeek Chat'},
    {'value': 'doubao-pro', 'label': '豆包 Pro'},
]

PROVIDER_PRESETS = [
    {
        'value': 'platform',
        'label': '平台默认',
        'apiBase': '',
        'hint': '使用平台统一密钥与地址，仅自选模型名',
    },
    {
        'value': 'openai',
        'label': 'OpenAI',
        'apiBase': 'https://api.openai.com/v1',
        'hint': '官方 OpenAI',
    },
    {
        'value': 'custom',
        'label': '自定义 / 兼容 OpenAI',
        'apiBase': 'https://api.routin.ai/v1',
        'hint': 'Meteor / Routin / OneAPI / 自建网关等',
    },
    {
        'value': 'deepseek',
        'label': 'DeepSeek',
        'apiBase': 'https://api.deepseek.com/v1',
        'hint': 'DeepSeek OpenAI 兼容接口',
    },
]


class UserAiPreferenceService(object):

    @staticmethod
    def ensure_multi_provider_schema(session):
        stmts = [
            "ALTER TABLE public.user_ai_preference ADD COLUMN IF NOT EXISTS name VARCHAR(128) NOT NULL DEFAULT '默认配置'",
            "ALTER TABLE public.user_ai_preference ADD COLUMN IF NOT EXISTS is_active SMALLINT NOT NULL DEFAULT 0",
            "ALTER TABLE public.user_ai_preference ADD COLUMN IF NOT EXISTS image_model VARCHAR(128) DEFAULT ''",
            "DROP INDEX IF EXISTS uk_user_ai_preference_user",
            """
            CREATE UNIQUE INDEX IF NOT EXISTS uk_user_ai_preference_user_name
            ON public.user_ai_preference(user_id, name)
            WHERE is_delete = 0
            """,
        ]
        for sql in stmts:
            try:
                session.execute(text(sql))
                if hasattr(session, 'done'):
                    session.done(close=False)
                else:
                    session.commit()
            except Exception:
                try:
                    session.rollback()
                except Exception:
                    pass

    @staticmethod
    def list_model_options():
        import os
        raw = (os.getenv('AI_MODEL_OPTIONS') or '').strip()
        options = []
        if raw:
            for item in raw.split(','):
                value = item.strip()
                if value:
                    options.append({'value': value, 'label': value})
        else:
            options = [dict(x) for x in DEFAULT_MODEL_OPTIONS]
        current = AIConfig.get_model()
        if current and not any(x.get('value') == current for x in options):
            options.insert(0, {'value': current, 'label': '{}（系统默认）'.format(current)})
        return {
            'list': options,
            'providers': [dict(x) for x in PROVIDER_PRESETS],
            'defaultModel': current or '',
            'provider': AIConfig.MODEL_PROVIDER or '',
            'apiBase': AIConfig.get_api_base() or '',
        }, ''

    @staticmethod
    def _list_rows(session, user_id):
        return session.query(UserAiPreference).filter(
            UserAiPreference.user_id == int(user_id),
            UserAiPreference.is_delete == 0,
        ).order_by(UserAiPreference.is_active.desc(), UserAiPreference.id.asc()).all()

    @staticmethod
    def _get_active_row(session, user_id):
        rows = UserAiPreferenceService._list_rows(session, user_id)
        for row in rows:
            if int(getattr(row, 'is_active', 0) or 0) == 1:
                return row
        return rows[0] if rows else None

    @staticmethod
    def _get_row_by_id(session, user_id, pref_id):
        return session.query(UserAiPreference).filter(
            UserAiPreference.id == int(pref_id),
            UserAiPreference.user_id == int(user_id),
            UserAiPreference.is_delete == 0,
        ).first()

    @staticmethod
    def _serialize_row(row, default_model=''):
        if not row:
            return {}
        use_custom = int(getattr(row, 'use_custom', 0) or 0) == 1
        has_key = bool((getattr(row, 'api_key', None) or '').strip())
        model = (row.model or '').strip() or default_model
        provider = (row.provider or '').strip() or ('custom' if use_custom else 'platform')
        return {
            'id': row.id,
            'name': (getattr(row, 'name', None) or '默认配置').strip() or '默认配置',
            'provider': provider,
            'model': model,
            'imageModel': (getattr(row, 'image_model', None) or '').strip(),
            'apiBase': (getattr(row, 'api_base', None) or '').strip(),
            'apiKey': PASSWORD_MASK if has_key else '',
            'hasApiKey': has_key,
            'useCustom': use_custom,
            'isActive': int(getattr(row, 'is_active', 0) or 0) == 1,
            'temperature': float(row.temperature) if row.temperature is not None else None,
            'maxTokens': int(row.max_tokens) if row.max_tokens is not None else None,
            'usingDefault': (not use_custom) and (not model or model == default_model) and not has_key,
        }

    @staticmethod
    def _deactivate_others(session, user_id, keep_id=None):
        q = session.query(UserAiPreference).filter(
            UserAiPreference.user_id == int(user_id),
            UserAiPreference.is_delete == 0,
            UserAiPreference.is_active == 1,
        )
        if keep_id is not None:
            q = q.filter(UserAiPreference.id != int(keep_id))
        q.update({'is_active': 0, 'updated_time': datetime.now()}, synchronize_session=False)

    @staticmethod
    def get_preference(session, user_id):
        if user_id in (None, ''):
            return {}, '未登录'
        UserAiPreferenceService.ensure_multi_provider_schema(session)
        default_model = AIConfig.get_model() or ''
        rows = UserAiPreferenceService._list_rows(session, user_id)
        # 若有数据但无一 active，自动激活第一条
        if rows and not any(int(getattr(r, 'is_active', 0) or 0) == 1 for r in rows):
            rows[0].is_active = 1
            rows[0].updated_time = datetime.now()
            if hasattr(session, 'done'):
                session.done(close=False)
            else:
                session.commit()

        active = UserAiPreferenceService._get_active_row(session, user_id)
        providers = [UserAiPreferenceService._serialize_row(r, default_model) for r in rows]
        base = {
            'userId': int(user_id),
            'provider': 'platform',
            'model': default_model,
            'imageModel': '',
            'apiBase': '',
            'apiKey': '',
            'hasApiKey': False,
            'useCustom': False,
            'temperature': None,
            'maxTokens': None,
            'usingDefault': True,
            'systemDefaultModel': default_model,
            'systemApiBase': AIConfig.get_api_base() or '',
            'id': None,
            'name': '',
            'isActive': False,
            'providers': providers,
        }
        if not active:
            return base, ''
        data = dict(base)
        data.update(UserAiPreferenceService._serialize_row(active, default_model))
        data['providers'] = providers
        data['systemDefaultModel'] = default_model
        data['systemApiBase'] = AIConfig.get_api_base() or ''
        data['userId'] = int(user_id)
        return data, ''

    @staticmethod
    def save_preference(session, user_id, req_data):
        if user_id in (None, ''):
            return {}, '未登录'
        UserAiPreferenceService.ensure_multi_provider_schema(session)
        req_data = req_data or {}
        model = (req_data.get('model') or '').strip()
        if not model:
            return {}, '请选择对话模型'
        if len(model) > 128:
            return {}, '模型名称过长'

        name = (req_data.get('name') or '').strip()[:128] or '默认配置'
        provider = (req_data.get('provider') or 'platform').strip()[:64]
        api_base = (req_data.get('apiBase') or req_data.get('api_base') or '').strip()[:512]
        api_key = req_data.get('apiKey') if 'apiKey' in req_data else req_data.get('api_key')
        use_custom_raw = req_data.get('useCustom')
        if use_custom_raw is None:
            use_custom_raw = req_data.get('use_custom')
        if use_custom_raw is None:
            use_custom = 1 if provider and provider != 'platform' else 0
        else:
            use_custom = 1 if use_custom_raw in (True, 1, '1', 'true', 'True') else 0
        if provider == 'platform':
            use_custom = 0
            api_base = ''
        if use_custom and not api_base:
            for item in PROVIDER_PRESETS:
                if item['value'] == provider and item.get('apiBase'):
                    api_base = item['apiBase']
                    break
        if use_custom and not api_base:
            return {}, '自定义供应商需填写 API Base URL'

        temperature = req_data.get('temperature')
        max_tokens = req_data.get('maxTokens') or req_data.get('max_tokens')
        try:
            temperature_val = float(temperature) if temperature not in (None, '') else None
        except (TypeError, ValueError):
            return {}, 'temperature 无效'
        try:
            max_tokens_val = int(max_tokens) if max_tokens not in (None, '') else None
        except (TypeError, ValueError):
            return {}, 'maxTokens 无效'

        image_model = (
            req_data.get('imageModel')
            if 'imageModel' in req_data
            else req_data.get('image_model')
        )
        if image_model is not None:
            image_model = str(image_model or '').strip()[:128]

        pref_id = req_data.get('id') or req_data.get('preferenceId')
        set_active = req_data.get('setActive')
        if set_active is None:
            set_active = True
        else:
            set_active = set_active in (True, 1, '1', 'true', 'True')

        row = None
        if pref_id not in (None, ''):
            row = UserAiPreferenceService._get_row_by_id(session, user_id, pref_id)
            if not row:
                return {}, '配置不存在'

        # 同名校验
        conflict = session.query(UserAiPreference).filter(
            UserAiPreference.user_id == int(user_id),
            UserAiPreference.is_delete == 0,
            UserAiPreference.name == name,
        )
        if row:
            conflict = conflict.filter(UserAiPreference.id != int(row.id))
        if conflict.first():
            return {}, '已存在同名配置「{}」，请换一个名称'.format(name)

        values = {
            'user_id': int(user_id),
            'name': name,
            'provider': provider,
            'model': model,
            'api_base': api_base if use_custom else '',
            'use_custom': use_custom,
            'temperature': temperature_val,
            'max_tokens': max_tokens_val,
            'is_delete': 0,
            'updated_time': datetime.now(),
        }
        if image_model is not None:
            values['image_model'] = image_model

        if api_key not in (None, '', PASSWORD_MASK):
            values['api_key'] = str(api_key)[:512]
        elif not use_custom:
            values['api_key'] = ''
        elif row is None and use_custom:
            return {}, '自定义供应商请填写 API Key'

        if set_active:
            UserAiPreferenceService._deactivate_others(session, user_id, keep_id=row.id if row else None)
            values['is_active'] = 1
        elif row is None:
            # 新建且未要求激活：若用户尚无配置则自动激活
            existing = UserAiPreferenceService._list_rows(session, user_id)
            values['is_active'] = 1 if not existing else 0
        else:
            values['is_active'] = int(getattr(row, 'is_active', 0) or 0)

        if row:
            for key, val in values.items():
                setattr(row, key, val)
            if not use_custom:
                row.api_key = ''
                row.api_base = ''
        else:
            if 'api_key' not in values:
                values['api_key'] = ''
            if 'image_model' not in values:
                values['image_model'] = ''
            row = UserAiPreference(**values)
            session.add(row)

        err = session.done(close=False) if hasattr(session, 'done') else None
        if err is None and not hasattr(session, 'done'):
            try:
                session.commit()
            except Exception as exc:
                session.rollback()
                err = str(exc)
        if err:
            logger.warning('save user_ai_preference failed: %s', err)
            return {}, '保存失败：{}'.format(err)
        return UserAiPreferenceService.get_preference(session, user_id)[0], ''

    @staticmethod
    def activate_preference(session, user_id, pref_id):
        if user_id in (None, ''):
            return {}, '未登录'
        UserAiPreferenceService.ensure_multi_provider_schema(session)
        row = UserAiPreferenceService._get_row_by_id(session, user_id, pref_id)
        if not row:
            return {}, '配置不存在'
        UserAiPreferenceService._deactivate_others(session, user_id, keep_id=row.id)
        row.is_active = 1
        row.updated_time = datetime.now()
        err = session.done(close=False) if hasattr(session, 'done') else None
        if err is None and not hasattr(session, 'done'):
            try:
                session.commit()
            except Exception as exc:
                session.rollback()
                err = str(exc)
        if err:
            return {}, '切换失败：{}'.format(err)
        return UserAiPreferenceService.get_preference(session, user_id)[0], ''

    @staticmethod
    def delete_preference(session, user_id, pref_id):
        if user_id in (None, ''):
            return {}, '未登录'
        UserAiPreferenceService.ensure_multi_provider_schema(session)
        row = UserAiPreferenceService._get_row_by_id(session, user_id, pref_id)
        if not row:
            return {}, '配置不存在'
        was_active = int(getattr(row, 'is_active', 0) or 0) == 1
        row.is_delete = 1
        row.is_active = 0
        row.updated_time = datetime.now()
        err = session.done(close=False) if hasattr(session, 'done') else None
        if err is None and not hasattr(session, 'done'):
            try:
                session.commit()
            except Exception as exc:
                session.rollback()
                err = str(exc)
        if err:
            return {}, '删除失败：{}'.format(err)
        if was_active:
            rest = UserAiPreferenceService._list_rows(session, user_id)
            if rest:
                rest[0].is_active = 1
                rest[0].updated_time = datetime.now()
                if hasattr(session, 'done'):
                    session.done(close=False)
                else:
                    session.commit()
        return UserAiPreferenceService.get_preference(session, user_id)[0], ''

    @staticmethod
    def clear_preference(session, user_id):
        """软删全部自定义配置，回到平台默认（无行）。"""
        if user_id in (None, ''):
            return {}, '未登录'
        UserAiPreferenceService.ensure_multi_provider_schema(session)
        rows = UserAiPreferenceService._list_rows(session, user_id)
        for row in rows:
            row.is_delete = 1
            row.is_active = 0
            row.updated_time = datetime.now()
        err = session.done(close=False) if hasattr(session, 'done') else None
        if err is None and not hasattr(session, 'done'):
            try:
                session.commit()
            except Exception as exc:
                session.rollback()
                err = str(exc)
        if err:
            return {}, '清除失败：{}'.format(err)
        return UserAiPreferenceService.get_preference(session, user_id)[0], ''

    @staticmethod
    def fetch_remote_models(session, user_id, req_data=None):
        """用用户填写的（或指定配置 / 当前启用）Base+Key 调用 OpenAI 兼容 /models。"""
        req_data = req_data or {}
        api_base = (req_data.get('apiBase') or req_data.get('api_base') or '').strip()
        api_key = req_data.get('apiKey') if 'apiKey' in req_data else req_data.get('api_key')
        pref_id = req_data.get('id') or req_data.get('preferenceId')
        if api_key in (None, '', PASSWORD_MASK):
            api_key = ''
            if user_id not in (None, ''):
                row = None
                if pref_id not in (None, ''):
                    row = UserAiPreferenceService._get_row_by_id(session, user_id, pref_id)
                if not row:
                    row = UserAiPreferenceService._get_active_row(session, user_id)
                if row:
                    if not api_base:
                        api_base = (row.api_base or '').strip()
                    api_key = (row.api_key or '').strip()
        if not api_base:
            api_base = AIConfig.get_api_base() or ''
        if not api_key:
            api_key = AIConfig.get_api_key() or ''
        if not api_base:
            return {}, '请填写 API Base URL'
        if not api_key or api_key == '请替换为你的Meteor API Key':
            return {}, '请填写 API Key'

        try:
            import httpx
            from app.api.service.aiService import AIService
            base = AIService._normalize_api_base(api_base)
            url = base.rstrip('/') + '/models'
            timeout = httpx.Timeout(connect=15.0, read=30.0, write=30.0, pool=15.0)
            headers = {
                'Authorization': 'Bearer {}'.format(api_key),
                'Content-Type': 'application/json',
            }
            with httpx.Client(timeout=timeout, trust_env=False) as client:
                resp = client.get(url, headers=headers)
            if resp.status_code >= 400:
                return {}, '获取模型失败：HTTP {} {}'.format(resp.status_code, (resp.text or '')[:200])
            payload = resp.json() if resp.content else {}
            data = payload.get('data') if isinstance(payload, dict) else None
            ids = []
            if isinstance(data, list):
                for item in data:
                    if isinstance(item, dict) and item.get('id'):
                        ids.append(str(item['id']))
                    elif isinstance(item, str):
                        ids.append(item)
            elif isinstance(payload, list):
                for item in payload:
                    if isinstance(item, dict) and item.get('id'):
                        ids.append(str(item['id']))
            ids = sorted(set(ids))
            options = [{'value': mid, 'label': mid} for mid in ids]
            return {'list': options, 'total': len(options)}, ''
        except Exception as exc:
            logger.warning('fetch_remote_models failed: %s', exc)
            return {}, '获取模型失败：{}'.format(exc)

    @staticmethod
    def to_model_setting(session, user_id, preference_id=None):
        """供 AIService 合并：读指定配置或当前启用配置，含明文 apiKey。"""
        if user_id in (None, ''):
            return {}
        try:
            UserAiPreferenceService.ensure_multi_provider_schema(session)
            row = None
            if preference_id not in (None, ''):
                row = UserAiPreferenceService._get_row_by_id(session, user_id, preference_id)
            if not row:
                row = UserAiPreferenceService._get_active_row(session, user_id)
            if not row:
                return {}
            setting = {
                'preferenceId': row.id,
                'name': (getattr(row, 'name', None) or '').strip(),
            }
            model = (row.model or '').strip()
            if model:
                setting['model'] = model
            image_model = (getattr(row, 'image_model', None) or '').strip()
            if image_model:
                setting['imageModel'] = image_model
            provider = (row.provider or '').strip()
            if provider and provider != 'platform':
                setting['provider'] = provider
            use_custom = int(getattr(row, 'use_custom', 0) or 0) == 1
            if use_custom:
                api_base = (getattr(row, 'api_base', None) or '').strip()
                api_key = (getattr(row, 'api_key', None) or '').strip()
                if api_base:
                    setting['apiBase'] = api_base
                if api_key:
                    setting['apiKey'] = api_key
            if row.temperature is not None:
                setting['temperature'] = float(row.temperature)
            if row.max_tokens is not None:
                setting['maxTokens'] = int(row.max_tokens)
            return setting
        except Exception as exc:
            logger.warning('load user model setting failed user_id=%s err=%s', user_id, exc)
            return {}
