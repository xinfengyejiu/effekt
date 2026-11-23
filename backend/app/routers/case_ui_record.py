# encoding: UTF-8
"""UI 自动化录制 API。"""
import asyncio

from fastapi import APIRouter, Depends, Request, WebSocket, WebSocketDisconnect
from sqlalchemy.orm import Session

from app.api.service.uiRecordService import UiRecordService
from app.core.database import get_db, get_session_factory
from app.core.response import api_failure, api_success
from app.core.security import require_permission

router = APIRouter(tags=['case-ui-record'])


def _uid(user):
    if not user:
        return None
    return user.get('user_id') or user.get('id')


def _run_db(fn, *args, **kwargs):
    """在工作线程中执行同步 Playwright/DB 逻辑，避免卡住 asyncio 事件循环。"""
    db = get_session_factory()()
    try:
        return fn(db, *args, **kwargs)
    finally:
        db.close()


async def _to_thread(fn, *args, **kwargs):
    """兼容 Python 3.8（无 asyncio.to_thread）。"""
    loop = asyncio.get_event_loop()
    return await loop.run_in_executor(
        None,
        lambda: fn(*args, **kwargs),
    )


@router.post('/case/generate-automation')
async def generate_automation(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json()
    data, err = UiRecordService.generate_automation_entry(db, body or {}, user_id=_uid(user))
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data, message=data.get('message') or '')


@router.post('/case/ui-record/session/create')
async def ui_record_session_create(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
):
    body = await request.json()
    data, err = await _to_thread(
        _run_db,
        UiRecordService.create_session,
        project_id=(body or {}).get('projectId') or (body or {}).get('project_id'),
        case_id=(body or {}).get('caseId') or (body or {}).get('case_id'),
        base_url=(body or {}).get('baseUrl') or (body or {}).get('base_url'),
        model=(body or {}).get('model'),
        prompt=(body or {}).get('prompt'),
        user_id=_uid(user),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.get('/case/ui-record/session/detail')
async def ui_record_session_detail(
    request: Request,
    user: dict = Depends(require_permission('case:detail')),
    db: Session = Depends(get_db),
):
    params = dict(request.query_params)
    data, err = UiRecordService.session_detail(
        db,
        session_id=params.get('sessionId') or params.get('session_id'),
        project_id=params.get('projectId') or params.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.get('/case/ui-record/session/frame')
async def ui_record_session_frame(
    request: Request,
    user: dict = Depends(require_permission('case:detail')),
):
    params = dict(request.query_params)
    data, err = await _to_thread(
        _run_db,
        UiRecordService.get_frame,
        session_id=params.get('sessionId') or params.get('session_id'),
        project_id=params.get('projectId') or params.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/start')
async def ui_record_session_start(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json()
    data, err = UiRecordService.start_recording(
        db,
        session_id=(body or {}).get('sessionId') or (body or {}).get('session_id'),
        project_id=(body or {}).get('projectId') or (body or {}).get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/stop')
async def ui_record_session_stop(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json()
    data, err = UiRecordService.stop_recording(
        db,
        session_id=(body or {}).get('sessionId') or (body or {}).get('session_id'),
        project_id=(body or {}).get('projectId') or (body or {}).get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/close')
async def ui_record_session_close(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json()
    data, err = UiRecordService.close_session(
        db,
        session_id=(body or {}).get('sessionId') or (body or {}).get('session_id'),
        project_id=(body or {}).get('projectId') or (body or {}).get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/input')
async def ui_record_session_input(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
):
    body = await request.json()
    session_id = (body or {}).get('sessionId') or (body or {}).get('session_id')
    project_id = (body or {}).get('projectId') or (body or {}).get('project_id')
    data, err = await _to_thread(
        _run_db,
        UiRecordService.handle_input,
        session_id,
        body or {},
        project_id=project_id,
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.get('/case/ui-record/session/steps')
async def ui_record_session_steps(
    request: Request,
    user: dict = Depends(require_permission('case:detail')),
    db: Session = Depends(get_db),
):
    params = dict(request.query_params)
    data, err = UiRecordService.list_steps(
        db,
        session_id=params.get('sessionId') or params.get('session_id'),
        project_id=params.get('projectId') or params.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.put('/case/ui-record/session/steps')
async def ui_record_session_steps_put(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json()
    data, err = UiRecordService.replace_steps(
        db,
        session_id=(body or {}).get('sessionId') or (body or {}).get('session_id'),
        steps=(body or {}).get('steps') or [],
        project_id=(body or {}).get('projectId') or (body or {}).get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/assert')
async def ui_record_session_assert(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json()
    data, err = UiRecordService.add_assert_step(
        db,
        session_id=(body or {}).get('sessionId') or (body or {}).get('session_id'),
        payload=body or {},
        project_id=(body or {}).get('projectId') or (body or {}).get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/step/delete')
async def ui_record_session_step_delete(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json()
    data, err = UiRecordService.delete_step(
        db,
        session_id=(body or {}).get('sessionId') or (body or {}).get('session_id'),
        step_id=(body or {}).get('stepId') or (body or {}).get('step_id'),
        project_id=(body or {}).get('projectId') or (body or {}).get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/step/add')
async def ui_record_session_step_add(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = UiRecordService.add_manual_step(
        db,
        session_id=body.get('sessionId') or body.get('session_id'),
        payload=body,
        project_id=body.get('projectId') or body.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/step/update')
async def ui_record_session_step_update(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = UiRecordService.update_step(
        db,
        session_id=body.get('sessionId') or body.get('session_id'),
        step_id=body.get('stepId') or body.get('step_id'),
        payload=body,
        project_id=body.get('projectId') or body.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/step/move')
async def ui_record_session_step_move(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = UiRecordService.move_step(
        db,
        session_id=body.get('sessionId') or body.get('session_id'),
        step_id=body.get('stepId') or body.get('step_id'),
        direction=body.get('direction'),
        project_id=body.get('projectId') or body.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/ai-refine')
async def ui_record_session_ai_refine(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json()
    data, err = UiRecordService.ai_refine(
        db,
        session_id=(body or {}).get('sessionId') or (body or {}).get('session_id'),
        model=(body or {}).get('model'),
        prompt=(body or {}).get('prompt'),
        user_id=_uid(user),
        project_id=(body or {}).get('projectId') or (body or {}).get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/replay')
async def ui_record_session_replay(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
):
    body = await request.json() or {}
    data, err = await _to_thread(
        _run_db,
        UiRecordService.replay,
        session_id=body.get('sessionId') or body.get('session_id'),
        project_id=body.get('projectId') or body.get('project_id'),
        mode=body.get('mode') or 'all',
        step_index=body.get('stepIndex') if body.get('stepIndex') is not None else body.get('step_index'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/save')
async def ui_record_session_save(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json()
    export_script = (body or {}).get('exportScript')
    if export_script is None:
        export_script = True
    data, err = UiRecordService.save_asset(
        db,
        session_id=(body or {}).get('sessionId') or (body or {}).get('session_id'),
        export_script=bool(export_script),
        user_id=_uid(user),
        project_id=(body or {}).get('projectId') or (body or {}).get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data, message='已保存 UI 自动化资产')


@router.get('/case/ui-record/asset')
async def ui_record_asset(
    request: Request,
    user: dict = Depends(require_permission('case:detail')),
    db: Session = Depends(get_db),
):
    params = dict(request.query_params)
    data, err = UiRecordService.get_active_asset(
        db,
        project_id=params.get('projectId') or params.get('project_id'),
        case_id=params.get('caseId') or params.get('case_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/ui-record/session/export')
async def ui_record_session_export(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    """单独导出 Playwright 脚本（同时保存资产）。"""
    body = await request.json()
    data, err = UiRecordService.save_asset(
        db,
        session_id=(body or {}).get('sessionId') or (body or {}).get('session_id'),
        export_script=True,
        user_id=_uid(user),
        project_id=(body or {}).get('projectId') or (body or {}).get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data, message='已导出 Playwright 脚本')


@router.websocket('/case/ui-record/session/stream')
async def ui_record_session_stream(websocket: WebSocket):
    """画面轮询式推送（token + sessionId 查询参数）。"""
    await websocket.accept()
    params = dict(websocket.query_params)
    session_id = params.get('sessionId') or params.get('session_id')
    token = params.get('token') or params.get('wsToken')
    if not session_id or not token:
        await websocket.send_json({'type': 'error', 'message': '缺少 sessionId/token'})
        await websocket.close()
        return
    db = get_session_factory()()
    try:
        from app.api.model.uiRecordModel import UiRecordSession
        row = db.query(UiRecordSession).filter(
            UiRecordSession.id == int(session_id),
            UiRecordSession.is_delete == 0,
        ).first()
        if not row or row.ws_token != token:
            await websocket.send_json({'type': 'error', 'message': '会话鉴权失败'})
            await websocket.close()
            return
        while True:
            data, err = UiRecordService.get_frame(db, session_id)
            if err:
                await websocket.send_json({'type': 'error', 'message': err})
                await asyncio.sleep(1.5)
                continue
            await websocket.send_json({
                'type': 'frame',
                'frameB64': data.get('frameB64'),
                'currentUrl': data.get('currentUrl'),
                'status': data.get('status'),
            })
            await asyncio.sleep(0.8)
    except WebSocketDisconnect:
        pass
    except Exception as exc:
        try:
            await websocket.send_json({'type': 'error', 'message': str(exc)})
        except Exception:
            pass
    finally:
        db.close()
