# encoding: UTF-8
"""用户自配 OpenAI 兼容 images/generations。"""
from __future__ import unicode_literals

import base64
import os
import uuid
from datetime import datetime

import httpx

from logger import logger
from app.api.service.aiService import AIService
from app.api.service.userAiPreferenceService import UserAiPreferenceService

_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
UPLOAD_DIR = os.path.join(_ROOT, 'attachment', 'ai_workbench')


class AiWorkbenchImageService(object):

    @staticmethod
    def ensure_upload_dir():
        os.makedirs(UPLOAD_DIR, exist_ok=True)

    @staticmethod
    def resolve_image_setting(session, user_id, image_model=None, preference_id=None):
        setting = UserAiPreferenceService.to_model_setting(session, user_id, preference_id=preference_id) or {}
        pref, err = UserAiPreferenceService.get_preference(session, user_id)
        if err and not setting:
            return {}, err
        model = (
            (image_model or '').strip()
            or (setting.get('imageModel') or '').strip()
            or ((pref or {}).get('imageModel') or '').strip()
        )
        if not model:
            return {}, '请先在个人中心配置默认生图模型，或在工作台选择生图模型'
        if not setting.get('apiKey') and not setting.get('api_key'):
            # platform 模式：允许用平台 key，但仍要求用户显式填了 image_model
            from config.ai_config import AIConfig
            if not AIConfig.get_api_key() or AIConfig.get_api_key() == '请替换为你的Meteor API Key':
                return {}, '请先在个人中心配置 API Key（自定义供应商）后再生图'
        setting = dict(setting)
        setting['model'] = model
        setting['imageModel'] = model
        return setting, ''

    @staticmethod
    def generate(session, user_id, prompt, image_model=None, size='1024x1024', n=1, negative_prompt=None,
                 preference_id=None):
        prompt = (prompt or '').strip()
        if not prompt:
            return {}, '请输入生图描述'
        setting, err = AiWorkbenchImageService.resolve_image_setting(
            session, user_id, image_model, preference_id=preference_id
        )
        if err:
            return {}, err
        from config.ai_config import AIConfig
        api_key = setting.get('apiKey') or setting.get('api_key') or AIConfig.get_api_key()
        api_base = setting.get('apiBase') or setting.get('api_base') or AIConfig.get_api_base()
        if not api_key or api_key == '请替换为你的Meteor API Key':
            return {}, '未配置 API Key，请到个人中心填写'
        if not api_base:
            return {}, '未配置 API Base URL'
        base = AIService._normalize_api_base(api_base)
        url = base.rstrip('/') + '/images/generations'
        neg = (negative_prompt or '').strip()
        final_prompt = prompt
        if neg:
            final_prompt = '{}\n\nNegative prompt: {}'.format(prompt, neg)
        payload = {
            'model': setting.get('model'),
            'prompt': final_prompt,
            'n': max(1, min(int(n or 1), 4)),
            'size': size or '1024x1024',
        }
        if neg:
            payload['negative_prompt'] = neg
        headers = {
            'Authorization': 'Bearer {}'.format(api_key),
            'Content-Type': 'application/json',
        }
        try:
            timeout = httpx.Timeout(connect=20.0, read=180.0, write=60.0, pool=20.0)
            with httpx.Client(timeout=timeout, trust_env=False) as client:
                resp = client.post(url, headers=headers, json=payload)
            if resp.status_code >= 400:
                return {}, AiWorkbenchImageService._friendly_image_error(
                    resp.status_code, resp.text or '', setting.get('model'), api_base
                )
            body = resp.json() if resp.content else {}
        except Exception as exc:
            logger.warning('images/generations failed: %s', exc)
            return {}, AiWorkbenchImageService._friendly_image_error(0, str(exc), setting.get('model'), api_base)

        items = body.get('data') if isinstance(body, dict) else None
        if not isinstance(items, list) or not items:
            return {}, '生图失败：响应无图片数据'
        AiWorkbenchImageService.ensure_upload_dir()
        saved = []
        for idx, item in enumerate(items):
            if not isinstance(item, dict):
                continue
            local_path, pub_url, save_err = AiWorkbenchImageService._persist_item(item, idx)
            if save_err:
                return {}, save_err
            saved.append({
                'path': local_path,
                'url': pub_url,
                'revisedPrompt': item.get('revised_prompt') or item.get('revisedPrompt') or '',
            })
        if not saved:
            return {}, '生图失败：未能保存图片'
        return {
            'prompt': prompt,
            'negativePrompt': neg,
            'model': setting.get('model'),
            'size': payload['size'],
            'n': payload['n'],
            'images': saved,
        }, ''

    @staticmethod
    def _friendly_image_error(status_code, raw_text, model=None, api_base=None):
        text = raw_text or ''
        low = text.lower()
        model = model or ''
        tip_tail = '模型：{}；网关：{}'.format(model or '-', (api_base or '-')[:80])
        if 'no_available_providers' in low or 'no available providers' in low:
            return (
                '生图失败：当前网关没有可用的生图上游（no_available_providers）。'
                '常见原因：该生图模型未开通、账号分组无额度，或网关暂时无节点。'
                '请换一个已开通的生图模型，或切换到支持 /images/generations 的供应商后再试。\n'
                '{}'
            ).format(tip_tail)
        if 'model_not_found' in low or 'not available for your current group' in low:
            return (
                '生图失败：当前账号无权使用模型「{}」。请拉取模型后改选可用生图模型。\n{}'
            ).format(model or '-', tip_tail)
        if status_code:
            return '生图失败：HTTP {} {}\n{}'.format(status_code, text[:240], tip_tail)
        return '生图失败：{}\n{}'.format(text[:240], tip_tail)

    @staticmethod
    def _persist_item(item, idx=0):
        day = datetime.now().strftime('%Y%m%d')
        folder = os.path.join(UPLOAD_DIR, day)
        os.makedirs(folder, exist_ok=True)
        name = 'img_{}_{}.png'.format(datetime.now().strftime('%H%M%S%f'), uuid.uuid4().hex[:8])
        abs_path = os.path.join(folder, name)
        rel = 'attachment/ai_workbench/{}/{}'.format(day, name)
        pub = '/attachment/ai_workbench/{}/{}'.format(day, name)

        b64 = item.get('b64_json') or item.get('b64')
        if b64:
            try:
                raw = base64.b64decode(b64)
                with open(abs_path, 'wb') as f:
                    f.write(raw)
                return rel, pub, ''
            except Exception as exc:
                return '', '', '保存 base64 图片失败：{}'.format(exc)

        remote = item.get('url')
        if remote:
            try:
                with httpx.Client(timeout=60.0, trust_env=False, follow_redirects=True) as client:
                    r = client.get(remote)
                if r.status_code >= 400:
                    return '', '', '下载生图失败：HTTP {}'.format(r.status_code)
                with open(abs_path, 'wb') as f:
                    f.write(r.content)
                return rel, pub, ''
            except Exception as exc:
                return '', '', '下载生图失败：{}'.format(exc)
        return '', '', '响应既无 url 也无 b64_json'
