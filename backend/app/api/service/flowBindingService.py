# encoding: UTF-8
"""业务功能 ↔ 工作流绑定。"""
from __future__ import print_function

from app.api.dao.aiBaseDao import AiBaseDao
from app.api.model.aiFlowModel import AiFeatureFlowBinding, AiSkillFlow
from app.api.service.aiCommonService import AiCommonService
from app.api.service.flowCapabilityRegistry import FEATURE_KEYS


class FlowBindingService(object):

    @staticmethod
    def ensure_table(session):
        # sqlSession.execute 内部会再包 text()，这里必须传裸字符串
        session.execute("""
        CREATE TABLE IF NOT EXISTS public.ai_feature_flow_binding (
            id BIGSERIAL PRIMARY KEY,
            product_id BIGINT,
            project_id BIGINT NOT NULL,
            feature_key VARCHAR(128) NOT NULL,
            flow_id BIGINT NOT NULL,
            enabled SMALLINT NOT NULL DEFAULT 1,
            default_mode VARCHAR(32) NOT NULL DEFAULT 'legacy',
            meta JSONB NOT NULL DEFAULT '{}'::jsonb,
            created_by BIGINT,
            is_delete INTEGER NOT NULL DEFAULT 0,
            created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        session.execute("""
        CREATE UNIQUE INDEX IF NOT EXISTS uk_ai_feature_flow_binding_active
            ON public.ai_feature_flow_binding (project_id, feature_key)
            WHERE is_delete = 0
        """)
        session.commit()

    @staticmethod
    def feature_keys():
        return {'list': FEATURE_KEYS, 'total': len(FEATURE_KEYS)}

    @staticmethod
    def list_bindings(session, req_data):
        FlowBindingService.ensure_table(session)
        filters = [AiFeatureFlowBinding.is_delete == 0]
        project_id = AiCommonService.get(req_data, 'projectId', 'project_id')
        if project_id:
            filters.append(AiFeatureFlowBinding.project_id == int(project_id))
        feature_key = AiCommonService.get(req_data, 'featureKey', 'feature_key')
        if feature_key:
            filters.append(AiFeatureFlowBinding.feature_key == feature_key)
        items, total = AiBaseDao.list_by_filters(
            session, AiFeatureFlowBinding, filters,
            AiCommonService.get(req_data, 'page', default=1),
            AiCommonService.get(req_data, 'limit', default=50),
        )
        rows = []
        for item in items:
            d = item.to_dict() if hasattr(item, 'to_dict') else {}
            flow = AiBaseDao.get_by_id(session, AiSkillFlow, item.flow_id)
            d['flowName'] = flow.name if flow else None
            d['flowCode'] = flow.flow_code if flow else None
            rows.append(d)
        return {'list': rows, 'total': total}, ''

    @staticmethod
    def get_binding(session, project_id, feature_key):
        FlowBindingService.ensure_table(session)
        if not project_id or not feature_key:
            return None, 'projectId 与 featureKey 必填'
        row = session.query(AiFeatureFlowBinding).filter(
            AiFeatureFlowBinding.project_id == int(project_id),
            AiFeatureFlowBinding.feature_key == feature_key,
            AiFeatureFlowBinding.is_delete == 0,
            AiFeatureFlowBinding.enabled == 1,
        ).first()
        if not row:
            return {
                'bound': False,
                'featureKey': feature_key,
                'projectId': int(project_id),
                'modes': ['legacy'],
                'defaultMode': 'legacy',
            }, ''
        flow = AiBaseDao.get_by_id(session, AiSkillFlow, row.flow_id)
        return {
            'bound': True,
            'featureKey': feature_key,
            'projectId': int(project_id),
            'flowId': row.flow_id,
            'flowName': flow.name if flow else None,
            'flowCode': flow.flow_code if flow else None,
            'defaultMode': row.default_mode or 'legacy',
            'modes': ['legacy', 'workflow'],
            'bindingId': row.id,
        }, ''

    @staticmethod
    def upsert(session, req_data, user_id=None):
        FlowBindingService.ensure_table(session)
        project_id = AiCommonService.get(req_data, 'projectId', 'project_id')
        feature_key = AiCommonService.get(req_data, 'featureKey', 'feature_key')
        flow_id = AiCommonService.get(req_data, 'flowId', 'flow_id')
        if not project_id or not feature_key or not flow_id:
            return None, 'projectId / featureKey / flowId 必填'
        flow = AiBaseDao.get_by_id(session, AiSkillFlow, flow_id)
        if not flow:
            return None, '流程不存在'
        row = session.query(AiFeatureFlowBinding).filter(
            AiFeatureFlowBinding.project_id == int(project_id),
            AiFeatureFlowBinding.feature_key == feature_key,
            AiFeatureFlowBinding.is_delete == 0,
        ).first()
        default_mode = AiCommonService.get(req_data, 'defaultMode', 'default_mode', default='legacy')
        if default_mode not in ('legacy', 'workflow'):
            default_mode = 'legacy'
        enabled = int(AiCommonService.get(req_data, 'enabled', default=1) or 1)
        if row:
            row.flow_id = int(flow_id)
            row.default_mode = default_mode
            row.enabled = enabled
            row.product_id = AiCommonService.get(req_data, 'productId', 'product_id') or row.product_id
            session.flush()
            session.commit()
            return row.to_dict(), ''
        created, err = AiBaseDao.create(session, AiFeatureFlowBinding, {
            'product_id': AiCommonService.get(req_data, 'productId', 'product_id'),
            'project_id': int(project_id),
            'feature_key': feature_key,
            'flow_id': int(flow_id),
            'enabled': enabled,
            'default_mode': default_mode,
            'meta': AiCommonService.get(req_data, 'meta', default={}) or {},
            'created_by': user_id,
            'is_delete': 0,
        })
        if err:
            return None, err
        session.commit()
        return created.to_dict(), ''

    @staticmethod
    def delete(session, req_data):
        FlowBindingService.ensure_table(session)
        binding_id = AiCommonService.get(req_data, 'bindingId', 'id')
        if not binding_id:
            return None, 'bindingId 必填'
        row = AiBaseDao.get_by_id(session, AiFeatureFlowBinding, binding_id)
        if not row:
            return None, '绑定不存在'
        row.is_delete = 1
        session.flush()
        session.commit()
        return {'deleted': True, 'id': int(binding_id)}, ''
