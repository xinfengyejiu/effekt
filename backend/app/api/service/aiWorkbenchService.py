# encoding: UTF-8
"""AI 工作台：会话、多轮对话、生图、周/年总结。"""
from __future__ import unicode_literals

import json
from datetime import datetime

from logger import logger
from app.api.dao.aiWorkbenchDao import AiWorkbenchDao
from app.api.service.aiService import AIService
from app.api.service.aiWorkbenchImageService import AiWorkbenchImageService
from app.api.service.aiWorkbenchSummaryService import AiWorkbenchSummaryService
from app.api.service.userAiPreferenceService import UserAiPreferenceService


class AiWorkbenchService(object):

    @staticmethod
    def ensure_tables(session):
        from sqlalchemy import text
        stmts = [
            """
            CREATE TABLE IF NOT EXISTS public.ai_workbench_session (
                id BIGSERIAL PRIMARY KEY,
                user_id BIGINT NOT NULL,
                title VARCHAR(256) NOT NULL DEFAULT '新对话',
                chat_model VARCHAR(128),
                image_model VARCHAR(128),
                is_delete INTEGER NOT NULL DEFAULT 0,
                created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS public.ai_workbench_message (
                id BIGSERIAL PRIMARY KEY,
                session_id BIGINT NOT NULL,
                role VARCHAR(32) NOT NULL,
                content_type VARCHAR(32) NOT NULL DEFAULT 'text',
                content JSONB NOT NULL DEFAULT '{}'::jsonb,
                model VARCHAR(128),
                tool_name VARCHAR(64),
                tool_trace JSONB NOT NULL DEFAULT '[]'::jsonb,
                is_delete INTEGER NOT NULL DEFAULT 0,
                created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
            """,
            """
            ALTER TABLE public.user_ai_preference
                ADD COLUMN IF NOT EXISTS image_model VARCHAR(128) DEFAULT ''
            """,
        ]
        for sql in stmts:
            try:
                session.execute(text(sql))
                session.commit()
            except Exception:
                try:
                    session.rollback()
                except Exception:
                    pass

    @staticmethod
    def _uid(user):
        if not user:
            return None
        return user.get('user_id') or user.get('id')

    @staticmethod
    def _ser_session(row):
        if not row:
            return {}
        return {
            'id': row.id,
            'userId': row.user_id,
            'title': row.title,
            'chatModel': row.chat_model or '',
            'imageModel': row.image_model or '',
            'createdTime': str(row.created_time or ''),
            'updatedTime': str(row.updated_time or ''),
        }

    @staticmethod
    def _ser_message(row):
        if not row:
            return {}
        content = row.content if isinstance(row.content, dict) else {}
        return {
            'id': row.id,
            'sessionId': row.session_id,
            'role': row.role,
            'contentType': row.content_type,
            'content': content,
            'model': row.model or '',
            'toolName': row.tool_name or '',
            'toolTrace': row.tool_trace if isinstance(row.tool_trace, list) else [],
            'createdTime': str(row.created_time or ''),
        }

    @staticmethod
    def list_sessions(session, user):
        AiWorkbenchService.ensure_tables(session)
        uid = AiWorkbenchService._uid(user)
        if not uid:
            return {}, '未登录'
        rows = AiWorkbenchDao.list_sessions(session, uid)
        return {'list': [AiWorkbenchService._ser_session(r) for r in rows], 'total': len(rows)}, ''

    @staticmethod
    def create_session(session, user, req_data=None):
        AiWorkbenchService.ensure_tables(session)
        uid = AiWorkbenchService._uid(user)
        if not uid:
            return {}, '未登录'
        req_data = req_data or {}
        pref, _ = UserAiPreferenceService.get_preference(session, uid)
        title = (req_data.get('title') or '新对话').strip()[:256] or '新对话'
        row, err = AiWorkbenchDao.create_session(session, {
            'user_id': int(uid),
            'title': title,
            'chat_model': (req_data.get('chatModel') or req_data.get('model') or pref.get('model') or '')[:128],
            'image_model': (req_data.get('imageModel') or pref.get('imageModel') or '')[:128],
            'is_delete': 0,
        })
        if err:
            return {}, err
        return AiWorkbenchService._ser_session(row), ''

    @staticmethod
    def update_session(session, user, session_id, req_data):
        uid = AiWorkbenchService._uid(user)
        row = AiWorkbenchDao.get_session(session, session_id, uid)
        if not row:
            return {}, '会话不存在'
        values = {}
        if 'title' in (req_data or {}):
            values['title'] = str(req_data.get('title') or '新对话').strip()[:256]
        if 'chatModel' in (req_data or {}) or 'model' in (req_data or {}):
            values['chat_model'] = str(req_data.get('chatModel') or req_data.get('model') or '')[:128]
        if 'imageModel' in (req_data or {}):
            values['image_model'] = str(req_data.get('imageModel') or '')[:128]
        updated, err = AiWorkbenchDao.update_session(session, row, values)
        if err:
            return {}, err
        return AiWorkbenchService._ser_session(updated), ''

    @staticmethod
    def delete_session(session, user, session_id):
        uid = AiWorkbenchService._uid(user)
        row = AiWorkbenchDao.get_session(session, session_id, uid)
        if not row:
            return {}, '会话不存在'
        err = AiWorkbenchDao.soft_delete_session(session, row)
        if err:
            return {}, err
        return {'id': int(session_id)}, ''

    @staticmethod
    def list_messages(session, user, session_id):
        uid = AiWorkbenchService._uid(user)
        row = AiWorkbenchDao.get_session(session, session_id, uid)
        if not row:
            return {}, '会话不存在'
        msgs = AiWorkbenchDao.list_messages(session, session_id)
        return {
            'session': AiWorkbenchService._ser_session(row),
            'list': [AiWorkbenchService._ser_message(m) for m in msgs],
            'total': len(msgs),
        }, ''

    @staticmethod
    def summary_preview(session, user, range_key='week', project_id=None):
        uid = AiWorkbenchService._uid(user)
        if not uid:
            return {}, '未登录'
        return AiWorkbenchSummaryService.aggregate(session, uid, range_key, project_id=project_id), ''

    @staticmethod
    def _normalize_mode(mode):
        mode = (mode or 'chat').strip().lower()
        if mode in ('draw', 'gen_image', 'text2image', 'variant', 'image_variant'):
            return 'image'
        if mode in ('summarize_week', 'week', '本周总结'):
            return 'summarize_week'
        if mode in ('summarize_year', 'year', '本年总结'):
            return 'summarize_year'
        if mode in ('vision', 'chat_image', 'image_chat'):
            return 'vision'
        return mode or 'chat'

    @staticmethod
    def save_message_as_doc_draft(session, user, message_id, req_data=None):
        uid = AiWorkbenchService._uid(user)
        if not uid:
            return {}, '未登录'
        msg = AiWorkbenchDao.get_message(session, message_id)
        if not msg:
            return {}, '消息不存在'
        sess = AiWorkbenchDao.get_session(session, msg.session_id, uid)
        if not sess:
            return {}, '无权操作该消息'
        content = msg.content if isinstance(msg.content, dict) else {}
        text = (content.get('text') or '').strip()
        if not text:
            return {}, '消息无正文可保存'
        req_data = req_data or {}
        title = (req_data.get('title') or '').strip()
        if not title:
            range_label = content.get('rangeLabel') or ''
            title = (range_label + '工作总结' if range_label else (sess.title or 'AI 工作台草稿'))[:120]
        from app.api.service.docShareService import DocShareService
        post, err = DocShareService.create_post(session, {
            'title': title,
            'summary': (text[:120] + '…') if len(text) > 120 else text,
            'content_md': text,
            'status': 'draft',
            'tags': req_data.get('tags') or ['AI工作台'],
            'category_id': req_data.get('categoryId') or req_data.get('category_id'),
        }, user)
        if err:
            return {}, err
        return {'post': post, 'messageId': int(message_id)}, ''

    @staticmethod
    def export_session_markdown(session, user, session_id):
        uid = AiWorkbenchService._uid(user)
        if not uid:
            return {}, '未登录'
        row = AiWorkbenchDao.get_session(session, session_id, uid)
        if not row:
            return {}, '会话不存在'
        msgs = AiWorkbenchDao.list_messages(session, session_id)
        lines = ['# {}'.format(row.title or 'AI 工作台会话'), '']
        for m in msgs:
            c = m.content if isinstance(m.content, dict) else {}
            role = '用户' if m.role == 'user' else '助手'
            lines.append('## {}'.format(role))
            if m.content_type == 'image':
                lines.append(c.get('text') or '图片')
                for img in (c.get('images') or []):
                    url = img.get('url') or ''
                    if url:
                        lines.append('![]({})'.format(url))
                if c.get('prompt'):
                    lines.append('')
                    lines.append('提示词：{}'.format(c.get('prompt')))
            else:
                lines.append(c.get('text') or '')
            lines.append('')
        md = '\n'.join(lines).strip() + '\n'
        return {
            'title': row.title or 'AI工作台会话',
            'markdown': md,
            'filename': '{}.md'.format((row.title or 'ai-workbench').replace('/', '_')[:64]),
        }, ''

    @staticmethod
    def post_message(session, user, session_id, req_data):
        AiWorkbenchService.ensure_tables(session)
        uid = AiWorkbenchService._uid(user)
        if not uid:
            return {}, '未登录'
        row = AiWorkbenchDao.get_session(session, session_id, uid)
        if not row:
            return {}, '会话不存在'
        req_data = req_data or {}
        text = (req_data.get('text') or req_data.get('message') or req_data.get('prompt') or '').strip()
        mode = AiWorkbenchService._normalize_mode(req_data.get('mode'))
        image_b64 = req_data.get('imageBase64') or req_data.get('image_base64')
        image_mime = (req_data.get('imageMime') or req_data.get('mimeType') or 'image/png').strip()
        if image_b64 and mode == 'chat':
            mode = 'vision'

        # 快捷技能可无正文
        if mode == 'image' and not text:
            return {}, '请输入生图描述'
        if mode in ('chat', 'vision') and not text and not image_b64:
            return {}, '请输入内容'
        if mode.startswith('summarize') and not text:
            text = '请根据我的平台工作数据写一份总结'

        preference_id = req_data.get('preferenceId') or req_data.get('preference_id')
        pref_setting = UserAiPreferenceService.to_model_setting(session, uid, preference_id=preference_id) or {}
        if preference_id in (None, '') and pref_setting.get('preferenceId'):
            preference_id = pref_setting.get('preferenceId')

        chat_model = (
            (req_data.get('model') or req_data.get('chatModel') or '').strip()
            or (row.chat_model or '').strip()
            or (pref_setting.get('model') or '').strip()
        )
        image_model = (
            (req_data.get('imageModel') or '').strip()
            or (row.image_model or '').strip()
            or (pref_setting.get('imageModel') or '').strip()
        )
        size = (req_data.get('size') or '1024x1024').strip()
        try:
            n_images = max(1, min(int(req_data.get('n') or req_data.get('count') or 1), 4))
        except (TypeError, ValueError):
            n_images = 1
        negative_prompt = (req_data.get('negativePrompt') or req_data.get('negative_prompt') or '').strip()
        project_id = req_data.get('projectId') or req_data.get('project_id')
        tone = (req_data.get('tone') or '').strip()

        user_content = {'text': text, 'mode': mode}
        if preference_id not in (None, ''):
            user_content['preferenceId'] = preference_id
        if mode == 'image':
            user_content.update({'size': size, 'n': n_images, 'negativePrompt': negative_prompt})
        if mode.startswith('summarize') and project_id:
            user_content['projectId'] = project_id
        if mode == 'vision' and image_b64:
            user_content['hasImage'] = True

        user_msg, err = AiWorkbenchDao.create_message(session, {
            'session_id': int(session_id),
            'role': 'user',
            'content_type': 'image_ref' if mode == 'vision' and image_b64 else 'text',
            'content': user_content,
            'model': image_model if mode == 'image' else chat_model,
            'tool_name': mode if mode != 'chat' else '',
            'tool_trace': [],
            'is_delete': 0,
        })
        if err:
            return {}, err

        if mode == 'image':
            result, err = AiWorkbenchImageService.generate(
                session, uid, text, image_model=image_model, size=size, n=n_images,
                negative_prompt=negative_prompt, preference_id=preference_id,
            )
            if err:
                asst, _ = AiWorkbenchDao.create_message(session, {
                    'session_id': int(session_id),
                    'role': 'assistant',
                    'content_type': 'text',
                    'content': {'text': err},
                    'model': image_model,
                    'tool_name': 'image',
                    'tool_trace': [{'tool': 'image', 'ok': False, 'error': err}],
                    'is_delete': 0,
                })
                AiWorkbenchDao.update_session(session, row, {})
                return {
                    'userMessage': AiWorkbenchService._ser_message(user_msg),
                    'assistantMessage': AiWorkbenchService._ser_message(asst),
                    'error': err,
                }, ''
            asst, err2 = AiWorkbenchDao.create_message(session, {
                'session_id': int(session_id),
                'role': 'assistant',
                'content_type': 'image',
                'content': {
                    'text': '已根据描述生成图片。',
                    'prompt': result.get('prompt'),
                    'negativePrompt': result.get('negativePrompt') or '',
                    'images': result.get('images') or [],
                    'size': result.get('size'),
                    'n': result.get('n') or n_images,
                },
                'model': result.get('model') or image_model,
                'tool_name': 'image',
                'tool_trace': [{'tool': 'image', 'ok': True, 'model': result.get('model')}],
                'is_delete': 0,
            })
            if err2:
                return {}, err2
            if (row.title or '') in ('', '新对话'):
                AiWorkbenchDao.update_session(session, row, {
                    'title': (u'生图：' + text)[:40],
                    'image_model': result.get('model') or image_model,
                })
            else:
                AiWorkbenchDao.update_session(session, row, {
                    'image_model': result.get('model') or image_model,
                })
            return {
                'userMessage': AiWorkbenchService._ser_message(user_msg),
                'assistantMessage': AiWorkbenchService._ser_message(asst),
            }, ''

        if mode in ('summarize_week', 'summarize_year'):
            range_key = 'year' if mode == 'summarize_year' else 'week'
            facts = AiWorkbenchSummaryService.aggregate(session, uid, range_key, project_id=project_id)
            tone_hint = {
                'weekly': '请用周报口吻，偏务实、条目清晰。',
                'leader': '请用向领导汇报口吻，突出成果、风险与诉求。',
                'promo': '请写成晋升材料提纲风格，强调贡献、影响力与可量化证据。',
            }.get(tone, '')
            system = (
                '你是效能平台的个人工作复盘助手。只能根据提供的 JSON 事实写作，禁止编造未出现的数据。'
                '若 empty=true 或 totalEvents=0，明确说明该时段暂无平台工作记录，并给出如何开始沉淀的建议。'
                '输出中文 Markdown：1) 概览 2) 数据要点 3) 亮点与风险 4) 下一步建议。'
            )
            if tone_hint:
                system = system + tone_hint
            prompt = (
                '请基于以下工作数据写总结。\n'
                '用户补充说明：{}\n\n'
                '事实 JSON：\n{}'
            ).format(text, json.dumps(facts, ensure_ascii=False))
            model_setting = dict(pref_setting)
            if chat_model:
                model_setting['model'] = chat_model
            answer, err = AIService.chat_plain(
                prompt, system_prompt=system, model_setting=model_setting, user_id=uid, max_tokens=2048, read_timeout=90
            )
            if err:
                asst, _ = AiWorkbenchDao.create_message(session, {
                    'session_id': int(session_id),
                    'role': 'assistant',
                    'content_type': 'text',
                    'content': {'text': err},
                    'model': chat_model,
                    'tool_name': mode,
                    'tool_trace': facts.get('toolTrace') or [],
                    'is_delete': 0,
                })
                AiWorkbenchDao.update_session(session, row, {})
                return {
                    'userMessage': AiWorkbenchService._ser_message(user_msg),
                    'assistantMessage': AiWorkbenchService._ser_message(asst),
                    'error': err,
                }, ''
            asst, err2 = AiWorkbenchDao.create_message(session, {
                'session_id': int(session_id),
                'role': 'assistant',
                'content_type': 'summary',
                'content': {
                    'text': answer,
                    'facts': facts,
                    'range': facts.get('range'),
                    'rangeLabel': facts.get('rangeLabel'),
                },
                'model': chat_model,
                'tool_name': mode,
                'tool_trace': facts.get('toolTrace') or [],
                'is_delete': 0,
            })
            if err2:
                return {}, err2
            title = '本年工作总结' if range_key == 'year' else '本周工作总结'
            if (row.title or '') in ('', '新对话'):
                AiWorkbenchDao.update_session(session, row, {'title': title, 'chat_model': chat_model})
            else:
                AiWorkbenchDao.update_session(session, row, {'chat_model': chat_model})
            return {
                'userMessage': AiWorkbenchService._ser_message(user_msg),
                'assistantMessage': AiWorkbenchService._ser_message(asst),
            }, ''

        if mode == 'vision':
            if not image_b64:
                return {}, '请上传图片后再提问'
            import base64
            raw = image_b64
            if ',' in raw and raw.strip().startswith('data:'):
                raw = raw.split(',', 1)[1]
            try:
                image_bytes = base64.b64decode(raw)
            except Exception:
                return {}, '图片 Base64 无效'
            model_setting = dict(pref_setting)
            if chat_model:
                model_setting['model'] = chat_model
            answer, err = AIService.chat_with_image(
                text or '请描述这张图片',
                image_bytes,
                mime_type=image_mime,
                model_setting=model_setting,
                user_id=uid,
            )
            if err:
                asst, _ = AiWorkbenchDao.create_message(session, {
                    'session_id': int(session_id),
                    'role': 'assistant',
                    'content_type': 'text',
                    'content': {'text': err},
                    'model': chat_model,
                    'tool_name': 'vision',
                    'tool_trace': [{'tool': 'vision', 'ok': False, 'error': err}],
                    'is_delete': 0,
                })
                AiWorkbenchDao.update_session(session, row, {})
                return {
                    'userMessage': AiWorkbenchService._ser_message(user_msg),
                    'assistantMessage': AiWorkbenchService._ser_message(asst),
                    'error': err,
                }, ''
            asst, err2 = AiWorkbenchDao.create_message(session, {
                'session_id': int(session_id),
                'role': 'assistant',
                'content_type': 'text',
                'content': {'text': answer},
                'model': chat_model,
                'tool_name': 'vision',
                'tool_trace': [{'tool': 'vision', 'ok': True}],
                'is_delete': 0,
            })
            if err2:
                return {}, err2
            values = {'chat_model': chat_model}
            if (row.title or '') in ('', '新对话'):
                values['title'] = (text or '看图说明')[:40]
            AiWorkbenchDao.update_session(session, row, values)
            return {
                'userMessage': AiWorkbenchService._ser_message(user_msg),
                'assistantMessage': AiWorkbenchService._ser_message(asst),
            }, ''

        # chat
        history = AiWorkbenchDao.list_messages(session, session_id)
        history_lines = []
        for m in history[-16:]:
            if m.id == user_msg.id:
                continue
            c = m.content if isinstance(m.content, dict) else {}
            t = (c.get('text') or '').strip()
            if not t:
                if m.content_type == 'image':
                    t = '[已生成图片]'
                else:
                    continue
            role = '用户' if m.role == 'user' else '助手'
            history_lines.append('{}：{}'.format(role, t[:800]))
        hist = '\n'.join(history_lines)
        system = (
            '你是效能平台「AI 工作台」助手，风格简洁务实。'
            '可帮助用户讨论测试、用例、生图提示词、周报年报写法。'
            '若用户想生图，提示可点击「生图」技能；若要复盘，提示「本周总结/本年总结」。'
        )
        prompt = text if not hist else '对话历史：\n{}\n\n当前用户：{}'.format(hist, text)
        model_setting = dict(pref_setting)
        if chat_model:
            model_setting['model'] = chat_model
        answer, err = AIService.chat_plain(
            prompt, system_prompt=system, model_setting=model_setting, user_id=uid, max_tokens=2048, read_timeout=90
        )
        if err:
            asst, _ = AiWorkbenchDao.create_message(session, {
                'session_id': int(session_id),
                'role': 'assistant',
                'content_type': 'text',
                'content': {'text': err},
                'model': chat_model,
                'tool_name': '',
                'tool_trace': [],
                'is_delete': 0,
            })
            AiWorkbenchDao.update_session(session, row, {})
            return {
                'userMessage': AiWorkbenchService._ser_message(user_msg),
                'assistantMessage': AiWorkbenchService._ser_message(asst),
                'error': err,
            }, ''
        asst, err2 = AiWorkbenchDao.create_message(session, {
            'session_id': int(session_id),
            'role': 'assistant',
            'content_type': 'text',
            'content': {'text': answer},
            'model': chat_model,
            'tool_name': '',
            'tool_trace': [],
            'is_delete': 0,
        })
        if err2:
            return {}, err2
        values = {'chat_model': chat_model}
        if (row.title or '') in ('', '新对话'):
            values['title'] = text[:40]
        AiWorkbenchDao.update_session(session, row, values)
        return {
            'userMessage': AiWorkbenchService._ser_message(user_msg),
            'assistantMessage': AiWorkbenchService._ser_message(asst),
        }, ''

    @staticmethod
    def iter_post_message_events(session, user, session_id, req_data):
        """SSE 事件：chat/summary 流式；image/vision 一次返回。"""
        req_data = req_data or {}
        mode = AiWorkbenchService._normalize_mode(req_data.get('mode'))
        if mode in ('image', 'vision') or (req_data.get('imageBase64') or req_data.get('image_base64')):
            data, err = AiWorkbenchService.post_message(session, user, session_id, req_data)
            if err:
                yield {'type': 'error', 'message': err}
                return
            yield {'type': 'user', 'message': data.get('userMessage')}
            if data.get('error'):
                yield {'type': 'error', 'message': data.get('error')}
            yield {
                'type': 'done',
                'assistantMessage': data.get('assistantMessage'),
                'error': data.get('error') or '',
            }
            return

        AiWorkbenchService.ensure_tables(session)
        uid = AiWorkbenchService._uid(user)
        if not uid:
            yield {'type': 'error', 'message': '未登录'}
            return
        row = AiWorkbenchDao.get_session(session, session_id, uid)
        if not row:
            yield {'type': 'error', 'message': '会话不存在'}
            return

        text = (req_data.get('text') or req_data.get('message') or req_data.get('prompt') or '').strip()
        if mode.startswith('summarize') and not text:
            text = '请根据我的平台工作数据写一份总结'
        if mode == 'chat' and not text:
            yield {'type': 'error', 'message': '请输入内容'}
            return

        preference_id = req_data.get('preferenceId') or req_data.get('preference_id')
        pref_setting = UserAiPreferenceService.to_model_setting(session, uid, preference_id=preference_id) or {}
        if preference_id in (None, '') and pref_setting.get('preferenceId'):
            preference_id = pref_setting.get('preferenceId')
        chat_model = (
            (req_data.get('model') or req_data.get('chatModel') or '').strip()
            or (row.chat_model or '').strip()
            or (pref_setting.get('model') or '').strip()
        )
        project_id = req_data.get('projectId') or req_data.get('project_id')
        tone = (req_data.get('tone') or '').strip()
        content_type = 'summary' if mode.startswith('summarize') else 'text'
        user_content = {'text': text, 'mode': mode}
        if preference_id not in (None, ''):
            user_content['preferenceId'] = preference_id
        if project_id:
            user_content['projectId'] = project_id

        user_msg, err = AiWorkbenchDao.create_message(session, {
            'session_id': int(session_id),
            'role': 'user',
            'content_type': 'text',
            'content': user_content,
            'model': chat_model,
            'tool_name': mode if mode != 'chat' else '',
            'tool_trace': [],
            'is_delete': 0,
        })
        if err:
            yield {'type': 'error', 'message': err}
            return
        yield {'type': 'user', 'message': AiWorkbenchService._ser_message(user_msg)}

        facts = None
        tool_trace = []
        if mode in ('summarize_week', 'summarize_year'):
            range_key = 'year' if mode == 'summarize_year' else 'week'
            facts = AiWorkbenchSummaryService.aggregate(session, uid, range_key, project_id=project_id)
            tool_trace = facts.get('toolTrace') or []
            tone_hint = {
                'weekly': '请用周报口吻，偏务实、条目清晰。',
                'leader': '请用向领导汇报口吻，突出成果、风险与诉求。',
                'promo': '请写成晋升材料提纲风格，强调贡献、影响力与可量化证据。',
            }.get(tone, '')
            system = (
                '你是效能平台的个人工作复盘助手。只能根据提供的 JSON 事实写作，禁止编造未出现的数据。'
                '若 empty=true 或 totalEvents=0，明确说明该时段暂无平台工作记录，并给出如何开始沉淀的建议。'
                '输出中文 Markdown：1) 概览 2) 数据要点 3) 亮点与风险 4) 下一步建议。'
            ) + tone_hint
            prompt = (
                '请基于以下工作数据写总结。\n用户补充说明：{}\n\n事实 JSON：\n{}'
            ).format(text, json.dumps(facts, ensure_ascii=False))
            yield {'type': 'facts', 'facts': facts}
        else:
            history = AiWorkbenchDao.list_messages(session, session_id)
            history_lines = []
            for m in history[-16:]:
                if m.id == user_msg.id:
                    continue
                c = m.content if isinstance(m.content, dict) else {}
                t = (c.get('text') or '').strip()
                if not t:
                    if m.content_type == 'image':
                        t = '[已生成图片]'
                    else:
                        continue
                role = '用户' if m.role == 'user' else '助手'
                history_lines.append('{}：{}'.format(role, t[:800]))
            hist = '\n'.join(history_lines)
            system = (
                '你是效能平台「AI 工作台」助手，风格简洁务实。'
                '可帮助用户讨论测试、用例、生图提示词、周报年报写法。'
                '若用户想生图，提示可点击「生图」技能；若要复盘，提示「本周总结/本年总结」。'
            )
            prompt = text if not hist else '对话历史：\n{}\n\n当前用户：{}'.format(hist, text)

        model_setting = dict(pref_setting)
        if chat_model:
            model_setting['model'] = chat_model
        parts = []
        reasoning_parts = []
        stream_err = ''
        for chunk in AIService.chat_plain_stream(
            prompt, system_prompt=system, model_setting=model_setting,
            user_id=uid, max_tokens=4096, read_timeout=180,
        ):
            if isinstance(chunk, dict) and chunk.get('error'):
                stream_err = chunk.get('error')
                break
            if isinstance(chunk, dict) and chunk.get('reasoning'):
                reasoning_parts.append(chunk.get('reasoning') or '')
                yield {'type': 'reasoning', 'text': chunk.get('reasoning') or ''}
                continue
            if isinstance(chunk, str) and chunk:
                parts.append(chunk)
                yield {'type': 'delta', 'text': chunk}
                continue
            if isinstance(chunk, dict) and chunk.get('content'):
                parts.append(chunk.get('content') or '')
                yield {'type': 'delta', 'text': chunk.get('content') or ''}

        answer = ''.join(parts).strip()
        reasoning = ''.join(reasoning_parts).strip()
        if stream_err and not answer:
            asst, _ = AiWorkbenchDao.create_message(session, {
                'session_id': int(session_id),
                'role': 'assistant',
                'content_type': 'text',
                'content': {'text': stream_err, 'reasoning': reasoning},
                'model': chat_model,
                'tool_name': mode if mode != 'chat' else '',
                'tool_trace': tool_trace,
                'is_delete': 0,
            })
            AiWorkbenchDao.update_session(session, row, {})
            yield {'type': 'error', 'message': stream_err}
            yield {
                'type': 'done',
                'assistantMessage': AiWorkbenchService._ser_message(asst),
                'error': stream_err,
            }
            return

        content = {'text': answer}
        if reasoning:
            content['reasoning'] = reasoning
        if facts is not None:
            content.update({
                'facts': facts,
                'range': facts.get('range'),
                'rangeLabel': facts.get('rangeLabel'),
            })
        asst, err2 = AiWorkbenchDao.create_message(session, {
            'session_id': int(session_id),
            'role': 'assistant',
            'content_type': content_type,
            'content': content,
            'model': chat_model,
            'tool_name': mode if mode != 'chat' else '',
            'tool_trace': tool_trace,
            'is_delete': 0,
        })
        if err2:
            yield {'type': 'error', 'message': err2}
            return
        values = {'chat_model': chat_model}
        if (row.title or '') in ('', '新对话'):
            if mode == 'summarize_year':
                values['title'] = '本年工作总结'
            elif mode == 'summarize_week':
                values['title'] = '本周工作总结'
            else:
                values['title'] = text[:40]
        AiWorkbenchDao.update_session(session, row, values)
        yield {
            'type': 'done',
            'assistantMessage': AiWorkbenchService._ser_message(asst),
            'error': '',
        }
