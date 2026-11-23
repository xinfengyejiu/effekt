# encoding: UTF-8
import json
import os
import tempfile
from typing import Optional

from fastapi import APIRouter, Request, Depends, Form
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import require_permission
from app.core.response import api_success, api_failure
from app.api.controller.skillController import SkillController

router = APIRouter(tags=["skill"])


# ==================== Skill routes ====================

@router.post("/skill/create")
async def skill_create(
    request: Request,
    user: dict = Depends(require_permission("skill:create")),
    db: Session = Depends(get_db),
):
    """创建技能"""
    body = await request.json()
    controller = SkillController(body)
    try:
        create_id, err_msg = controller.skill_create()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': create_id})
    finally:
        controller.close_session()


@router.post("/skill/update")
async def skill_update(
    request: Request,
    user: dict = Depends(require_permission("skill:update")),
    db: Session = Depends(get_db),
):
    """更新技能"""
    body = await request.json()
    controller = SkillController(body)
    try:
        update_id, err_msg = controller.skill_update()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': update_id})
    finally:
        controller.close_session()


@router.post("/skill/delete")
async def skill_delete(
    request: Request,
    user: dict = Depends(require_permission("skill:delete")),
    db: Session = Depends(get_db),
):
    """删除技能"""
    body = await request.json()
    controller = SkillController(body)
    try:
        delete_id, err_msg = controller.skill_delete()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': delete_id})
    finally:
        controller.close_session()


@router.get("/skill/detail")
async def skill_detail(
    request: Request,
    user: dict = Depends(require_permission("skill:detail")),
    db: Session = Depends(get_db),
):
    """技能详情"""
    controller = SkillController(dict(request.query_params))
    try:
        ret, err_msg = controller.skill_detail()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.get("/skill/list")
async def skill_list(
    request: Request,
    user: dict = Depends(require_permission("skill:list")),
    db: Session = Depends(get_db),
):
    """技能列表"""
    controller = SkillController(dict(request.query_params))
    try:
        result = controller.skill_list()
        return api_success(data=result)
    finally:
        controller.close_session()


@router.get("/skill-rule/list")
async def skill_rule_list(
    request: Request,
    user: dict = Depends(require_permission("skill:list")),
    db: Session = Depends(get_db),
):
    """技能规则列表"""
    controller = SkillController(dict(request.query_params))
    try:
        ret, err_msg = controller.skill_rule_list()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.get("/skill/tree")
async def skill_tree(
    request: Request,
    user: dict = Depends(require_permission("skill:list")),
    db: Session = Depends(get_db),
):
    """Skill 文件夹树（供 Flow Studio / 技能配置）"""
    controller = SkillController(dict(request.query_params))
    try:
        ret, err_msg = controller.skill_tree()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.post("/skill/upload-package")
async def skill_upload_package(
    request: Request,
    projectId: Optional[str] = Form(None),
    moduleId: Optional[str] = Form(None),
    scope: Optional[str] = Form('global'),
    relativePaths: Optional[str] = Form(None),
    user: dict = Depends(require_permission("skill:create")),
    db: Session = Depends(get_db),  # noqa: ARG001
):
    """上传全局 Skill 包（默认 scope=global）；也可传 projectId 归档到项目。"""
    zip_path = None
    file_items = []
    try:
        form = await request.form()
        zip_upload = form.get('zip')
        if zip_upload is not None and getattr(zip_upload, 'filename', None):
            suffix = os.path.splitext(zip_upload.filename or '')[1] or '.zip'
            fd, zip_path = tempfile.mkstemp(prefix='skill_zip_', suffix=suffix)
            os.close(fd)
            content = await zip_upload.read()
            with open(zip_path, 'wb') as f:
                f.write(content)
        paths = []
        relative_raw = relativePaths or form.get('relativePaths')
        if relative_raw:
            try:
                parsed = json.loads(str(relative_raw))
                if isinstance(parsed, list):
                    paths = [str(p) for p in parsed]
            except Exception:
                paths = []
        upload_files = form.getlist('files') if hasattr(form, 'getlist') else []
        for idx, uf in enumerate(upload_files):
            if uf is None or not getattr(uf, 'filename', None):
                continue
            raw = await uf.read()
            rel = paths[idx] if idx < len(paths) else (uf.filename or f'file_{idx}')
            file_items.append({'relative_path': rel, 'content': raw})
        if not zip_path and not file_items:
            return api_failure(40009, msg='请上传 zip 或文件夹文件')
        controller = SkillController({
            'projectId': projectId or form.get('projectId'),
            'moduleId': moduleId or form.get('moduleId'),
            'scope': scope or form.get('scope') or 'global'
        })
        try:
            uid = (user or {}).get('id') or (user or {}).get('userId') or (user or {}).get('user_id')
            ret, err_msg = controller.skill_upload_package(
                zip_path=zip_path, file_items=file_items, user_id=uid
            )
            if err_msg:
                return api_failure(40009, msg=err_msg)
            return api_success(data=ret)
        finally:
            controller.close_session()
    except Exception as e:
        return api_failure(40009, msg=f'上传失败：{str(e)[:160]}')
    finally:
        if zip_path and os.path.exists(zip_path):
            try:
                os.remove(zip_path)
            except Exception:
                pass


# ==================== Business Rule routes ====================

@router.post("/business-rule/create")
async def business_rule_create(
    request: Request,
    user: dict = Depends(require_permission("business-rule:create")),
    db: Session = Depends(get_db),
):
    """创建业务规则"""
    body = await request.json()
    controller = SkillController(body)
    try:
        create_id, err_msg = controller.business_rule_create()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': create_id})
    finally:
        controller.close_session()


@router.post("/business-rule/update")
async def business_rule_update(
    request: Request,
    user: dict = Depends(require_permission("business-rule:update")),
    db: Session = Depends(get_db),
):
    """更新业务规则"""
    body = await request.json()
    controller = SkillController(body)
    try:
        update_id, err_msg = controller.business_rule_update()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': update_id})
    finally:
        controller.close_session()


@router.post("/business-rule/delete")
async def business_rule_delete(
    request: Request,
    user: dict = Depends(require_permission("business-rule:delete")),
    db: Session = Depends(get_db),
):
    """删除业务规则"""
    body = await request.json()
    controller = SkillController(body)
    try:
        delete_id, err_msg = controller.business_rule_delete()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': delete_id})
    finally:
        controller.close_session()


@router.get("/business-rule/detail")
async def business_rule_detail(
    request: Request,
    user: dict = Depends(require_permission("business-rule:detail")),
    db: Session = Depends(get_db),
):
    """业务规则详情"""
    controller = SkillController(dict(request.query_params))
    try:
        ret, err_msg = controller.business_rule_detail()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.get("/business-rule/list")
async def business_rule_list(
    request: Request,
    user: dict = Depends(require_permission("business-rule:list")),
    db: Session = Depends(get_db),
):
    """业务规则列表"""
    controller = SkillController(dict(request.query_params))
    try:
        result = controller.business_rule_list()
        return api_success(data=result)
    finally:
        controller.close_session()
