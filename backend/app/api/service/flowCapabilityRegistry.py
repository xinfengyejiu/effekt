# encoding: UTF-8
"""平台工作流能力注册表：元数据 + Adapter（写操作一律走现有 Service）。"""
from __future__ import print_function

import json
import logging

logger = logging.getLogger(__name__)


def _cap(key, name, group, permission='', write=False, implemented=True, input_schema=None, output_schema=None):
    return {
        'key': key,
        'name': name,
        'group': group,
        'permission': permission,
        'write': bool(write),
        'implemented': bool(implemented),
        'inputSchema': input_schema or {},
        'outputSchema': output_schema or {},
    }


# 全平台能力挂点（元数据先全量；Adapter 按 implemented 标记）
CAPABILITY_DEFS = [
    # 用例
    _cap('case.generate_outline', '生成测点大纲', '用例周期', 'document:generate', True),
    _cap('case.generate_cases', '按测点生成用例', '用例周期', 'document:generate', True),
    _cap('case.import_cases', '导入用例', '用例周期', 'document:generate', True),
    _cap('case.coverage', '测点覆盖分析', '用例周期', 'document:detail', False),
    _cap('case.list_filter', '用例列表筛选', '用例周期', 'case:list', False),
    _cap('case.update_test_points', '更新测点勾选', '用例周期', 'document:generate', True),
    # 计划
    _cap('plan.summary', '计划汇总', '计划执行', 'plan:list', False),
    _cap('plan.create', '创建测试计划', '计划执行', 'plan:create', True, implemented=False),
    _cap('plan.add_cases', '计划添加用例', '计划执行', 'plan:update', True, implemented=False),
    _cap('automation.trigger', '触发计划自动化', '计划执行', 'automation:execute', True, implemented=False),
    # Bug
    _cap('bug.list_open', '未关闭 Bug 列表', '缺陷', 'bug:list', False),
    _cap('bug.stats', 'Bug 统计', '缺陷', 'bug:list', False),
    _cap('bug.create', '创建 Bug', '缺陷', 'bug:create', True, implemented=False),
    # 文档
    _cap('document.list', '文档列表', '文档需求', 'document:list', False),
    _cap('document.sync_code_prd', '同步代码PRD', '文档需求', 'project:update', True, implemented=False),
    _cap('project.generate_unit_tests', '代码转单元测试', '文档需求', 'project:update', True, implemented=True),
    _cap('requirement_qa.ask', '需求问答', '文档需求', 'document:detail', False, implemented=False),
    # 契约/巡检
    _cap('contract.list_breaking', '契约 breaking 汇总', '契约巡检', 'contract:list', False),
    _cap('contract.run_suite', '执行契约套件', '契约巡检', 'contract:execute', True),
    _cap('inspection.list_failures', '巡检失败列表', '契约巡检', 'inspection:list', False),
    _cap('inspection.analyze', '巡检失败分析', '契约巡检', 'inspection:detail', False, implemented=False),
    # 精准
    _cap('precise.quality_gate', '精准门禁状态', '精准门禁', 'precise:list', False),
    _cap('precise.analyze', '精准变更分析', '精准门禁', 'precise:execute', True, implemented=False),
    _cap('precise.recommend', '精准用例推荐', '精准门禁', 'precise:list', False, implemented=False),
    # AI 质量
    _cap('ai_review.run', 'AI 测试评审', 'AI质量', 'ai_review:execute', True, implemented=False),
    _cap('ai_workload.estimate', 'AI 工作量预估', 'AI质量', 'ai_workload:execute', True, implemented=False),
    _cap('ai_case_quality.summary', 'AI 用例质量汇总', 'AI质量', 'case:list', False),
    _cap('ai_report.generate', '生成 AI 质量报告', 'AI质量', 'ai_report:create', True, implemented=False),
    # 自动化
    _cap('api_auto.save_asset', '保存接口自动化资产', '自动化资产', 'case:update', True, implemented=False),
    _cap('api_auto.debug', '接口调试', '自动化资产', 'case:update', True, implemented=False),
    _cap('ui_record.save_asset', '保存 UI 录制资产', '自动化资产', 'case:update', True, implemented=False),
    _cap('mobile.run', '移动自动化执行', '自动化资产', 'mobile:execute', True, implemented=False),
    # 质量聚合
    _cap('quality.dashboard', '质量驾驶舱指标', '质量门禁', 'project:detail', False),
    _cap('quality.release_checklist', '提测检查单', '质量门禁', 'project:detail', False),
    # 中枢原语
    _cap('agent.execute', '执行 Agent', '中枢原语', 'ai_agent:execute', True),
    _cap('tool.execute', '执行 Tool', '中枢原语', 'ai_tool:execute', True),
    _cap('mcp.call', '调用 MCP', '中枢原语', 'ai_mcp:execute', True, implemented=False),
    # 协作
    _cap('doc_share.publish', '发布文档分享', '协作', 'doc_share:create', True, implemented=False),
]

FEATURE_KEYS = [
    {'key': 'case.ai_generate', 'name': 'AI 生成用例', 'group': '用例周期'},
    {'key': 'ai.review', 'name': 'AI 测试评审', 'group': 'AI质量'},
    {'key': 'ai.workload', 'name': 'AI 工作量预估', 'group': 'AI质量'},
    {'key': 'inspection.analyze', 'name': '巡检失败分析', 'group': '契约巡检'},
    {'key': 'contract.precheck', 'name': '契约/提测预检', 'group': '质量门禁'},
    {'key': 'quality.release_checklist', 'name': '提测检查单', 'group': '质量门禁'},
    {'key': 'report.ai_summary', 'name': '报告 AI 摘要', 'group': '用例周期'},
    {'key': 'precise.gate', 'name': '精准门禁', 'group': '精准门禁'},
]


class FlowCapabilityRegistry(object):

    @staticmethod
    def list_capabilities(group=None, implemented_only=False):
        items = list(CAPABILITY_DEFS)
        if group:
            items = [c for c in items if c['group'] == group]
        if implemented_only:
            items = [c for c in items if c.get('implemented')]
        groups = []
        seen = set()
        for c in CAPABILITY_DEFS:
            if c['group'] not in seen:
                seen.add(c['group'])
                groups.append(c['group'])
        return {'list': items, 'groups': groups, 'total': len(items)}

    @staticmethod
    def get(key):
        for c in CAPABILITY_DEFS:
            if c['key'] == key:
                return c
        return None

    @staticmethod
    def list_feature_keys():
        return {'list': FEATURE_KEYS, 'total': len(FEATURE_KEYS)}

    @staticmethod
    def invoke(session, capability_key, payload, user=None):
        """执行能力；未实现则返回明确错误。"""
        meta = FlowCapabilityRegistry.get(capability_key)
        if not meta:
            return None, '未知能力：{}'.format(capability_key)
        if not meta.get('implemented'):
            return None, '能力「{}」Adapter 尚未接入，请稍后或改用已实现节点'.format(meta.get('name') or capability_key)
        handler = _HANDLERS.get(capability_key)
        if not handler:
            return None, '能力「{}」未注册执行器'.format(capability_key)
        try:
            return handler(session, payload or {}, user or {})
        except Exception as exc:
            logger.exception('capability %s failed', capability_key)
            return None, str(exc)[:300]


def _uid(user):
    if not user:
        return None
    return user.get('user_id') or user.get('id')


def _h_case_generate_outline(session, payload, user):
    from app.api.service.caseGenerationPlanService import CaseGenerationPlanService
    project_id = payload.get('projectId') or payload.get('project_id')
    document_ids = payload.get('documentIds') or payload.get('document_ids') or []
    template = payload.get('template') or {}
    if payload.get('skillIds') or payload.get('skill_ids'):
        template['skill_ids'] = payload.get('skillIds') or payload.get('skill_ids')
    if payload.get('ruleIds') or payload.get('rule_ids'):
        template['rule_ids'] = payload.get('ruleIds') or payload.get('rule_ids')
    # 节点针对性描述 + Skills → 注入大纲生成上下文
    instruction = (
        payload.get('instruction')
        or payload.get('nodeInstruction')
        or payload.get('promptTemplate')
        or payload.get('prompt')
        or ''
    )
    if instruction:
        template['node_instruction'] = instruction if isinstance(instruction, str) else json.dumps(instruction, ensure_ascii=False)
    # 可选：上游 llm 分析结果拼进文档上下文
    analysis = payload.get('analysis') or payload.get('requirement_analysis')
    if analysis:
        template['extra_analysis'] = analysis if isinstance(analysis, str) else json.dumps(analysis, ensure_ascii=False)
    data, err = CaseGenerationPlanService.create_outline(
        session,
        project_id=project_id,
        document_ids=document_ids,
        user_id=_uid(user),
        template=template,
        import_mode=payload.get('importMode') or 'preview',
    )
    return data, err


def _h_case_update_test_points(session, payload, user):
    from app.api.service.caseGenerationPlanService import CaseGenerationPlanService
    plan_id = payload.get('planId') or payload.get('plan_id')
    test_points = payload.get('testPoints') or payload.get('test_points')
    data, err = CaseGenerationPlanService.update_plan(session, plan_id, test_points=test_points)
    return data, err


def _h_case_generate_cases(session, payload, user):
    """非流式：按计划测点批量生成候选用例。"""
    import uuid
    from app.api.service.caseGenerationPlanService import CaseGenerationPlanService
    from app.api.service.aiService import AIService
    from app.api.service.documentSourceService import DocumentSourceService

    plan_id = payload.get('planId') or payload.get('plan_id')
    plan = CaseGenerationPlanService.get_by_id(session, plan_id)
    if not plan:
        return None, '生成计划不存在'
    outline = plan.outline or {}
    test_points = outline.get('testPoints') or []
    selected = [tp for tp in test_points if tp.get('selected', True)]
    if not selected:
        selected = test_points
    if not selected:
        return None, '没有可生成的测点'

    template = dict(plan.template or {})
    template['project_id'] = plan.project_id
    context_template, context_err = DocumentSourceService._attach_generation_context(session, template)
    if context_err:
        return None, context_err

    merged_content, failed = CaseGenerationPlanService._load_documents_content(session, plan.document_ids or [])
    existing = list(plan.candidate_cases or [])
    all_cases = []
    for tp in selected:
        tp_text = tp.get('content') or tp.get('title') or tp.get('name') or json.dumps(tp, ensure_ascii=False)
        chunk = u'【测点】{}\n\n【需求原文】\n{}'.format(tp_text, merged_content[:12000])
        cases, err = AIService.generate_test_cases(chunk, context_template)
        if err:
            return None, '测点「{}」生成失败：{}'.format(tp.get('id') or tp_text[:20], err)
        for case in cases or []:
            item = dict(case)
            item['selected'] = True
            item['candidateId'] = item.get('candidateId') or uuid.uuid4().hex
            item['testPointId'] = str(tp.get('id') or '')
            existing.append(item)
            all_cases.append(item)

    plan.candidate_cases = existing
    plan.status = 'preview'
    session.flush()
    session.commit()
    return {
        'planId': plan.id,
        'caseCount': len(all_cases),
        'failedDocs': failed,
        'plan': CaseGenerationPlanService.to_dict(plan),
    }, ''


def _h_case_import_cases(session, payload, user):
    from app.api.service.caseGenerationPlanService import CaseGenerationPlanService
    plan_id = payload.get('planId') or payload.get('plan_id')
    candidate_ids = payload.get('candidateIds') or payload.get('candidate_ids')
    data, err = CaseGenerationPlanService.import_selected(session, plan_id, _uid(user), candidate_ids=candidate_ids)
    return data, err


def _h_case_coverage(session, payload, user):
    from app.api.service.caseGenerationPlanService import CaseGenerationPlanService
    plan_id = payload.get('planId') or payload.get('plan_id')
    plan = CaseGenerationPlanService.get_by_id(session, plan_id)
    if not plan:
        return None, '生成计划不存在'
    coverage = CaseGenerationPlanService.build_coverage(plan)
    plan.coverage = coverage
    session.flush()
    session.commit()
    return {'planId': plan.id, 'coverage': coverage}, ''


def _h_case_list_filter(session, payload, user):
    from app.api.model.caseModel import TestCase
    project_id = payload.get('projectId') or payload.get('project_id')
    if not project_id:
        return None, 'projectId 必填'
    q = session.query(TestCase).filter(TestCase.project_id == int(project_id), TestCase.is_delete == 0)
    if payload.get('isAuto') is not None or payload.get('is_auto') is not None:
        q = q.filter(TestCase.is_auto == int(payload.get('isAuto', payload.get('is_auto'))))
    total = q.count()
    rows = q.order_by(TestCase.id.desc()).limit(int(payload.get('limit') or 20)).all()
    return {
        'total': total,
        'list': [{'id': r.id, 'caseKey': r.case_key, 'title': r.title, 'isAuto': r.is_auto} for r in rows],
    }, ''


def _h_plan_summary(session, payload, user):
    from app.api.model.planModel import TestPlan
    project_id = payload.get('projectId') or payload.get('project_id')
    if not project_id:
        return None, 'projectId 必填'
    plans = session.query(TestPlan).filter(TestPlan.project_id == int(project_id), TestPlan.is_delete == 0).all()
    return {
        'total': len(plans),
        'done': sum(1 for p in plans if int(p.status or 0) in (2, 4)),
        'active': sum(1 for p in plans if int(p.status or 0) == 1),
        'list': [{'id': p.id, 'name': p.name, 'status': p.status} for p in plans[:20]],
    }, ''


def _h_bug_list_open(session, payload, user):
    from app.api.model.bugModel import Bug
    project_id = payload.get('projectId') or payload.get('project_id')
    if not project_id:
        return None, 'projectId 必填'
    q = session.query(Bug).filter(Bug.project_id == int(project_id), Bug.is_delete == 0, Bug.status.in_([0, 1, 2]))
    total = q.count()
    rows = q.order_by(Bug.id.desc()).limit(20).all()
    return {
        'total': total,
        'list': [{'id': b.id, 'title': b.title, 'status': b.status} for b in rows],
    }, ''


def _h_bug_stats(session, payload, user):
    from app.api.dao.bugDao import BugDao
    project_id = payload.get('projectId') or payload.get('project_id')
    return BugDao.get_stats(session, project_id=project_id), ''


def _h_document_list(session, payload, user):
    from app.api.model.documentSourceModel import DocumentSource
    project_id = payload.get('projectId') or payload.get('project_id')
    if not project_id:
        return None, 'projectId 必填'
    rows = session.query(DocumentSource).filter(
        DocumentSource.project_id == int(project_id),
        DocumentSource.is_delete == 0,
    ).order_by(DocumentSource.id.desc()).limit(50).all()
    return {
        'list': [{'id': d.id, 'source': d.source, 'type': d.type, 'status': d.status} for d in rows],
        'total': len(rows),
    }, ''


def _h_contract_list_breaking(session, payload, user):
    from datetime import datetime, timedelta
    from sqlalchemy import func
    from app.api.model.contractModel import ContractRun
    project_id = payload.get('projectId') or payload.get('project_id')
    if not project_id:
        return None, 'projectId 必填'
    start = datetime.now() - timedelta(hours=24)
    total = session.query(func.coalesce(func.sum(ContractRun.breaking_count), 0)).filter(
        ContractRun.project_id == int(project_id),
        ContractRun.created_time >= start,
    ).scalar()
    runs = session.query(ContractRun).filter(
        ContractRun.project_id == int(project_id),
        ContractRun.breaking_count > 0,
    ).order_by(ContractRun.id.desc()).limit(10).all()
    return {
        'breakingCount': int(total or 0),
        'runs': [{'id': r.id, 'suiteId': r.suite_id, 'breakingCount': r.breaking_count} for r in runs],
    }, ''


def _h_contract_run_suite(session, payload, user):
    from app.api.service.contractExecutionService import ContractExecutionService
    suite_id = payload.get('suiteId') or payload.get('suite_id')
    if not suite_id:
        return None, 'suiteId 必填'
    data, err = ContractExecutionService.trigger_suite_run(
        session, suite_id=suite_id, trigger_type='workflow', user_id=_uid(user)
    )
    return data, err


def _h_inspection_list_failures(session, payload, user):
    from datetime import datetime, timedelta
    from app.api.model.inspectionModel import InspectionExecution
    project_id = payload.get('projectId') or payload.get('project_id')
    start = datetime.now() - timedelta(hours=24)
    q = session.query(InspectionExecution).filter(InspectionExecution.status.in_([3, 4, 5]))
    if project_id:
        q = q.filter(InspectionExecution.project_id == int(project_id))
    q = q.filter(InspectionExecution.created_time >= start)
    rows = q.order_by(InspectionExecution.id.desc()).limit(20).all()
    return {
        'total': len(rows),
        'list': [{'id': r.id, 'status': r.status, 'projectId': r.project_id} for r in rows],
    }, ''


def _h_precise_quality_gate(session, payload, user):
    from app.api.model.preciseTestModel import PreciseAnalysis, PreciseQualityGate
    project_id = payload.get('projectId') or payload.get('project_id')
    if not project_id:
        return None, 'projectId 必填'
    analysis = session.query(PreciseAnalysis).filter(
        PreciseAnalysis.project_id == int(project_id),
        PreciseAnalysis.is_delete == 0,
    ).order_by(PreciseAnalysis.id.desc()).first()
    if not analysis:
        return {'available': False}, ''
    gate = session.query(PreciseQualityGate).filter(
        PreciseQualityGate.analysis_id == analysis.id,
        PreciseQualityGate.is_delete == 0,
    ).order_by(PreciseQualityGate.id.desc()).first()
    if not gate:
        return {'available': False, 'analysisId': analysis.id}, ''
    return {
        'available': True,
        'analysisId': analysis.id,
        'gateStatus': gate.gate_status,
        'riskLevel': gate.risk_level,
    }, ''


def _h_ai_case_quality_summary(session, payload, user):
    try:
        from app.api.service.aiCaseQualityService import AiCaseQualityService
        project_id = payload.get('projectId') or payload.get('project_id')
        data, err = AiCaseQualityService.summary(session, project_id=project_id)
        return data, err
    except Exception as exc:
        return {'message': str(exc)[:200]}, ''


def _h_quality_dashboard(session, payload, user):
    from app.api.service.projectQualityMetricsService import ProjectQualityMetricsService
    project_id = payload.get('projectId') or payload.get('project_id')
    if not project_id:
        return None, 'projectId 必填'
    return ProjectQualityMetricsService.collect(
        session, project_id, time_range=payload.get('timeRange') or 'last_24h'
    ), ''


def _h_quality_release_checklist(session, payload, user):
    from app.api.service.projectQualityMetricsService import ProjectQualityMetricsService
    project_id = payload.get('projectId') or payload.get('project_id')
    if not project_id:
        return None, 'projectId 必填'
    return ProjectQualityMetricsService.release_checklist(
        session, project_id, time_range=payload.get('timeRange') or 'last_24h'
    ), ''


def _h_agent_execute(session, payload, user):
    from app.api.service.agentRegistryService import AgentRegistryService
    return AgentRegistryService.execute_agent(session, payload, user_id=_uid(user))


def _h_tool_execute(session, payload, user):
    from app.api.service.toolRegistryService import ToolRegistryService
    return ToolRegistryService.execute_tool(session, payload, user_id=_uid(user))


_HANDLERS = {
    'case.generate_outline': _h_case_generate_outline,
    'case.update_test_points': _h_case_update_test_points,
    'case.generate_cases': _h_case_generate_cases,
    'case.import_cases': _h_case_import_cases,
    'case.coverage': _h_case_coverage,
    'case.list_filter': _h_case_list_filter,
    'plan.summary': _h_plan_summary,
    'bug.list_open': _h_bug_list_open,
    'bug.stats': _h_bug_stats,
    'document.list': _h_document_list,
    'contract.list_breaking': _h_contract_list_breaking,
    'contract.run_suite': _h_contract_run_suite,
    'inspection.list_failures': _h_inspection_list_failures,
    'precise.quality_gate': _h_precise_quality_gate,
    'ai_case_quality.summary': _h_ai_case_quality_summary,
    'quality.dashboard': _h_quality_dashboard,
    'quality.release_checklist': _h_quality_release_checklist,
    'agent.execute': _h_agent_execute,
    'tool.execute': _h_tool_execute,
}
