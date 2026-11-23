# encoding: UTF-8
from fastapi import APIRouter, Request, Depends
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import require_permission
from app.core.response import api_success, api_failure
from app.api.controller.aiFlowController import AiFlowController

router = APIRouter()


def _ai_response(controller, action, id_key='id'):
    try:
        result = action()
        if isinstance(result, tuple) and len(result) == 2:
            ret, err_msg = result
        else:
            ret, err_msg = result, ''
        if err_msg:
            return api_failure(40009, msg=err_msg)
        if isinstance(ret, int):
            return api_success(data={id_key: ret})
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.post("/ai/flow/create")
async def ai_flow_create(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:create")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(await request.json())
    return _ai_response(controller, controller.flow_create)


@router.post("/ai/flow/update")
async def ai_flow_update(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:update")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(await request.json())
    return _ai_response(controller, controller.flow_update)


@router.post("/ai/flow/delete")
async def ai_flow_delete(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:delete")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(await request.json())
    return _ai_response(controller, controller.flow_delete)


@router.get("/ai/flow/list")
async def ai_flow_list(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:list")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(dict(request.query_params))
    return _ai_response(controller, controller.flow_list)


@router.get("/ai/flow/detail")
async def ai_flow_detail(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:detail")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(dict(request.query_params))
    return _ai_response(controller, controller.flow_detail)


@router.post("/ai/flow/execute")
async def ai_flow_execute(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:execute")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(await request.json())
    # FastAPI 下注入 user_id 到 flask.g 兼容层
    try:
        from flask import g
        g.current_user_id = user.get('user_id') or user.get('id')
    except Exception:
        pass
    return _ai_response(controller, controller.flow_execute)


@router.post("/ai/flow/execution/resume")
async def ai_flow_resume(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:execute")),
    db: Session = Depends(get_db),
):
    body = await request.json()
    controller = AiFlowController(body)
    try:
        from flask import g
        g.current_user_id = user.get('user_id') or user.get('id')
    except Exception:
        pass
    return _ai_response(controller, controller.flow_resume)


@router.post("/ai/flow/execution/cancel")
async def ai_flow_cancel(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:execute")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(await request.json())
    return _ai_response(controller, controller.flow_cancel)


@router.post("/ai/flow/validate")
async def ai_flow_validate(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:detail")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(await request.json())
    return _ai_response(controller, controller.flow_validate)


@router.get("/ai/flow/execution/list")
async def ai_flow_execution_list(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:detail")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(dict(request.query_params))
    return _ai_response(controller, controller.execution_list)


@router.get("/ai/flow/execution/detail")
async def ai_flow_execution_detail(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:detail")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(dict(request.query_params))
    return _ai_response(controller, controller.execution_detail)


@router.get("/ai/flow/capabilities")
async def ai_flow_capabilities(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:list")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(dict(request.query_params))
    return _ai_response(controller, controller.capability_list)


@router.get("/ai/flow/feature-keys")
async def ai_flow_feature_keys(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:list")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(dict(request.query_params))
    return _ai_response(controller, controller.feature_key_list)


@router.get("/ai/flow/binding/list")
async def ai_flow_binding_list(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:list")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(dict(request.query_params))
    return _ai_response(controller, controller.binding_list)


@router.get("/ai/flow/binding/get")
async def ai_flow_binding_get(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:detail")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(dict(request.query_params))
    return _ai_response(controller, controller.binding_get)


@router.post("/ai/flow/binding/upsert")
async def ai_flow_binding_upsert(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:update")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(await request.json())
    try:
        from flask import g
        g.current_user_id = user.get('user_id') or user.get('id')
    except Exception:
        pass
    return _ai_response(controller, controller.binding_upsert)


@router.post("/ai/flow/binding/delete")
async def ai_flow_binding_delete(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:update")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(await request.json())
    return _ai_response(controller, controller.binding_delete)


@router.get("/ai/flow/templates")
async def ai_flow_templates(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:list")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(dict(request.query_params))
    return _ai_response(controller, controller.template_list)


@router.post("/ai/flow/templates/install")
async def ai_flow_templates_install(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:create")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(await request.json())
    try:
        from flask import g
        g.current_user_id = user.get('user_id') or user.get('id')
    except Exception:
        pass
    return _ai_response(controller, controller.template_install)


@router.post("/ai/flow/copy")
async def ai_flow_copy(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:create")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(await request.json())
    try:
        from flask import g
        g.current_user_id = user.get('user_id') or user.get('id')
    except Exception:
        pass
    return _ai_response(controller, controller.flow_copy)


@router.post("/ai/flow/publish")
async def ai_flow_publish(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:update")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(await request.json())
    try:
        from flask import g
        g.current_user_id = user.get('user_id') or user.get('id')
    except Exception:
        pass
    return _ai_response(controller, controller.flow_publish)


@router.get("/ai/flow/versions")
async def ai_flow_versions(
    request: Request,
    user: dict = Depends(require_permission("ai_flow:detail")),
    db: Session = Depends(get_db),
):
    controller = AiFlowController(dict(request.query_params))
    return _ai_response(controller, controller.flow_versions)
