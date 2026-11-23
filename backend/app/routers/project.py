# encoding: UTF-8
from fastapi import APIRouter, Request, Depends
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import require_permission
from app.core.response import api_success, api_failure
from app.api.controller.projectController import ProjectController
from app.api.controller.projectHookController import ProjectHookController
from app.api.controller.projectCodePrdController import ProjectCodePrdController
from app.api.controller.projectUnitTestController import ProjectUnitTestController
from app.api.service.projectQualityMetricsService import ProjectQualityMetricsService

router = APIRouter(tags=["project"])


# ==================== ProjectController routes ====================

@router.get("/project/list")
async def project_list(
    request: Request,
    user: dict = Depends(require_permission("project:list")),
    db: Session = Depends(get_db),
):
    """项目列表"""
    controller = ProjectController(dict(request.query_params))
    try:
        result = controller.project_list()
        return api_success(data=result)
    finally:
        controller.close_session()


@router.get("/project/detail")
async def project_detail(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    """项目详情"""
    controller = ProjectController(dict(request.query_params))
    try:
        ret, err_msg = controller.project_detail()
        if err_msg:
            return api_failure(40011, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.get("/project/{project_id}/quality-dashboard")
async def project_quality_dashboard(
    project_id: int,
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    """项目质量驾驶舱指标（只读聚合）"""
    params = dict(request.query_params)
    time_range = params.get('timeRange') or params.get('time_range') or 'last_24h'
    try:
        data = ProjectQualityMetricsService.collect(db, project_id, time_range=time_range)
        return api_success(data=data)
    except Exception as exc:
        return api_failure(40011, msg=str(exc)[:200])


@router.get("/project/{project_id}/release-checklist")
async def project_release_checklist_get(
    project_id: int,
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    """提测检查单（与质量助手 precheck 同源）"""
    params = dict(request.query_params)
    time_range = params.get('timeRange') or params.get('time_range') or 'last_24h'
    try:
        data = ProjectQualityMetricsService.release_checklist(db, project_id, time_range=time_range)
        return api_success(data=data)
    except Exception as exc:
        return api_failure(40011, msg=str(exc)[:200])


@router.post("/project/{project_id}/release-checklist")
async def project_release_checklist_post(
    project_id: int,
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    """生成提测检查单（POST，可带 timeRange）"""
    body = await request.json() or {}
    time_range = body.get('timeRange') or body.get('time_range') or 'last_24h'
    try:
        data = ProjectQualityMetricsService.release_checklist(db, project_id, time_range=time_range)
        return api_success(data=data)
    except Exception as exc:
        return api_failure(40011, msg=str(exc)[:200])


@router.post("/project/create")
async def project_create(
    request: Request,
    user: dict = Depends(require_permission("project:create")),
    db: Session = Depends(get_db),
):
    """创建项目"""
    body = await request.json()
    controller = ProjectController(body)
    try:
        create_id, err_msg = controller.project_create()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': create_id})
    finally:
        controller.close_session()


@router.post("/project/update")
async def project_update(
    request: Request,
    user: dict = Depends(require_permission("project:update")),
    db: Session = Depends(get_db),
):
    """更新项目"""
    body = await request.json()
    controller = ProjectController(body)
    try:
        update_id, err_msg = controller.project_update()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': update_id})
    finally:
        controller.close_session()


@router.post("/project/delete")
async def project_delete(
    request: Request,
    user: dict = Depends(require_permission("project:delete")),
    db: Session = Depends(get_db),
):
    """删除项目"""
    body = await request.json()
    controller = ProjectController(body)
    try:
        delete_id, err_msg = controller.project_delete()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': delete_id})
    finally:
        controller.close_session()


# ==================== Environment routes ====================

@router.get("/environment/list")
async def environment_list(
    request: Request,
    user: dict = Depends(require_permission("environment:list")),
    db: Session = Depends(get_db),
):
    """环境列表"""
    controller = ProjectController(dict(request.query_params))
    try:
        result = controller.environment_list()
        return api_success(data=result)
    finally:
        controller.close_session()


@router.post("/environment/create")
async def environment_create(
    request: Request,
    user: dict = Depends(require_permission("environment:create")),
    db: Session = Depends(get_db),
):
    """创建环境"""
    body = await request.json()
    controller = ProjectController(body)
    try:
        create_id, err_msg = controller.environment_create()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': create_id})
    finally:
        controller.close_session()


@router.post("/environment/update")
async def environment_update(
    request: Request,
    user: dict = Depends(require_permission("environment:update")),
    db: Session = Depends(get_db),
):
    """更新环境"""
    body = await request.json()
    controller = ProjectController(body)
    try:
        update_id, err_msg = controller.environment_update()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': update_id})
    finally:
        controller.close_session()


@router.post("/environment/delete")
async def environment_delete(
    request: Request,
    user: dict = Depends(require_permission("environment:delete")),
    db: Session = Depends(get_db),
):
    """删除环境"""
    body = await request.json()
    controller = ProjectController(body)
    try:
        delete_id, err_msg = controller.environment_delete()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': delete_id})
    finally:
        controller.close_session()


# ==================== Project Member routes ====================

@router.get("/project/member/list")
async def project_member_list(
    request: Request,
    user: dict = Depends(require_permission("project_member:list")),
    db: Session = Depends(get_db),
):
    """项目成员列表"""
    controller = ProjectController(dict(request.query_params))
    try:
        result = controller.member_list()
        return api_success(data=result)
    finally:
        controller.close_session()


@router.post("/project/member/create")
async def project_member_create(
    request: Request,
    user: dict = Depends(require_permission("project_member:create")),
    db: Session = Depends(get_db),
):
    """创建项目成员"""
    body = await request.json()
    controller = ProjectController(body)
    try:
        result, err_msg = controller.member_create()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data=result)
    finally:
        controller.close_session()


# ==================== ProjectHookController routes ====================

@router.get("/project/hook/list")
async def project_hook_list(
    request: Request,
    user: dict = Depends(require_permission("project_hook:list")),
    db: Session = Depends(get_db),
):
    """项目Hook列表"""
    controller = ProjectHookController(dict(request.query_params))
    try:
        result = controller.hook_list()
        return api_success(data=result)
    finally:
        controller.close_session()


@router.get("/project/hook/detail")
async def project_hook_detail(
    request: Request,
    user: dict = Depends(require_permission("project_hook:detail")),
    db: Session = Depends(get_db),
):
    """项目Hook详情"""
    controller = ProjectHookController(dict(request.query_params))
    try:
        ret, err_msg = controller.hook_detail()
        if err_msg:
            return api_failure(40011, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.post("/project/hook/create")
async def project_hook_create(
    request: Request,
    user: dict = Depends(require_permission("project_hook:create")),
    db: Session = Depends(get_db),
):
    """创建项目Hook"""
    body = await request.json()
    controller = ProjectHookController(body)
    try:
        create_id, err_msg = controller.hook_create()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': create_id})
    finally:
        controller.close_session()


@router.post("/project/hook/update")
async def project_hook_update(
    request: Request,
    user: dict = Depends(require_permission("project_hook:update")),
    db: Session = Depends(get_db),
):
    """更新项目Hook"""
    body = await request.json()
    controller = ProjectHookController(body)
    try:
        update_id, err_msg = controller.hook_update()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': update_id})
    finally:
        controller.close_session()


@router.post("/project/hook/delete")
async def project_hook_delete(
    request: Request,
    user: dict = Depends(require_permission("project_hook:delete")),
    db: Session = Depends(get_db),
):
    """删除项目Hook"""
    body = await request.json()
    controller = ProjectHookController(body)
    try:
        delete_id, err_msg = controller.hook_delete()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': delete_id})
    finally:
        controller.close_session()


@router.post("/project/hook/send")
async def project_hook_send(
    request: Request,
    user: dict = Depends(require_permission("project_hook:send")),
    db: Session = Depends(get_db),
):
    """发送项目Hook"""
    body = await request.json()
    controller = ProjectHookController(body)
    try:
        success, result = controller.hook_send()
        if not success:
            return api_failure(40009, msg=str(result))
        return api_success(data=result)
    finally:
        controller.close_session()


# ==================== ProjectCodePrdController routes ====================

@router.get("/project/code-prd/config")
async def project_code_prd_config_detail(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    """代码PRD配置详情"""
    controller = ProjectCodePrdController(dict(request.query_params))
    try:
        ret, err_msg = controller.config_detail()
        if err_msg:
            return api_failure(40011, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.post("/project/code-prd/config/save")
async def project_code_prd_config_save(
    request: Request,
    user: dict = Depends(require_permission("project:update")),
    db: Session = Depends(get_db),
):
    """保存代码PRD配置"""
    body = await request.json()
    controller = ProjectCodePrdController(body)
    try:
        save_id, err_msg = controller.config_save()
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data={'id': save_id})
    finally:
        controller.close_session()


@router.get("/project/code-prd/branches")
async def project_code_prd_branches(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    """代码PRD分支列表"""
    controller = ProjectCodePrdController(dict(request.query_params))
    try:
        branches, err_msg = controller.branch_list()
        if err_msg:
            return api_failure(40011, msg=err_msg)
        return api_success(data={'list': branches})
    finally:
        controller.close_session()


@router.get("/project/git-repos")
async def project_git_repos(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    """项目多代码仓库列表"""
    controller = ProjectCodePrdController(dict(request.query_params))
    try:
        ret, err_msg = controller.git_repo_list()
        if err_msg:
            return api_failure(40011, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.post("/project/git-repos/save")
async def project_git_repos_save(
    request: Request,
    user: dict = Depends(require_permission("project:update")),
    db: Session = Depends(get_db),
):
    """新增/更新项目代码仓库"""
    body = await request.json()
    controller = ProjectCodePrdController(body or {})
    try:
        ret, err_msg = controller.git_repo_save()
        if err_msg:
            return api_failure(40012, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.post("/project/git-repos/delete")
async def project_git_repos_delete(
    request: Request,
    user: dict = Depends(require_permission("project:update")),
    db: Session = Depends(get_db),
):
    """删除项目代码仓库"""
    body = await request.json()
    controller = ProjectCodePrdController(body or {})
    try:
        ret, err_msg = controller.git_repo_delete()
        if err_msg:
            return api_failure(40012, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.get("/project/code-prd/list")
async def project_code_prd_list(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    """代码PRD记录列表"""
    controller = ProjectCodePrdController(dict(request.query_params))
    try:
        ret, err_msg = controller.record_list()
        if err_msg:
            return api_failure(40011, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.get("/project/code-prd/detail")
async def project_code_prd_detail(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    """代码PRD记录详情"""
    controller = ProjectCodePrdController(dict(request.query_params))
    try:
        ret, err_msg = controller.record_detail()
        if err_msg:
            return api_failure(40011, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.post("/project/code-prd/generate")
async def project_code_prd_generate(
    request: Request,
    user: dict = Depends(require_permission("project:update")),
    db: Session = Depends(get_db),
):
    """生成代码PRD"""
    from flask import g
    try:
        g.current_user_id = user.get('user_id')
    except Exception:
        pass
    body = await request.json()
    if isinstance(body, dict) and not body.get('createdBy') and not body.get('created_by'):
        body = dict(body)
        body['createdBy'] = user.get('user_id')
    controller = ProjectCodePrdController(body)
    try:
        record_id, err_msg = controller.generate()
        if err_msg:
            return api_failure(40012, msg=err_msg, data={'id': record_id})
        return api_success(data={'id': record_id})
    finally:
        controller.close_session()


@router.get("/project/code-prd/export-docx")
async def project_code_prd_export_docx(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    """导出代码PRD文档"""
    controller = ProjectCodePrdController(dict(request.query_params))
    try:
        file_obj, filename, err_msg = controller.export_docx()
        if err_msg:
            return api_failure(40012, msg=err_msg)
        return StreamingResponse(
            file_obj,
            media_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            headers={'Content-Disposition': f'attachment; filename="{filename}"'}
        )
    except Exception as e:
        return api_failure(40012, msg=f'导出失败：{str(e)[:100]}')
    finally:
        controller.close_session()


# ==================== ProjectUnitTestController routes ====================

@router.post("/project/unit-test/detect")
async def project_unit_test_detect(
    request: Request,
    user: dict = Depends(require_permission("project:update")),
    db: Session = Depends(get_db),
):
    """扫描仓库并返回语言/框架猜测与候选源文件"""
    body = await request.json()
    controller = ProjectUnitTestController(body or {})
    try:
        ret, err_msg = controller.detect()
        if err_msg:
            return api_failure(40016, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.get("/project/unit-test/commits")
async def project_unit_test_commits(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    """列出分支最近提交，用于按提交增量生成单测"""
    controller = ProjectUnitTestController(dict(request.query_params))
    try:
        ret, err_msg = controller.commits()
        if err_msg:
            return api_failure(40016, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.post("/project/unit-test/generate")
async def project_unit_test_generate(
    request: Request,
    user: dict = Depends(require_permission("project:update")),
    db: Session = Depends(get_db),
):
    """启动代码转单元测试任务"""
    from flask import g
    try:
        g.current_user_id = user.get('user_id')
    except Exception:
        pass
    body = await request.json()
    if isinstance(body, dict) and not body.get('createdBy') and not body.get('created_by'):
        body = dict(body)
        body['createdBy'] = user.get('user_id')
    controller = ProjectUnitTestController(body or {})
    try:
        record_id, err_msg = controller.generate()
        if err_msg:
            return api_failure(40012, msg=err_msg, data={'id': record_id})
        return api_success(data={'id': record_id, 'message': '单元测试生成任务已启动'})
    finally:
        controller.close_session()


@router.get("/project/unit-test/list")
async def project_unit_test_list(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    controller = ProjectUnitTestController(dict(request.query_params))
    try:
        ret, err_msg = controller.record_list()
        if err_msg:
            return api_failure(40016, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.get("/project/unit-test/detail")
async def project_unit_test_detail(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    controller = ProjectUnitTestController(dict(request.query_params))
    try:
        ret, err_msg = controller.record_detail()
        if err_msg:
            return api_failure(40016, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.get("/project/unit-test/progress")
async def project_unit_test_progress(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    controller = ProjectUnitTestController(dict(request.query_params))
    try:
        ret, err_msg = controller.progress()
        if err_msg:
            return api_failure(40016, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.get("/project/unit-test/file")
async def project_unit_test_file(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    controller = ProjectUnitTestController(dict(request.query_params))
    try:
        ret, err_msg = controller.read_file()
        if err_msg:
            return api_failure(40016, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()


@router.get("/project/unit-test/export-zip")
async def project_unit_test_export_zip(
    request: Request,
    user: dict = Depends(require_permission("project:detail")),
    db: Session = Depends(get_db),
):
    controller = ProjectUnitTestController(dict(request.query_params))
    try:
        file_obj, filename, err_msg = controller.export_zip()
        if err_msg:
            return api_failure(40016, msg=err_msg)
        return StreamingResponse(
            file_obj,
            media_type='application/zip',
            headers={'Content-Disposition': f'attachment; filename="{filename}"'}
        )
    except Exception as e:
        return api_failure(40016, msg=f'导出失败：{str(e)[:100]}')
    finally:
        controller.close_session()


@router.post("/project/unit-test/cancel")
async def project_unit_test_cancel(
    request: Request,
    user: dict = Depends(require_permission("project:update")),
    db: Session = Depends(get_db),
):
    body = await request.json()
    controller = ProjectUnitTestController(body or {})
    try:
        record_id, err_msg = controller.cancel()
        if err_msg:
            return api_failure(40012, msg=err_msg)
        return api_success(data={'id': record_id, 'message': '已取消'})
    finally:
        controller.close_session()


@router.post("/project/unit-test/run")
async def project_unit_test_run(
    request: Request,
    user: dict = Depends(require_permission("project:update")),
    db: Session = Depends(get_db),
):
    """执行已生成的单元测试并回写结果"""
    body = await request.json()
    controller = ProjectUnitTestController(body or {})
    try:
        ret, err_msg = controller.run_tests()
        if err_msg:
            return api_failure(40012, msg=err_msg)
        return api_success(data=ret)
    finally:
        controller.close_session()
