# encoding: UTF-8
"""预置工作流模板。"""
from __future__ import print_function

import copy
import uuid

from app.api.dao.aiBaseDao import AiBaseDao
from app.api.dao.aiFlowDao import AiFlowDao
from app.api.model.aiFlowModel import AiSkillFlow, AiSkillFlowVersion
from app.api.service.aiCommonService import AiCommonService
from app.api.service.flowExecutorService import FlowExecutorService
from sqlalchemy import func


TEMPLATES = [
    {
        'code': 'case_design_standard',
        'name': '标准用例设计流',
        'description': '需求分析 → 测点大纲 → 人审勾选 → 生成用例 → 导入 → 覆盖分析',
        'featureKey': 'case.ai_generate',
        'definition': {
            'version': 1,
            'nodes': [
                {'id': 'start', 'type': 'start', 'name': '开始', 'config': {}},
                {
                    'id': 'n_analysis', 'type': 'llm_skill', 'name': '需求分析',
                    'config': {
                        'promptTemplate': '请对以下项目生成用例前做需求分析摘要。项目ID={{input.projectId}}，文档IDs={{input.documentIds}}。输出简洁中文要点。',
                        'outputKey': 'requirement_analysis',
                        'skillIds': [],
                    },
                },
                {
                    'id': 'n_outline', 'type': 'capability', 'name': '生成测点大纲',
                    'config': {
                        'capability': 'case.generate_outline',
                        'inputMap': {
                            'projectId': '{{input.projectId}}',
                            'documentIds': '{{input.documentIds}}',
                            'skillIds': '{{input.skillIds}}',
                            'ruleIds': '{{input.ruleIds}}',
                            'analysis': '{{n_analysis.requirement_analysis}}',
                        },
                        'outputKey': 'outline',
                    },
                },
                {
                    'id': 'n_confirm', 'type': 'human_confirm', 'name': '确认测点',
                    'config': {
                        'prompt': '请勾选要生成用例的测点后继续',
                        'preview': '{{n_outline.outline}}',
                        'outputKey': 'confirm',
                    },
                },
                {
                    'id': 'n_gen', 'type': 'capability', 'name': '按测点生成用例',
                    'config': {
                        'capability': 'case.generate_cases',
                        'inputMap': {'planId': '{{n_outline.id}}'},
                        'outputKey': 'cases',
                    },
                },
                {
                    'id': 'n_import', 'type': 'capability', 'name': '导入用例',
                    'config': {
                        'capability': 'case.import_cases',
                        'inputMap': {'planId': '{{n_outline.id}}'},
                        'outputKey': 'imported',
                    },
                },
                {
                    'id': 'n_cov', 'type': 'capability', 'name': '覆盖分析',
                    'config': {
                        'capability': 'case.coverage',
                        'inputMap': {'planId': '{{n_outline.id}}'},
                        'outputKey': 'coverage',
                    },
                },
                {'id': 'end', 'type': 'end', 'name': '结束', 'config': {}},
            ],
            'edges': [
                {'id': 'e1', 'source': 'start', 'target': 'n_analysis'},
                {'id': 'e2', 'source': 'n_analysis', 'target': 'n_outline'},
                {'id': 'e3', 'source': 'n_outline', 'target': 'n_confirm'},
                {'id': 'e4', 'source': 'n_confirm', 'target': 'n_gen'},
                {'id': 'e5', 'source': 'n_gen', 'target': 'n_import'},
                {'id': 'e6', 'source': 'n_import', 'target': 'n_cov'},
                {'id': 'e7', 'source': 'n_cov', 'target': 'end'},
            ],
        },
    },
    {
        'code': 'release_checklist_flow',
        'name': '提测检查流',
        'description': '提测检查单 → 有阻断则汇总；可选执行契约套件',
        'featureKey': 'quality.release_checklist',
        'definition': {
            'version': 1,
            'nodes': [
                {'id': 'start', 'type': 'start', 'name': '开始', 'config': {}},
                {
                    'id': 'n_check', 'type': 'capability', 'name': '提测检查单',
                    'config': {
                        'capability': 'quality.release_checklist',
                        'inputMap': {'projectId': '{{input.projectId}}', 'timeRange': 'last_24h'},
                        'outputKey': 'checklist',
                    },
                },
                {
                    'id': 'n_cond', 'type': 'condition', 'name': '是否阻断',
                    'config': {
                        'left': '{{n_check.checklist.conclusionLevel}}',
                        'op': 'eq',
                        'right': 'block',
                        'trueBranch': 'block',
                        'falseBranch': 'ok',
                    },
                },
                {
                    'id': 'n_break', 'type': 'capability', 'name': '查 breaking',
                    'config': {
                        'capability': 'contract.list_breaking',
                        'inputMap': {'projectId': '{{input.projectId}}'},
                        'outputKey': 'breaking',
                    },
                },
                {
                    'id': 'n_dash', 'type': 'capability', 'name': '驾驶舱',
                    'config': {
                        'capability': 'quality.dashboard',
                        'inputMap': {'projectId': '{{input.projectId}}'},
                        'outputKey': 'dashboard',
                    },
                },
                {'id': 'end', 'type': 'end', 'name': '结束', 'config': {}},
            ],
            'edges': [
                {'id': 'e1', 'source': 'start', 'target': 'n_check'},
                {'id': 'e2', 'source': 'n_check', 'target': 'n_cond'},
                {'id': 'e3', 'source': 'n_cond', 'target': 'n_break', 'label': 'block'},
                {'id': 'e4', 'source': 'n_cond', 'target': 'n_dash', 'label': 'ok'},
                {'id': 'e5', 'source': 'n_break', 'target': 'end'},
                {'id': 'e6', 'source': 'n_dash', 'target': 'end'},
            ],
        },
    },
    {
        'code': 'inspection_failure_flow',
        'name': '巡检失败分析流',
        'description': '拉取巡检失败 → LLM 分析摘要',
        'featureKey': 'inspection.analyze',
        'definition': {
            'version': 1,
            'nodes': [
                {'id': 'start', 'type': 'start', 'name': '开始', 'config': {}},
                {
                    'id': 'n_fail', 'type': 'capability', 'name': '巡检失败列表',
                    'config': {
                        'capability': 'inspection.list_failures',
                        'inputMap': {'projectId': '{{input.projectId}}'},
                        'outputKey': 'failures',
                    },
                },
                {
                    'id': 'n_llm', 'type': 'llm_skill', 'name': '失败归因摘要',
                    'config': {
                        'promptTemplate': '以下是近窗巡检失败列表 JSON：{{n_fail.failures}}。请用中文总结主要失败模式与建议排查步骤，不超过 300 字。',
                        'outputKey': 'analysis',
                    },
                },
                {'id': 'end', 'type': 'end', 'name': '结束', 'config': {}},
            ],
            'edges': [
                {'id': 'e1', 'source': 'start', 'target': 'n_fail'},
                {'id': 'e2', 'source': 'n_fail', 'target': 'n_llm'},
                {'id': 'e3', 'source': 'n_llm', 'target': 'end'},
            ],
        },
    },
    {
        'code': 'ai_review_wrap',
        'name': 'AI 评审增强壳',
        'description': 'LLM 准备评审要点 →（评审 Adapter 待全量接入时替换）→ 汇总',
        'featureKey': 'ai.review',
        'definition': {
            'version': 1,
            'nodes': [
                {'id': 'start', 'type': 'start', 'name': '开始', 'config': {}},
                {
                    'id': 'n_prep', 'type': 'llm_skill', 'name': '评审准备',
                    'config': {
                        'promptTemplate': '为项目 {{input.projectId}} 准备测试评审检查清单（功能/边界/兼容/回归），输出条目列表。',
                        'outputKey': 'review_prep',
                    },
                },
                {
                    'id': 'n_cases', 'type': 'capability', 'name': '拉取用例样本',
                    'config': {
                        'capability': 'case.list_filter',
                        'inputMap': {'projectId': '{{input.projectId}}', 'limit': 10},
                        'outputKey': 'cases',
                    },
                },
                {
                    'id': 'n_sum', 'type': 'llm_skill', 'name': '评审结论草稿',
                    'config': {
                        'promptTemplate': '检查清单：{{n_prep.review_prep}}\n用例样本：{{n_cases.cases}}\n请给出评审结论草稿与风险点。',
                        'outputKey': 'review_draft',
                    },
                },
                {'id': 'end', 'type': 'end', 'name': '结束', 'config': {}},
            ],
            'edges': [
                {'id': 'e1', 'source': 'start', 'target': 'n_prep'},
                {'id': 'e2', 'source': 'n_prep', 'target': 'n_cases'},
                {'id': 'e3', 'source': 'n_cases', 'target': 'n_sum'},
                {'id': 'e4', 'source': 'n_sum', 'target': 'end'},
            ],
        },
    },
    {
        'code': 'case_design_long_chain',
        'name': '长链路用例设计演示流',
        'description': '文档盘点 → 需求摘要 → 大纲 → 人审 → 测点润色 → 生成 → 质量抽检 → 导入 → 覆盖 → 缺口建议 → 条件分支到 Bug/驾驶舱',
        'featureKey': 'case.ai_generate',
        'definition': {
            'version': 2,
            'viewport': {'x': 20, 'y': 20, 'zoom': 0.85},
            'variables': [
                {'name': 'projectId', 'type': 'string', 'source': 'input'},
                {'name': 'documentIds', 'type': 'array', 'source': 'input'},
            ],
            'nodes': [
                {'id': 'start', 'type': 'start', 'name': '开始', 'position': {'x': 40, 'y': 220}, 'config': {'outputKey': 'start'}},
                {
                    'id': 'n_docs', 'type': 'capability', 'name': '盘点需求文档',
                    'position': {'x': 240, 'y': 80},
                    'config': {
                        'capability': 'document.list',
                        'outputKey': 'docs',
                        'promptTemplate': '列出当前项目可用需求文档，供后续大纲与生成引用。',
                        'inputMap': {'projectId': '{{input.projectId}}'},
                        'skillIds': [],
                        'modelSetting': {'model': ''},
                    },
                },
                {
                    'id': 'n_analysis', 'type': 'llm_skill', 'name': '需求分析摘要',
                    'position': {'x': 240, 'y': 280},
                    'config': {
                        'promptTemplate': '项目={{input.projectId}}，文档IDs={{input.documentIds}}，文档列表={{n_docs.docs}}。\n请输出：1)核心功能 2)风险点 3)建议优先测点方向。中文要点，200字内。',
                        'outputKey': 'requirement_analysis',
                        'skillIds': [],
                        'modelSetting': {'model': ''},
                    },
                },
                {
                    'id': 'n_outline', 'type': 'capability', 'name': '生成测点大纲',
                    'position': {'x': 480, 'y': 180},
                    'config': {
                        'capability': 'case.generate_outline',
                        'outputKey': 'outline',
                        'promptTemplate': '请结合所选 Skills 与上游需求分析，生成可测试测点大纲；优先覆盖主流程、异常与权限边界；标题要可单独写成用例。',
                        'inputMap': {
                            'projectId': '{{input.projectId}}',
                            'documentIds': '{{input.documentIds}}',
                            'analysis': '{{n_analysis.requirement_analysis}}',
                        },
                        'skillIds': [],
                        'modelSetting': {'model': ''},
                    },
                },
                {
                    'id': 'n_confirm', 'type': 'human_confirm', 'name': '人工确认测点',
                    'position': {'x': 720, 'y': 180},
                    'config': {
                        'prompt': '请勾选本轮要生成用例的测点，确认后继续长链路。',
                        'preview': '{{n_outline.outline}}',
                        'outputKey': 'confirm',
                    },
                },
                {
                    'id': 'n_priority', 'type': 'llm_skill', 'name': '测点优先级建议',
                    'position': {'x': 960, 'y': 80},
                    'config': {
                        'promptTemplate': '大纲与人审结果：{{n_confirm.confirm}}\n大纲原文：{{n_outline.outline}}\n请给出 P0/P1/P2 分组建议，并说明理由（不超过 250 字）。',
                        'outputKey': 'priority_advice',
                        'skillIds': [],
                        'modelSetting': {'model': ''},
                    },
                },
                {
                    'id': 'n_gen', 'type': 'capability', 'name': '按测点生成用例',
                    'position': {'x': 960, 'y': 280},
                    'config': {
                        'capability': 'case.generate_cases',
                        'outputKey': 'cases',
                        'promptTemplate': '按已确认测点精写用例；步骤与预期一一对应；信息不足标「待确认」。参考优先级建议：{{n_priority.priority_advice}}',
                        'inputMap': {'planId': '{{n_outline.id}}'},
                        'skillIds': [],
                        'modelSetting': {'model': ''},
                    },
                },
                {
                    'id': 'n_quality', 'type': 'llm_skill', 'name': '用例质量抽检',
                    'position': {'x': 1200, 'y': 180},
                    'config': {
                        'promptTemplate': '候选用例：{{n_gen.cases}}\n请抽检：标题是否可测、步骤/预期是否对齐、有无空步骤；输出问题清单与修改建议。',
                        'outputKey': 'quality_review',
                        'skillIds': [],
                        'modelSetting': {'model': ''},
                    },
                },
                {
                    'id': 'n_import', 'type': 'capability', 'name': '导入用例库',
                    'position': {'x': 1440, 'y': 180},
                    'config': {
                        'capability': 'case.import_cases',
                        'outputKey': 'imported',
                        'promptTemplate': '将生成用例导入用例库；关注质量抽检意见：{{n_quality.quality_review}}',
                        'inputMap': {'planId': '{{n_outline.id}}'},
                        'skillIds': [],
                        'modelSetting': {'model': ''},
                    },
                },
                {
                    'id': 'n_cov', 'type': 'capability', 'name': '覆盖分析',
                    'position': {'x': 1680, 'y': 180},
                    'config': {
                        'capability': 'case.coverage',
                        'outputKey': 'coverage',
                        'promptTemplate': '基于本轮大纲与导入结果做测点覆盖分析，标出缺口。',
                        'inputMap': {'planId': '{{n_outline.id}}'},
                        'skillIds': [],
                        'modelSetting': {'model': ''},
                    },
                },
                {
                    'id': 'n_gap', 'type': 'llm_skill', 'name': '覆盖缺口建议',
                    'position': {'x': 1920, 'y': 180},
                    'config': {
                        'promptTemplate': '覆盖结果：{{n_cov.coverage}}\n导入结果：{{n_import.imported}}\n请给出下一轮补测建议（模块/场景），不超过 200 字。',
                        'outputKey': 'gap_advice',
                        'skillIds': [],
                        'modelSetting': {'model': ''},
                    },
                },
                {
                    'id': 'n_cond', 'type': 'condition', 'name': '是否有明显缺口',
                    'position': {'x': 2160, 'y': 180},
                    'config': {
                        'left': '{{n_gap.gap_advice}}',
                        'op': 'truthy',
                        'right': '',
                        'trueBranch': 'has_gap',
                        'falseBranch': 'ok',
                        'outputKey': 'branch',
                    },
                },
                {
                    'id': 'n_bugs', 'type': 'capability', 'name': '关联未关闭Bug',
                    'position': {'x': 2400, 'y': 80},
                    'config': {
                        'capability': 'bug.list_open',
                        'outputKey': 'open_bugs',
                        'promptTemplate': '列出未关闭 Bug，辅助评估缺口风险。缺口建议：{{n_gap.gap_advice}}',
                        'inputMap': {'projectId': '{{input.projectId}}'},
                        'skillIds': [],
                        'modelSetting': {'model': ''},
                    },
                },
                {
                    'id': 'n_dash', 'type': 'capability', 'name': '质量驾驶舱',
                    'position': {'x': 2400, 'y': 280},
                    'config': {
                        'capability': 'quality.dashboard',
                        'outputKey': 'dashboard',
                        'promptTemplate': '拉取质量驾驶舱指标，作为本轮收口视图。',
                        'inputMap': {'projectId': '{{input.projectId}}'},
                        'skillIds': [],
                        'modelSetting': {'model': ''},
                    },
                },
                {
                    'id': 'n_closing', 'type': 'llm_skill', 'name': '链路收口摘要',
                    'position': {'x': 2640, 'y': 180},
                    'config': {
                        'promptTemplate': '综合：覆盖={{n_cov.coverage}}；缺口建议={{n_gap.gap_advice}}；Bug={{n_bugs.open_bugs}}；驾驶舱={{n_dash.dashboard}}。\n用中文输出本轮长链路执行摘要（结果、风险、下一步）。',
                        'outputKey': 'summary',
                        'skillIds': [],
                        'modelSetting': {'model': ''},
                    },
                },
                {'id': 'end', 'type': 'end', 'name': '结束', 'position': {'x': 2880, 'y': 180}, 'config': {'outputKey': 'end'}},
            ],
            'edges': [
                {'id': 'e1', 'source': 'start', 'target': 'n_docs'},
                {'id': 'e2', 'source': 'start', 'target': 'n_analysis'},
                {'id': 'e3', 'source': 'n_docs', 'target': 'n_outline'},
                {'id': 'e4', 'source': 'n_analysis', 'target': 'n_outline'},
                {'id': 'e5', 'source': 'n_outline', 'target': 'n_confirm'},
                {'id': 'e6', 'source': 'n_confirm', 'target': 'n_priority'},
                {'id': 'e7', 'source': 'n_confirm', 'target': 'n_gen'},
                {'id': 'e8', 'source': 'n_priority', 'target': 'n_gen'},
                {'id': 'e9', 'source': 'n_gen', 'target': 'n_quality'},
                {'id': 'e10', 'source': 'n_quality', 'target': 'n_import'},
                {'id': 'e11', 'source': 'n_import', 'target': 'n_cov'},
                {'id': 'e12', 'source': 'n_cov', 'target': 'n_gap'},
                {'id': 'e13', 'source': 'n_gap', 'target': 'n_cond'},
                {'id': 'e14', 'source': 'n_cond', 'target': 'n_bugs', 'label': 'has_gap'},
                {'id': 'e15', 'source': 'n_cond', 'target': 'n_dash', 'label': 'ok'},
                {'id': 'e16', 'source': 'n_bugs', 'target': 'n_closing'},
                {'id': 'e17', 'source': 'n_dash', 'target': 'n_closing'},
                {'id': 'e18', 'source': 'n_closing', 'target': 'end'},
            ],
        },
    },
]


class FlowTemplateService(object):

    @staticmethod
    def list_templates():
        return {
            'list': [
                {
                    'code': t['code'],
                    'name': t['name'],
                    'description': t['description'],
                    'featureKey': t.get('featureKey'),
                    'nodeCount': len((t.get('definition') or {}).get('nodes') or []),
                }
                for t in TEMPLATES
            ],
            'total': len(TEMPLATES),
        }

    @staticmethod
    def get_template(code):
        for t in TEMPLATES:
            if t['code'] == code:
                return copy.deepcopy(t)
        return None

    @staticmethod
    def ensure_version_table(session):
        # sqlSession.execute 内部会再包 text()，这里必须传裸字符串
        session.execute("""
        CREATE TABLE IF NOT EXISTS public.ai_skill_flow_version (
            id BIGSERIAL PRIMARY KEY,
            flow_id BIGINT NOT NULL,
            version INTEGER NOT NULL DEFAULT 1,
            name VARCHAR(128),
            flow_definition JSONB NOT NULL DEFAULT '{}'::jsonb,
            input_schema JSONB NOT NULL DEFAULT '{}'::jsonb,
            output_schema JSONB NOT NULL DEFAULT '{}'::jsonb,
            change_note TEXT,
            created_by BIGINT,
            created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        session.commit()

    @staticmethod
    def install_template(session, req_data, user_id=None):
        code = AiCommonService.get(req_data, 'templateCode', 'code')
        tpl = FlowTemplateService.get_template(code)
        if not tpl:
            return None, '模板不存在'
        project_id = AiCommonService.get(req_data, 'projectId', 'project_id')
        if not project_id:
            return None, 'projectId 必填'
        definition, err = FlowExecutorService.validate_definition(tpl['definition'])
        if err:
            return None, err
        flow_code = AiCommonService.get(req_data, 'flowCode', 'flow_code') or '{}_{}'.format(
            tpl['code'], str(uuid.uuid4())[:8]
        )
        existing = AiFlowDao.get_flow_by_code(session, flow_code)
        if existing:
            return None, 'flowCode 已存在'
        data = {
            'project_id': int(project_id),
            'product_id': AiCommonService.get(req_data, 'productId', 'product_id'),
            'name': AiCommonService.get(req_data, 'name', default=tpl['name']),
            'flow_code': flow_code,
            'description': tpl.get('description'),
            'trigger_type': 'manual',
            'flow_definition': definition,
            'input_schema': {'documentIds': 'array', 'projectId': 'number'},
            'output_schema': {},
            'status': 1,
            'created_by': user_id,
            'is_delete': 0,
        }
        AiCommonService.fill_product_project_names(session, data, req_data)
        flow_id, err = AiCommonService.create_record(
            session, AiSkillFlow, data, ['project_id', 'name', 'flow_code'],
            lambda: AiFlowDao.get_flow_by_code(session, flow_code),
        )
        if err:
            return None, err
        FlowTemplateService.publish_version(session, flow_id, user_id=user_id, change_note='install template ' + code)
        return {'flowId': flow_id, 'flowCode': flow_code, 'templateCode': code, 'featureKey': tpl.get('featureKey')}, ''

    @staticmethod
    def publish_version(session, flow_id, user_id=None, change_note=''):
        FlowTemplateService.ensure_version_table(session)
        flow = AiBaseDao.get_by_id(session, AiSkillFlow, flow_id)
        if not flow:
            return None, '流程不存在'
        last = session.query(func.max(AiSkillFlowVersion.version)).filter(
            AiSkillFlowVersion.flow_id == int(flow_id)
        ).scalar()
        version = int(last or 0) + 1
        row, err = AiBaseDao.create(session, AiSkillFlowVersion, {
            'flow_id': int(flow_id),
            'version': version,
            'name': flow.name,
            'flow_definition': flow.flow_definition or {},
            'input_schema': flow.input_schema or {},
            'output_schema': flow.output_schema or {},
            'change_note': change_note or 'publish',
            'created_by': user_id,
        })
        if err:
            return None, err
        session.commit()
        return {'flowId': int(flow_id), 'version': version, 'versionId': row.id}, ''

    @staticmethod
    def list_versions(session, flow_id):
        FlowTemplateService.ensure_version_table(session)
        rows = session.query(AiSkillFlowVersion).filter(
            AiSkillFlowVersion.flow_id == int(flow_id)
        ).order_by(AiSkillFlowVersion.version.desc()).limit(50).all()
        return {
            'list': [r.to_dict() for r in rows],
            'total': len(rows),
        }, ''

    @staticmethod
    def copy_flow(session, req_data, user_id=None):
        flow_id = AiCommonService.get(req_data, 'flowId', 'flow_id')
        flow = AiBaseDao.get_by_id(session, AiSkillFlow, flow_id)
        if not flow:
            return None, '流程不存在'
        new_code = AiCommonService.get(req_data, 'flowCode', 'flow_code') or (flow.flow_code + '_copy_' + str(uuid.uuid4())[:6])
        if AiFlowDao.get_flow_by_code(session, new_code):
            return None, 'flowCode 已存在'
        data = {
            'project_id': int(AiCommonService.get(req_data, 'projectId', 'project_id') or flow.project_id),
            'product_id': AiCommonService.get(req_data, 'productId', 'product_id') or flow.product_id,
            'name': AiCommonService.get(req_data, 'name', default=(flow.name or '') + ' 副本'),
            'flow_code': new_code,
            'description': flow.description,
            'trigger_type': flow.trigger_type or 'manual',
            'flow_definition': copy.deepcopy(flow.flow_definition or {}),
            'input_schema': copy.deepcopy(flow.input_schema or {}),
            'output_schema': copy.deepcopy(flow.output_schema or {}),
            'status': 3,
            'created_by': user_id,
            'is_delete': 0,
        }
        AiCommonService.fill_product_project_names(session, data, req_data)
        new_id, err = AiCommonService.create_record(
            session, AiSkillFlow, data, ['project_id', 'name', 'flow_code'],
            lambda: AiFlowDao.get_flow_by_code(session, new_code),
        )
        if err:
            return None, err
        return {'flowId': new_id, 'flowCode': new_code}, ''
