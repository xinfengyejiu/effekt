# encoding: UTF-8
from flask import g

from .baseCrudController import BaseCrudController
from ..service.skillFlowService import SkillFlowService


class AiFlowController(BaseCrudController):
    def flow_create(self):
        return SkillFlowService.create_flow(self.session, self.req_data, getattr(g, 'current_user_id', None))

    def flow_update(self):
        return SkillFlowService.update_flow(self.session, self.req_data)

    def flow_delete(self):
        return SkillFlowService.delete_flow(self.session, self.req_data)

    def flow_detail(self):
        flow_id = self._get(self.req_data, 'flowId', 'id')
        if not flow_id:
            return {}, 'flowId 为必传参数'
        return SkillFlowService.flow_detail(self.session, flow_id)

    def flow_list(self):
        return SkillFlowService.flow_list(self.session, self.req_data)

    def flow_execute(self):
        user = {'user_id': getattr(g, 'current_user_id', None)}
        return SkillFlowService.execute_flow(self.session, self.req_data, user=user)

    def flow_resume(self):
        user = {'user_id': getattr(g, 'current_user_id', None)}
        return SkillFlowService.resume_execution(self.session, self.req_data, user=user)

    def flow_cancel(self):
        return SkillFlowService.cancel_execution(self.session, self.req_data)

    def flow_validate(self):
        return SkillFlowService.validate_flow_definition(self.session, self.req_data)

    def execution_list(self):
        return SkillFlowService.execution_list(self.session, self.req_data)

    def execution_detail(self):
        execution_id = self._get(self.req_data, 'executionId', 'id')
        if not execution_id:
            return {}, 'executionId 为必传参数'
        return SkillFlowService.execution_detail(self.session, execution_id)

    def capability_list(self):
        from app.api.service.flowCapabilityRegistry import FlowCapabilityRegistry
        group = self._get(self.req_data, 'group')
        implemented_only = str(self._get(self.req_data, 'implementedOnly', default='') or '').lower() in ('1', 'true')
        return FlowCapabilityRegistry.list_capabilities(group=group, implemented_only=implemented_only), ''

    def feature_key_list(self):
        from app.api.service.flowBindingService import FlowBindingService
        return FlowBindingService.feature_keys(), ''

    def binding_list(self):
        from app.api.service.flowBindingService import FlowBindingService
        return FlowBindingService.list_bindings(self.session, self.req_data)

    def binding_get(self):
        from app.api.service.flowBindingService import FlowBindingService
        project_id = self._get(self.req_data, 'projectId', 'project_id')
        feature_key = self._get(self.req_data, 'featureKey', 'feature_key')
        return FlowBindingService.get_binding(self.session, project_id, feature_key)

    def binding_upsert(self):
        from app.api.service.flowBindingService import FlowBindingService
        return FlowBindingService.upsert(self.session, self.req_data, user_id=getattr(g, 'current_user_id', None))

    def binding_delete(self):
        from app.api.service.flowBindingService import FlowBindingService
        return FlowBindingService.delete(self.session, self.req_data)

    def template_list(self):
        from app.api.service.flowTemplateService import FlowTemplateService
        return FlowTemplateService.list_templates(), ''

    def template_install(self):
        from app.api.service.flowTemplateService import FlowTemplateService
        return FlowTemplateService.install_template(self.session, self.req_data, user_id=getattr(g, 'current_user_id', None))

    def flow_copy(self):
        from app.api.service.flowTemplateService import FlowTemplateService
        return FlowTemplateService.copy_flow(self.session, self.req_data, user_id=getattr(g, 'current_user_id', None))

    def flow_publish(self):
        from app.api.service.flowTemplateService import FlowTemplateService
        flow_id = self._get(self.req_data, 'flowId', 'id')
        if not flow_id:
            return {}, 'flowId 必传'
        return FlowTemplateService.publish_version(
            self.session, flow_id,
            user_id=getattr(g, 'current_user_id', None),
            change_note=self._get(self.req_data, 'changeNote', 'change_note', default=''),
        )

    def flow_versions(self):
        from app.api.service.flowTemplateService import FlowTemplateService
        flow_id = self._get(self.req_data, 'flowId', 'id')
        if not flow_id:
            return {}, 'flowId 必传'
        return FlowTemplateService.list_versions(self.session, flow_id)
