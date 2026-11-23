# encoding: UTF-8
"""UI 录制：会话 / 步骤 / 保存资产 / 回放 / AI 润色 / 脚本导出。"""
from __future__ import unicode_literals

import json
import logging
import os
import secrets
from datetime import datetime
from pathlib import Path

from app.api.model.caseModel import TestCase
from app.api.model.uiRecordModel import UiAutoAsset, UiRecordSession, UiRecordStep
from app.api.service.playwrightSessionManager import PlaywrightSessionManager

logger = logging.getLogger(__name__)

WEB_AUTOTEST_ROOT = os.environ.get(
    'WEB_AUTOTEST_ROOT',
    str(Path(__file__).resolve().parents[3] / 'web-autotest'),
)


def _camel_step(row):
    selectors = row.selectors or []
    if isinstance(selectors, str):
        try:
            selectors = json.loads(selectors)
        except Exception:
            selectors = []
    return {
        'id': row.id,
        'sessionId': row.session_id,
        'seq': row.seq,
        'action': row.action,
        'selectors': selectors,
        'inputValue': row.input_value,
        'assertExpr': row.assert_expr,
        'screenshotB64': row.screenshot_b64,
        'source': row.source,
        'rawEvent': row.raw_event or {},
    }


class UiRecordService(object):

    @staticmethod
    def _get_session(session, session_id, project_id=None):
        q = session.query(UiRecordSession).filter(
            UiRecordSession.id == int(session_id),
            UiRecordSession.is_delete == 0,
        )
        if project_id not in (None, ''):
            q = q.filter(UiRecordSession.project_id == int(project_id))
        return q.first()

    @staticmethod
    def _next_seq(session, session_id):
        last = session.query(UiRecordStep).filter(
            UiRecordStep.session_id == int(session_id),
            UiRecordStep.is_delete == 0,
        ).order_by(UiRecordStep.seq.desc()).first()
        return (last.seq + 1) if last else 1

    @staticmethod
    def create_session(session, project_id, case_id, base_url, model=None, prompt=None, user_id=None):
        if not project_id or not case_id or not base_url:
            return None, 'projectId、caseId、baseUrl 必填'
        case = session.query(TestCase).filter(
            TestCase.id == int(case_id),
            TestCase.project_id == int(project_id),
            TestCase.is_delete == 0,
        ).first()
        if not case:
            return None, '用例不存在或不属于当前项目'
        url = str(base_url).strip()
        if not (url.startswith('http://') or url.startswith('https://')):
            return None, 'baseUrl 必须以 http:// 或 https:// 开头'
        row = UiRecordSession(
            project_id=int(project_id),
            case_id=int(case_id),
            base_url=url,
            status='open',
            model=(model or '').strip() or None,
            prompt=(prompt or '').strip() or None,
            ws_token=secrets.token_hex(16),
            meta={'caseTitle': case.title, 'caseKey': case.case_key},
            created_by=int(user_id) if user_id not in (None, '') else None,
        )
        session.add(row)
        session.flush()
        try:
            browser_key = PlaywrightSessionManager.create(row.id, url, user_id=user_id)
        except Exception as exc:
            session.rollback()
            return None, '启动浏览器失败: {}'.format(exc)
        # record initial navigate step
        step = UiRecordStep(
            session_id=row.id,
            seq=1,
            action='navigate',
            selectors=[],
            input_value=url,
            source='record',
            raw_event={'browserKey': browser_key},
        )
        session.add(step)
        session.commit()
        live = PlaywrightSessionManager.get_by_db_id(row.id)
        frame = live.screenshot_b64() if live else ''
        return {
            'sessionId': row.id,
            'projectId': row.project_id,
            'caseId': row.case_id,
            'baseUrl': row.base_url,
            'status': row.status,
            'model': row.model,
            'wsToken': row.ws_token,
            'caseTitle': case.title,
            'caseKey': case.case_key,
            'caseSteps': case.steps,
            'expectedResults': case.expected_results,
            'frameB64': frame,
            'viewport': live.viewport if live else {'width': 1280, 'height': 720},
        }, ''

    @staticmethod
    def session_detail(session, session_id, project_id=None):
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        case = session.query(TestCase).filter(TestCase.id == row.case_id).first()
        live = PlaywrightSessionManager.get_by_db_id(row.id)
        frame = ''
        current_url = row.base_url
        if live:
            try:
                frame = live.screenshot_b64()
                current_url = live.current_url()
            except Exception as exc:
                logger.warning('frame capture failed: %s', exc)
        steps = session.query(UiRecordStep).filter(
            UiRecordStep.session_id == row.id,
            UiRecordStep.is_delete == 0,
        ).order_by(UiRecordStep.seq.asc()).all()
        return {
            'sessionId': row.id,
            'projectId': row.project_id,
            'caseId': row.case_id,
            'baseUrl': row.base_url,
            'currentUrl': current_url,
            'status': row.status,
            'model': row.model,
            'prompt': row.prompt,
            'wsToken': row.ws_token,
            'caseTitle': (case.title if case else (row.meta or {}).get('caseTitle')),
            'caseKey': (case.case_key if case else (row.meta or {}).get('caseKey')),
            'caseSteps': case.steps if case else '',
            'expectedResults': case.expected_results if case else '',
            'frameB64': frame,
            'viewport': live.viewport if live else {'width': 1280, 'height': 720},
            'browserAlive': bool(live),
            'steps': [_camel_step(s) for s in steps],
        }, ''

    @staticmethod
    def get_frame(session, session_id, project_id=None):
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        live = PlaywrightSessionManager.get_by_db_id(row.id)
        if not live:
            return None, '浏览器会话已失效，请重新创建'
        try:
            frame = live.screenshot_b64()
            return {
                'frameB64': frame,
                'currentUrl': live.current_url(),
                'status': row.status,
                'viewport': live.viewport,
            }, ''
        except Exception as exc:
            return None, '截帧失败: {}'.format(exc)

    @staticmethod
    def start_recording(session, session_id, project_id=None):
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        live = PlaywrightSessionManager.get_by_db_id(row.id)
        if not live:
            return None, '浏览器会话已失效，请重新创建'
        live.recording = True
        row.status = 'recording'
        session.commit()
        return {'sessionId': row.id, 'status': row.status}, ''

    @staticmethod
    def stop_recording(session, session_id, project_id=None):
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        live = PlaywrightSessionManager.get_by_db_id(row.id)
        if live:
            live.recording = False
        row.status = 'open'
        session.commit()
        return {'sessionId': row.id, 'status': row.status}, ''

    @staticmethod
    def close_session(session, session_id, project_id=None):
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        PlaywrightSessionManager.close_by_db_id(row.id)
        row.status = 'closed'
        session.commit()
        return {'sessionId': row.id, 'status': 'closed'}, ''

    @staticmethod
    def list_steps(session, session_id, project_id=None):
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        steps = session.query(UiRecordStep).filter(
            UiRecordStep.session_id == row.id,
            UiRecordStep.is_delete == 0,
        ).order_by(UiRecordStep.seq.asc()).all()
        return {'list': [_camel_step(s) for s in steps]}, ''

    @staticmethod
    def replace_steps(session, session_id, steps, project_id=None):
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        session.query(UiRecordStep).filter(
            UiRecordStep.session_id == row.id,
            UiRecordStep.is_delete == 0,
        ).update({'is_delete': 1})
        out = []
        for idx, item in enumerate(steps or []):
            step = UiRecordStep(
                session_id=row.id,
                seq=int(item.get('seq') or (idx + 1)),
                action=str(item.get('action') or 'click'),
                selectors=item.get('selectors') or [],
                input_value=item.get('inputValue') if item.get('inputValue') is not None else item.get('input_value'),
                assert_expr=item.get('assertExpr') or item.get('assert_expr'),
                screenshot_b64=item.get('screenshotB64') or item.get('screenshot_b64'),
                source=str(item.get('source') or 'manual'),
                raw_event=item.get('rawEvent') or item.get('raw_event') or {},
            )
            session.add(step)
            session.flush()
            out.append(_camel_step(step))
        session.commit()
        return {'list': out}, ''

    @staticmethod
    def handle_input(session, session_id, payload, project_id=None):
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        live = PlaywrightSessionManager.get_by_db_id(row.id)
        if not live:
            return None, '浏览器会话已失效，请重新创建'
        event_type = str((payload or {}).get('type') or 'click').strip()
        display_width = float((payload or {}).get('displayWidth') or live.viewport['width'])
        display_height = float((payload or {}).get('displayHeight') or live.viewport['height'])
        x = (payload or {}).get('x')
        y = (payload or {}).get('y')
        value = (payload or {}).get('value')
        secret = bool((payload or {}).get('secret'))

        if event_type == 'navigate':
            url = str((payload or {}).get('url') or '').strip()
            if not url:
                return None, 'url 必填'
            try:
                final_url = live.navigate(url)
            except Exception as exc:
                return None, '导航失败: {}'.format(exc)
            if live.recording or row.status == 'recording':
                seq = UiRecordService._next_seq(session, row.id)
                step = UiRecordStep(
                    session_id=row.id,
                    seq=seq,
                    action='navigate',
                    selectors=[],
                    input_value=final_url,
                    screenshot_b64=live.screenshot_b64(),
                    source='record',
                    raw_event={'type': 'navigate'},
                )
                session.add(step)
                session.commit()
                return {'step': _camel_step(step), 'frameB64': step.screenshot_b64, 'currentUrl': final_url}, ''
            frame = live.screenshot_b64()
            return {'frameB64': frame, 'currentUrl': final_url}, ''

        if x is None or y is None:
            # wheel 允许缺省为画面中心
            if event_type == 'wheel':
                x = display_width / 2.0
                y = display_height / 2.0
            else:
                return None, 'x/y 坐标必填'

        try:
            if event_type == 'wheel':
                delta_x = (payload or {}).get('deltaX') or 0
                delta_y = (payload or {}).get('deltaY') or 0
                result = live.wheel_at(x, y, display_width, display_height, delta_x, delta_y)
                # 滚动只更新画面，不写入步骤（回放时 locator 会自动滚入视口）
                return {
                    'step': None,
                    'frameB64': result.get('screenshotB64'),
                    'currentUrl': result.get('url'),
                }, ''
            if event_type == 'fill':
                result = live.fill_at(x, y, display_width, display_height, value, secret=secret)
                action = 'fill'
            else:
                result = live.click_at(x, y, display_width, display_height)
                action = 'click'
        except Exception as exc:
            logger.exception('input failed')
            return None, '操作失败: {}'.format(exc)

        element = result.get('element') or {}
        selectors = PlaywrightSessionManager._filter_selectors(element.get('selectors') or [])
        step_data = None
        if live.recording or row.status == 'recording':
            seq = UiRecordService._next_seq(session, row.id)
            stored_value = None
            if action == 'fill':
                stored_value = '******' if secret else ('' if value is None else str(value))
            step = UiRecordStep(
                session_id=row.id,
                seq=seq,
                action=action,
                selectors=selectors,
                input_value=stored_value,
                screenshot_b64=result.get('screenshotB64'),
                source='record',
                raw_event={
                    'type': event_type,
                    'pageX': result.get('pageX'),
                    'pageY': result.get('pageY'),
                    'tag': element.get('tag'),
                    'text': element.get('text'),
                    'secret': secret,
                },
            )
            session.add(step)
            session.commit()
            step_data = _camel_step(step)
        return {
            'step': step_data,
            'frameB64': result.get('screenshotB64'),
            'currentUrl': result.get('url'),
            'element': element,
            'editable': bool(result.get('editable') or element.get('editable')),
            'checkable': bool(result.get('checkable') or element.get('checkable')),
            'checked': result.get('checked'),
        }, ''

    @staticmethod
    def add_assert_step(session, session_id, payload, project_id=None):
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        selectors = (payload or {}).get('selectors') or []
        expr = (payload or {}).get('assertExpr') or (payload or {}).get('assert_expr') or 'visible'
        seq = UiRecordService._next_seq(session, row.id)
        step = UiRecordStep(
            session_id=row.id,
            seq=seq,
            action='assert_visible',
            selectors=selectors,
            assert_expr=expr,
            source='manual',
            raw_event=payload or {},
        )
        session.add(step)
        session.commit()
        return {'step': _camel_step(step)}, ''

    @staticmethod
    def delete_step(session, session_id, step_id, project_id=None):
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        step = session.query(UiRecordStep).filter(
            UiRecordStep.id == int(step_id),
            UiRecordStep.session_id == row.id,
            UiRecordStep.is_delete == 0,
        ).first()
        if not step:
            return None, '步骤不存在'
        step.is_delete = 1
        session.commit()
        return {'ok': True}, ''

    @staticmethod
    def _normalize_manual_selectors(payload):
        """从编辑表单或已有 selectors 归一化定位器列表。"""
        payload = payload or {}
        selectors = payload.get('selectors')
        if isinstance(selectors, list) and selectors:
            clean = []
            for item in selectors:
                if not isinstance(item, dict):
                    continue
                value = str(item.get('value') or '').strip()
                if not value:
                    continue
                clean.append({
                    'strategy': str(item.get('strategy') or 'css').strip() or 'css',
                    'value': value,
                })
            if clean:
                return clean
        strategy = str(payload.get('selectorStrategy') or payload.get('strategy') or 'css').strip() or 'css'
        value = str(payload.get('selectorValue') or payload.get('selector') or '').strip()
        if value:
            return [{'strategy': strategy, 'value': value}]
        return []

    @staticmethod
    def add_manual_step(session, session_id, payload, project_id=None):
        """手工新增一步（可不依赖录制）。"""
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        action = str((payload or {}).get('action') or 'click').strip() or 'click'
        allowed = ('navigate', 'click', 'fill', 'assert_visible')
        if action not in allowed:
            return None, '不支持的动作: {}'.format(action)
        selectors = UiRecordService._normalize_manual_selectors(payload)
        input_value = (payload or {}).get('inputValue')
        if input_value is None:
            input_value = (payload or {}).get('input_value')
        if action == 'navigate' and not (input_value or '').strip():
            return None, 'navigate 需要填写 URL'
        if action in ('click', 'fill', 'assert_visible') and not selectors:
            return None, '请填写定位器'
        insert_at = (payload or {}).get('insertAt')
        if insert_at is None:
            insert_at = (payload or {}).get('insert_at')
        if insert_at is not None:
            try:
                seq = max(1, int(insert_at))
            except (TypeError, ValueError):
                return None, 'insertAt 无效'
            # 后续步骤序号后移
            later = session.query(UiRecordStep).filter(
                UiRecordStep.session_id == row.id,
                UiRecordStep.is_delete == 0,
                UiRecordStep.seq >= seq,
            ).order_by(UiRecordStep.seq.desc()).all()
            for s in later:
                s.seq = int(s.seq) + 1
            session.flush()
        else:
            seq = UiRecordService._next_seq(session, row.id)
        step = UiRecordStep(
            session_id=row.id,
            seq=seq,
            action=action,
            selectors=selectors,
            input_value=input_value,
            assert_expr=(payload or {}).get('assertExpr') or (payload or {}).get('assert_expr'),
            source='manual',
            raw_event={'type': 'manual', 'edited': True},
        )
        session.add(step)
        session.commit()
        return {'step': _camel_step(step)}, ''

    @staticmethod
    def update_step(session, session_id, step_id, payload, project_id=None):
        """手工修改已有步骤。"""
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        step = session.query(UiRecordStep).filter(
            UiRecordStep.id == int(step_id),
            UiRecordStep.session_id == row.id,
            UiRecordStep.is_delete == 0,
        ).first()
        if not step:
            return None, '步骤不存在'
        payload = payload or {}
        if 'action' in payload and payload.get('action') is not None:
            action = str(payload.get('action') or '').strip()
            if action not in ('navigate', 'click', 'fill', 'assert_visible'):
                return None, '不支持的动作: {}'.format(action)
            step.action = action
        if any(k in payload for k in ('selectors', 'selectorStrategy', 'selectorValue', 'strategy', 'selector')):
            step.selectors = UiRecordService._normalize_manual_selectors(payload)
        if 'inputValue' in payload or 'input_value' in payload:
            step.input_value = payload.get('inputValue') if 'inputValue' in payload else payload.get('input_value')
        if 'assertExpr' in payload or 'assert_expr' in payload:
            step.assert_expr = payload.get('assertExpr') if 'assertExpr' in payload else payload.get('assert_expr')
        if step.action == 'navigate' and not (step.input_value or '').strip():
            return None, 'navigate 需要填写 URL'
        if step.action in ('click', 'fill', 'assert_visible') and not (step.selectors or []):
            return None, '请填写定位器'
        # 保留录制痕迹，但标记为已手工改过
        raw = dict(step.raw_event or {})
        raw['edited'] = True
        step.raw_event = raw
        if step.source == 'record':
            step.source = 'record+manual'
        else:
            step.source = step.source or 'manual'
        session.commit()
        return {'step': _camel_step(step)}, ''

    @staticmethod
    def move_step(session, session_id, step_id, direction, project_id=None):
        """上移/下移一步。"""
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        steps = session.query(UiRecordStep).filter(
            UiRecordStep.session_id == row.id,
            UiRecordStep.is_delete == 0,
        ).order_by(UiRecordStep.seq.asc()).all()
        if not steps:
            return None, '暂无步骤'
        idx = None
        for i, s in enumerate(steps):
            if int(s.id) == int(step_id):
                idx = i
                break
        if idx is None:
            return None, '步骤不存在'
        direction = str(direction or '').strip().lower()
        if direction in ('up', 'prev', '-1'):
            swap_idx = idx - 1
        elif direction in ('down', 'next', '1'):
            swap_idx = idx + 1
        else:
            return None, 'direction 应为 up/down'
        if swap_idx < 0 or swap_idx >= len(steps):
            return {'list': [_camel_step(s) for s in steps]}, ''
        a, b = steps[idx], steps[swap_idx]
        a.seq, b.seq = b.seq, a.seq
        session.commit()
        steps = sorted(steps, key=lambda x: x.seq)
        return {'list': [_camel_step(s) for s in steps]}, ''

    @staticmethod
    def _step_payload(steps):
        payload = []
        for s in steps:
            raw = s.raw_event or {}
            payload.append({
                'seq': s.seq,
                'action': s.action,
                'selectors': s.selectors or [],
                'inputValue': s.input_value,
                'rawEvent': raw,
            })
        return payload

    @staticmethod
    def replay(session, session_id, project_id=None, mode='all', step_index=None):
        """mode=all 一次跑完；prepare 仅回到 baseUrl；step 执行单步（供前端边回放边刷新画面）。"""
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        live = PlaywrightSessionManager.get_by_db_id(row.id)
        if not live:
            return None, '浏览器会话已失效，请重新创建'
        steps = session.query(UiRecordStep).filter(
            UiRecordStep.session_id == row.id,
            UiRecordStep.is_delete == 0,
        ).order_by(UiRecordStep.seq.asc()).all()
        payload = UiRecordService._step_payload(steps)
        mode = (mode or 'all').strip().lower()

        if mode == 'prepare':
            try:
                live.navigate(row.base_url)
            except Exception as exc:
                return None, '回放前导航失败: {}'.format(exc)
            return {
                'results': [],
                'passed': True,
                'frameB64': live.screenshot_b64(),
                'currentUrl': live.current_url(),
                'total': len(payload),
                'mode': 'prepare',
            }, ''

        if mode == 'step':
            try:
                idx = int(step_index)
            except (TypeError, ValueError):
                return None, 'stepIndex 无效'
            if idx < 0 or idx >= len(payload):
                return None, '步骤索引越界'
            item = live.replay_one_step(payload[idx], idx)
            return {
                'results': [item],
                'passed': bool(item.get('ok')),
                'frameB64': live.screenshot_b64(),
                'currentUrl': live.current_url(),
                'stepIndex': idx,
                'total': len(payload),
                'done': (not item.get('ok')) or (idx >= len(payload) - 1),
                'mode': 'step',
            }, ''

        # restart from base url before replay
        try:
            live.navigate(row.base_url)
        except Exception as exc:
            return None, '回放前导航失败: {}'.format(exc)
        results = live.replay_steps(payload)
        frame = live.screenshot_b64()
        all_ok = all(r.get('ok') for r in results) if results else False
        return {
            'results': results,
            'passed': all_ok,
            'frameB64': frame,
            'currentUrl': live.current_url(),
            'mode': 'all',
        }, ''

    @staticmethod
    def ai_refine(session, session_id, model=None, prompt=None, user_id=None, project_id=None):
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        case = session.query(TestCase).filter(TestCase.id == row.case_id).first()
        steps = session.query(UiRecordStep).filter(
            UiRecordStep.session_id == row.id,
            UiRecordStep.is_delete == 0,
        ).order_by(UiRecordStep.seq.asc()).all()
        step_list = [_camel_step(s) for s in steps]
        # strip heavy screenshots for LLM
        for item in step_list:
            item.pop('screenshotB64', None)

        use_model = (model or row.model or '').strip()
        extra_prompt = (prompt if prompt is not None else row.prompt) or ''
        if use_model:
            row.model = use_model
        if prompt is not None:
            row.prompt = prompt

        system_prompt = (
            '你是资深 UI 自动化工程师。根据手工用例与录制步骤，输出更稳定的自动化步骤 JSON。'
            '只输出 JSON，不要 Markdown。禁止改 baseUrl 到无关域名，禁止删除 navigate 首步。'
        )
        user_prompt = (
            '手工用例标题: {title}\n'
            '用例步骤:\n{case_steps}\n\n'
            '预期结果:\n{expected}\n\n'
            '当前录制步骤 JSON:\n{steps}\n\n'
            '用户补充要求:\n{extra}\n\n'
            '请返回 JSON 对象：{{"steps":[{{"seq":1,"action":"navigate|click|fill|assert_visible",'
            '"selectors":[{{"strategy":"css|xpath|testid|role","value":"...","score":90}}],'
            '"inputValue":null,"assertExpr":null,"source":"ai"}}]}}\n'
            '要求：优先保留 data-testid / role / 稳定 css；合并明显多余的重复 click；'
            '按预期结果补充 assert_visible；action 仅允许上述枚举。'
        ).format(
            title=(case.title if case else ''),
            case_steps=(case.steps if case else ''),
            expected=(case.expected_results if case else ''),
            steps=json.dumps(step_list, ensure_ascii=False),
            extra=extra_prompt or '无',
        )

        from app.api.service.aiService import AIService
        model_setting = {'model': use_model} if use_model else None
        data, err = AIService.request_json(
            user_prompt,
            error_prefix='UI录制润色',
            system_prompt=system_prompt,
            model_setting=model_setting,
            user_id=user_id,
            read_timeout=120,
            max_tokens=4000,
        )
        if err:
            return None, err
        new_steps = data.get('steps') if isinstance(data, dict) else None
        if not isinstance(new_steps, list) or not new_steps:
            return None, '模型未返回有效 steps'
        # soft-delete old, insert new (keep screenshots empty)
        session.query(UiRecordStep).filter(
            UiRecordStep.session_id == row.id,
            UiRecordStep.is_delete == 0,
        ).update({'is_delete': 1})
        out = []
        for idx, item in enumerate(new_steps):
            if not isinstance(item, dict):
                continue
            action = str(item.get('action') or 'click')
            if action not in ('navigate', 'click', 'fill', 'assert_visible'):
                continue
            step = UiRecordStep(
                session_id=row.id,
                seq=int(item.get('seq') or (idx + 1)),
                action=action,
                selectors=item.get('selectors') or [],
                input_value=item.get('inputValue'),
                assert_expr=item.get('assertExpr'),
                source='ai',
                raw_event={'refined': True},
            )
            session.add(step)
            session.flush()
            out.append(_camel_step(step))
        session.commit()
        return {'list': out, 'model': use_model or ''}, ''

    @staticmethod
    def save_asset(session, session_id, export_script=True, user_id=None, project_id=None):
        row = UiRecordService._get_session(session, session_id, project_id)
        if not row:
            return None, '会话不存在'
        steps = session.query(UiRecordStep).filter(
            UiRecordStep.session_id == row.id,
            UiRecordStep.is_delete == 0,
        ).order_by(UiRecordStep.seq.asc()).all()
        if not steps:
            return None, '没有可保存的步骤'
        step_json = []
        for s in steps:
            step_json.append({
                'seq': s.seq,
                'action': s.action,
                'selectors': s.selectors or [],
                'inputValue': s.input_value,
                'assertExpr': s.assert_expr,
                'source': s.source,
            })
        # deactivate previous assets
        session.query(UiAutoAsset).filter(
            UiAutoAsset.case_id == row.case_id,
            UiAutoAsset.is_delete == 0,
            UiAutoAsset.status == 'active',
        ).update({'status': 'archived'})
        last = session.query(UiAutoAsset).filter(
            UiAutoAsset.case_id == row.case_id,
            UiAutoAsset.is_delete == 0,
        ).order_by(UiAutoAsset.version.desc()).first()
        version = (last.version + 1) if last else 1
        script_path = ''
        if export_script:
            script_path, export_err = UiRecordService.export_playwright_script(
                row.project_id, row.case_id, row.base_url, step_json, version
            )
            if export_err:
                logger.warning('export script failed: %s', export_err)
                script_path = ''
        asset = UiAutoAsset(
            project_id=row.project_id,
            case_id=row.case_id,
            engine='playwright',
            steps_json=step_json,
            script_path=script_path or None,
            version=version,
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
        session.commit()
        return {
            'assetId': asset.id,
            'caseId': row.case_id,
            'version': version,
            'scriptPath': script_path,
            'stepCount': len(step_json),
            'isAuto': 1,
        }, ''

    @staticmethod
    def get_active_asset(session, project_id, case_id):
        asset = session.query(UiAutoAsset).filter(
            UiAutoAsset.project_id == int(project_id),
            UiAutoAsset.case_id == int(case_id),
            UiAutoAsset.is_delete == 0,
            UiAutoAsset.status == 'active',
        ).order_by(UiAutoAsset.version.desc()).first()
        if not asset:
            return None, '暂无自动化资产'
        return {
            'assetId': asset.id,
            'caseId': asset.case_id,
            'projectId': asset.project_id,
            'engine': asset.engine,
            'steps': asset.steps_json or [],
            'scriptPath': asset.script_path,
            'version': asset.version,
            'model': asset.model,
            'sessionId': asset.session_id,
        }, ''

    @staticmethod
    def export_playwright_script(project_id, case_id, base_url, steps, version=1):
        try:
            root = Path(WEB_AUTOTEST_ROOT) / 'project_{}'.format(project_id)
            root.mkdir(parents=True, exist_ok=True)
            filename = 'case_{}_v{}.py'.format(case_id, version)
            path = root / filename
            lines = [
                '# -*- coding: utf-8 -*-',
                '"""Auto-generated UI automation for case {}."""'.format(case_id),
                'from playwright.sync_api import sync_playwright',
                '',
                'BASE_URL = {}'.format(json.dumps(base_url, ensure_ascii=False)),
                'STEPS = {}'.format(json.dumps(steps, ensure_ascii=False, indent=2)),
                '',
                '',
                'def _locator(page, selectors):',
                '    for item in selectors or []:',
                '        strategy = item.get("strategy") or "css"',
                '        value = item.get("value") or ""',
                '        if not value:',
                '            continue',
                '        if strategy == "xpath":',
                '            return page.locator("xpath=" + value)',
                '        if strategy == "role" and "||" in value:',
                '            role, name = value.split("||", 1)',
                '            return page.get_by_role(role, name=name)',
                '        return page.locator(value)',
                '    raise RuntimeError("no selector")',
                '',
                '',
                'def test_case_{}():'.format(case_id),
                '    with sync_playwright() as p:',
                '        browser = p.chromium.launch(headless=True)',
                '        page = browser.new_page()',
                '        for step in STEPS:',
                '            action = step.get("action")',
                '            if action == "navigate":',
                '                page.goto(step.get("inputValue") or BASE_URL)',
                '            elif action == "click":',
                '                _locator(page, step.get("selectors")).click()',
                '            elif action == "fill":',
                '                _locator(page, step.get("selectors")).fill(step.get("inputValue") or "")',
                '            elif action == "assert_visible":',
                '                _locator(page, step.get("selectors")).wait_for(state="visible")',
                '        browser.close()',
                '',
                '',
                'if __name__ == "__main__":',
                '    test_case_{}()'.format(case_id),
                '',
            ]
            path.write_text('\n'.join(lines), encoding='utf-8')
            return str(path), ''
        except Exception as exc:
            return '', str(exc)

    @staticmethod
    def generate_automation_entry(session, body, user_id=None):
        """兼容旧弹窗 POST /case/generate-automation。"""
        automation_type = str((body or {}).get('automationType') or (body or {}).get('automation_type') or 'ui').lower()
        project_id = (body or {}).get('projectId') or (body or {}).get('project_id')
        case_id = (body or {}).get('caseId') or (body or {}).get('case_id')
        if not project_id or not case_id:
            return None, 'projectId、caseId 必填'
        if automation_type == 'api':
            from app.api.service.apiAutoService import ApiAutoService
            data, err = ApiAutoService.create_session(session, body or {}, user_id=user_id)
            if err:
                return None, err
            sid = data.get('sessionId')
            return {
                'studio': True,
                'automationType': 'api',
                'sessionId': sid,
                'projectId': int(project_id),
                'caseId': int(case_id),
                'redirect': '/test-platform/case/api-auto?sessionId={}&projectId={}&caseId={}'.format(
                    sid, project_id, case_id
                ),
                'message': '请进入接口自动化工作室完成调试与生成',
                'session': data,
            }, ''
        return {
            'studio': True,
            'automationType': 'ui',
            'projectId': int(project_id),
            'caseId': int(case_id),
            'prompt': (body or {}).get('prompt') or '',
            'redirect': '/test-platform/case/ui-record?projectId={}&caseId={}'.format(project_id, case_id),
            'message': '请进入 UI 录制工作台完成生成',
        }, ''
