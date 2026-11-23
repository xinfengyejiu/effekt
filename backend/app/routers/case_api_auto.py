# encoding: UTF-8
"""接口自动化工作室 API。"""
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.service.apiAutoService import ApiAutoService
from app.core.database import get_db
from app.core.response import api_failure, api_success
from app.core.security import require_permission

router = APIRouter(tags=['case-api-auto'])


def _uid(user):
    if not user:
        return None
    return user.get('user_id') or user.get('id')


@router.post('/case/api-auto/session/create')
async def api_auto_session_create(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = ApiAutoService.create_session(db, body, user_id=_uid(user))
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.get('/case/api-auto/session/detail')
async def api_auto_session_detail(
    request: Request,
    user: dict = Depends(require_permission('case:detail')),
    db: Session = Depends(get_db),
):
    params = dict(request.query_params)
    data, err = ApiAutoService.session_detail(
        db,
        session_id=params.get('sessionId') or params.get('session_id'),
        project_id=params.get('projectId') or params.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.get('/case/api-auto/mock-documents')
async def api_auto_mock_documents(
    request: Request,
    user: dict = Depends(require_permission('case:detail')),
    db: Session = Depends(get_db),
):
    params = dict(request.query_params)
    data, err = ApiAutoService.list_mock_documents(
        db, project_id=params.get('projectId') or params.get('project_id')
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/api-auto/session/import-doc')
async def api_auto_import_doc(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = ApiAutoService.import_doc(
        db,
        session_id=body.get('sessionId') or body.get('session_id'),
        body=body,
        project_id=body.get('projectId') or body.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.get('/case/api-auto/session/operations')
async def api_auto_operations(
    request: Request,
    user: dict = Depends(require_permission('case:detail')),
    db: Session = Depends(get_db),
):
    params = dict(request.query_params)
    data, err = ApiAutoService.list_operations(
        db,
        session_id=params.get('sessionId') or params.get('session_id'),
        project_id=params.get('projectId') or params.get('project_id'),
        keyword=params.get('keyword'),
        tag=params.get('tag'),
        page_no=params.get('pageNo') or params.get('page_no') or 1,
        page_size=params.get('pageSize') or params.get('page_size') or 50,
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/api-auto/session/steps/from-operations')
async def api_auto_steps_from_ops(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = ApiAutoService.add_steps_from_operations(
        db,
        session_id=body.get('sessionId') or body.get('session_id'),
        operation_ids=body.get('operationIds') or body.get('operation_ids') or [],
        project_id=body.get('projectId') or body.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/api-auto/session/step/add')
async def api_auto_step_add(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = ApiAutoService.add_manual_step(
        db,
        session_id=body.get('sessionId') or body.get('session_id'),
        payload=body,
        project_id=body.get('projectId') or body.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/api-auto/session/step/update')
async def api_auto_step_update(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = ApiAutoService.update_step(
        db,
        session_id=body.get('sessionId') or body.get('session_id'),
        step_id=body.get('stepId') or body.get('step_id'),
        payload=body,
        project_id=body.get('projectId') or body.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/api-auto/session/step/delete')
async def api_auto_step_delete(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = ApiAutoService.delete_step(
        db,
        session_id=body.get('sessionId') or body.get('session_id'),
        step_id=body.get('stepId') or body.get('step_id'),
        project_id=body.get('projectId') or body.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/api-auto/session/step/move')
async def api_auto_step_move(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = ApiAutoService.move_step(
        db,
        session_id=body.get('sessionId') or body.get('session_id'),
        step_id=body.get('stepId') or body.get('step_id'),
        direction=body.get('direction'),
        project_id=body.get('projectId') or body.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/api-auto/session/update')
async def api_auto_session_update(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = ApiAutoService.update_session(
        db,
        session_id=body.get('sessionId') or body.get('session_id'),
        payload=body,
        project_id=body.get('projectId') or body.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/api-auto/session/debug')
async def api_auto_debug(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = ApiAutoService.debug_request(
        db,
        session_id=body.get('sessionId') or body.get('session_id'),
        payload=body,
        project_id=body.get('projectId') or body.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.get('/case/api-auto/session/script-preview')
async def api_auto_script_preview(
    request: Request,
    user: dict = Depends(require_permission('case:detail')),
    db: Session = Depends(get_db),
):
    params = dict(request.query_params)
    data, err = ApiAutoService.preview_script(
        db,
        session_id=params.get('sessionId') or params.get('session_id'),
        project_id=params.get('projectId') or params.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)


@router.post('/case/api-auto/session/save-asset')
async def api_auto_save_asset(
    request: Request,
    user: dict = Depends(require_permission('case:update')),
    db: Session = Depends(get_db),
):
    body = await request.json() or {}
    data, err = ApiAutoService.save_asset(
        db,
        session_id=body.get('sessionId') or body.get('session_id'),
        export_script=bool(body.get('exportScript', True) if 'exportScript' in body else body.get('export_script', True)),
        user_id=_uid(user),
        project_id=body.get('projectId') or body.get('project_id'),
    )
    if err:
        return api_failure(40011, msg=err)
    return api_success(data=data)
