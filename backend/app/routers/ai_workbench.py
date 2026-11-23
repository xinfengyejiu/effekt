# encoding: UTF-8
"""AI 工作台路由。"""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.controller.aiWorkbenchController import AiWorkbenchController
from app.core.ai_executor import run_in_ai_executor
from app.core.database import get_db, get_session_factory
from app.core.response import api_failure, api_success
from app.core.security import get_current_user

router = APIRouter(tags=['ai-workbench'])


def _result(action):
    result = action()
    if isinstance(result, tuple):
        data, err_msg = result
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data=data)
    return api_success(data=result)


@router.get('/ai/workbench/sessions')
async def list_sessions(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return _result(lambda: AiWorkbenchController.list_sessions(db, user))


@router.post('/ai/workbench/sessions')
async def create_session(request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    body = await request.json()
    return _result(lambda: AiWorkbenchController.create_session(db, user, body))


@router.patch('/ai/workbench/sessions/{session_id}')
async def update_session(session_id: int, request: Request, db: Session = Depends(get_db),
                         user=Depends(get_current_user)):
    body = await request.json()
    return _result(lambda: AiWorkbenchController.update_session(db, user, session_id, body))


@router.delete('/ai/workbench/sessions/{session_id}')
async def delete_session(session_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return _result(lambda: AiWorkbenchController.delete_session(db, user, session_id))


@router.get('/ai/workbench/sessions/{session_id}/messages')
async def list_messages(session_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return _result(lambda: AiWorkbenchController.list_messages(db, user, session_id))


@router.post('/ai/workbench/sessions/{session_id}/messages')
async def post_message(session_id: int, request: Request, user=Depends(get_current_user)):
    body = await request.json()
    user_copy = dict(user or {})

    def _job():
        session = get_session_factory()()
        try:
            return _result(lambda: AiWorkbenchController.post_message(session, user_copy, session_id, body))
        finally:
            session.close()

    return await run_in_ai_executor(_job)


@router.post('/ai/workbench/sessions/{session_id}/messages/stream')
async def post_message_stream(session_id: int, request: Request, user=Depends(get_current_user)):
    """对话 / 总结 SSE 流式输出。"""
    import json as _json
    from fastapi.responses import StreamingResponse

    body = await request.json()
    user_copy = dict(user or {})

    def event_gen():
        session = get_session_factory()()
        try:
            for evt in AiWorkbenchController.iter_post_message_events(session, user_copy, session_id, body):
                yield 'data: {}\n\n'.format(_json.dumps(evt, ensure_ascii=False, default=str))
        except Exception as exc:
            yield 'data: {}\n\n'.format(_json.dumps({
                'type': 'error',
                'message': '流式失败：{}'.format(exc),
            }, ensure_ascii=False))
        finally:
            try:
                session.close()
            except Exception:
                pass

    return StreamingResponse(
        event_gen(),
        media_type='text/event-stream',
        headers={
            'Cache-Control': 'no-cache',
            'Connection': 'keep-alive',
            'X-Accel-Buffering': 'no',
        },
    )


@router.post('/ai/workbench/messages/{message_id}/save-doc-draft')
async def save_doc_draft(message_id: int, request: Request, db: Session = Depends(get_db),
                         user=Depends(get_current_user)):
    body = {}
    try:
        body = await request.json()
    except Exception:
        body = {}
    return _result(lambda: AiWorkbenchController.save_as_doc_draft(db, user, message_id, body))


@router.get('/ai/workbench/sessions/{session_id}/export-md')
async def export_markdown(session_id: int, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return _result(lambda: AiWorkbenchController.export_markdown(db, user, session_id))


@router.get('/ai/workbench/summary/preview')
async def summary_preview(request: Request, db: Session = Depends(get_db), user=Depends(get_current_user)):
    range_key = request.query_params.get('range') or 'week'
    project_id = request.query_params.get('projectId') or request.query_params.get('project_id')
    return _result(lambda: AiWorkbenchController.summary_preview(db, user, range_key, project_id=project_id))
