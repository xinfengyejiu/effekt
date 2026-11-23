# encoding: UTF-8
"""工作流 DAG 执行器：拓扑执行、变量插值、人审暂停/恢复。"""
from __future__ import print_function

import copy
import json
import logging
import re
import time
from collections import defaultdict, deque

from app.api.dao.aiBaseDao import AiBaseDao
from app.api.model.aiFlowModel import AiSkillFlow, AiSkillFlowExecution
from app.api.service.flowCapabilityRegistry import FlowCapabilityRegistry

logger = logging.getLogger(__name__)

_VAR_RE = re.compile(r'\{\{\s*([^}]+?)\s*\}\}')


class FlowExecutorService(object):

    @staticmethod
    def normalize_definition(definition):
        """兼容旧 canvas_nodes：转为 versioned nodes/edges（只读兼容）。"""
        definition = definition or {}
        if isinstance(definition, str):
            try:
                definition = json.loads(definition)
            except Exception:
                definition = {}
        if definition.get('nodes') and isinstance(definition.get('nodes'), list):
            out = copy.deepcopy(definition)
            out.setdefault('version', out.get('version') or 1)
            out.setdefault('edges', [])
            # 布局字段（position/viewport/variables）仅 Studio 使用，执行引擎忽略即可
            return out
        # 旧格式：canvas_nodes 桶 → 线性节点
        canvas = definition.get('canvas_nodes') or []
        nodes = [{'id': 'start', 'type': 'start', 'name': '开始', 'config': {}}]
        edges = []
        prev = 'start'
        for idx, bucket in enumerate(canvas):
            nid = 'legacy_{}'.format(idx)
            nodes.append({
                'id': nid,
                'type': 'transform',
                'name': '{}:{}'.format(bucket.get('type') or 'step', idx + 1),
                'config': {
                    'outputKey': 'legacy_{}'.format(idx),
                    'value': bucket,
                },
            })
            edges.append({'id': 'e_{}'.format(idx), 'source': prev, 'target': nid})
            prev = nid
        nodes.append({'id': 'end', 'type': 'end', 'name': '结束', 'config': {}})
        edges.append({'id': 'e_end', 'source': prev, 'target': 'end'})
        return {'version': 1, 'nodes': nodes, 'edges': edges, 'legacy': True}

    @staticmethod
    def validate_definition(definition):
        definition = FlowExecutorService.normalize_definition(definition)
        nodes = definition.get('nodes') or []
        edges = definition.get('edges') or []
        if not nodes:
            return None, 'flow_definition.nodes 不能为空'
        ids = [n.get('id') for n in nodes if n.get('id')]
        if len(ids) != len(set(ids)):
            return None, '节点 id 重复'
        id_set = set(ids)
        for e in edges:
            if e.get('source') not in id_set or e.get('target') not in id_set:
                return None, '边引用了不存在的节点'
        # 环检测
        try:
            FlowExecutorService._topo_order(nodes, edges)
        except ValueError as exc:
            return None, str(exc)
        return definition, ''

    @staticmethod
    def _topo_order(nodes, edges):
        ids = [n['id'] for n in nodes]
        indeg = {i: 0 for i in ids}
        graph = defaultdict(list)
        for e in edges or []:
            s, t = e.get('source'), e.get('target')
            if s in indeg and t in indeg:
                graph[s].append(t)
                indeg[t] += 1
        q = deque([i for i, d in indeg.items() if d == 0])
        order = []
        while q:
            cur = q.popleft()
            order.append(cur)
            for nxt in graph[cur]:
                indeg[nxt] -= 1
                if indeg[nxt] == 0:
                    q.append(nxt)
        if len(order) != len(ids):
            raise ValueError('流程存在环，无法执行')
        return order, graph

    @staticmethod
    def _resolve_path(ctx, path):
        path = (path or '').strip()
        if not path:
            return None
        # input.xxx / nodeId.xxx / nodeId
        parts = path.split('.')
        cur = ctx
        for p in parts:
            if isinstance(cur, dict):
                if p in cur:
                    cur = cur[p]
                elif p == 'output' and 'output' in cur:
                    cur = cur['output']
                else:
                    # try nested outputs map
                    outputs = ctx.get('outputs') or {}
                    if p in outputs:
                        cur = outputs[p]
                    else:
                        return None
            else:
                return None
        return cur

    @staticmethod
    def interpolate(obj, ctx):
        if isinstance(obj, str):
            def repl(m):
                val = FlowExecutorService._resolve_path(ctx, m.group(1))
                if val is None:
                    return m.group(0)
                if isinstance(val, (dict, list)):
                    return json.dumps(val, ensure_ascii=False)
                return str(val)
            if obj.strip().startswith('{{') and obj.strip().endswith('}}') and obj.count('{{') == 1:
                inner = obj.strip()[2:-2].strip()
                resolved = FlowExecutorService._resolve_path(ctx, inner)
                return obj if resolved is None else resolved
            return _VAR_RE.sub(repl, obj)
        if isinstance(obj, list):
            return [FlowExecutorService.interpolate(x, ctx) for x in obj]
        if isinstance(obj, dict):
            return {k: FlowExecutorService.interpolate(v, ctx) for k, v in obj.items()}
        return obj

    @staticmethod
    def _node_map(nodes):
        return {n['id']: n for n in nodes}

    @staticmethod
    def start_execution(session, flow_id=None, flow_code=None, input_payload=None, user=None, ai_task_id=None):
        flow = None
        if flow_id:
            flow = AiBaseDao.get_by_id(session, AiSkillFlow, flow_id)
        elif flow_code:
            from app.api.dao.aiFlowDao import AiFlowDao
            flow = AiFlowDao.get_flow_by_code(session, flow_code)
        if not flow or int(getattr(flow, 'is_delete', 0) or 0) == 1:
            return None, '流程不存在'
        definition, err = FlowExecutorService.validate_definition(flow.flow_definition)
        if err:
            return None, err
        input_payload = input_payload or {}
        # 注入项目上下文
        if 'projectId' not in input_payload and 'project_id' not in input_payload:
            input_payload = dict(input_payload)
            input_payload['projectId'] = flow.project_id
            input_payload['project_id'] = flow.project_id
        if 'productId' not in input_payload and flow.product_id:
            input_payload['productId'] = flow.product_id

        execution, err_msg = AiBaseDao.create(session, AiSkillFlowExecution, {
            'flow_id': flow.id,
            'ai_task_id': ai_task_id,
            'status': 'running',
            'input_payload': input_payload,
            'node_results': [],
            'output_payload': {'definitionVersion': definition.get('version', 1)},
            'duration_seconds': 0,
        })
        if err_msg:
            return None, err_msg
        session.commit()
        return FlowExecutorService._run(session, flow, execution, definition, user=user, resume_payload=None)

    @staticmethod
    def resume_execution(session, execution_id, resume_payload=None, user=None):
        execution = AiBaseDao.get_by_id(session, AiSkillFlowExecution, execution_id)
        if not execution:
            return None, '执行记录不存在'
        if execution.status != 'waiting_human':
            return None, '当前状态不可恢复：{}'.format(execution.status)
        flow = AiBaseDao.get_by_id(session, AiSkillFlow, execution.flow_id)
        if not flow:
            return None, '流程不存在'
        definition, err = FlowExecutorService.validate_definition(flow.flow_definition)
        if err:
            return None, err
        execution.status = 'running'
        session.flush()
        session.commit()
        return FlowExecutorService._run(
            session, flow, execution, definition, user=user, resume_payload=resume_payload or {}
        )

    @staticmethod
    def cancel_execution(session, execution_id):
        execution = AiBaseDao.get_by_id(session, AiSkillFlowExecution, execution_id)
        if not execution:
            return None, '执行记录不存在'
        if execution.status in ('success', 'failed', 'canceled'):
            return {'executionId': execution.id, 'status': execution.status}, ''
        execution.status = 'canceled'
        execution.error_message = '用户取消'
        session.flush()
        session.commit()
        return {'executionId': execution.id, 'status': 'canceled'}, ''

    @staticmethod
    def _run(session, flow, execution, definition, user=None, resume_payload=None):
        start_ts = time.time()
        nodes = definition.get('nodes') or []
        edges = definition.get('edges') or []
        order, graph = FlowExecutorService._topo_order(nodes, edges)
        nmap = FlowExecutorService._node_map(nodes)

        node_results = list(execution.node_results or [])
        done_ids = {r.get('nodeId') for r in node_results if r.get('status') in ('success', 'skipped')}
        outputs = {}
        for r in node_results:
            if r.get('status') == 'success' and r.get('outputKey'):
                outputs[r['outputKey']] = r.get('output')
            if r.get('status') == 'success':
                outputs[r.get('nodeId')] = r.get('output')

        ctx = {
            'input': execution.input_payload or {},
            'outputs': outputs,
            'flow': {'id': flow.id, 'code': flow.flow_code, 'projectId': flow.project_id},
        }
        # 将 input 展平到根便于 {{input.x}}
        for k, v in (execution.input_payload or {}).items():
            ctx[k] = v

        # 若从人审恢复：完成当前 waiting 节点
        if resume_payload is not None:
            waiting = None
            for r in reversed(node_results):
                if r.get('status') == 'waiting_human':
                    waiting = r
                    break
            if waiting:
                waiting['status'] = 'success'
                waiting['output'] = resume_payload
                waiting['outputKey'] = waiting.get('outputKey') or (nmap.get(waiting['nodeId'], {}).get('config') or {}).get('outputKey') or waiting['nodeId']
                outputs[waiting['outputKey']] = resume_payload
                outputs[waiting['nodeId']] = resume_payload
                done_ids.add(waiting['nodeId'])
                # 若人审带了 testPoints / planId，写回 plan
                if resume_payload.get('testPoints') and (resume_payload.get('planId') or ctx.get('planId')):
                    try:
                        from app.api.service.caseGenerationPlanService import CaseGenerationPlanService
                        CaseGenerationPlanService.update_plan(
                            session,
                            resume_payload.get('planId') or ctx.get('planId'),
                            test_points=resume_payload.get('testPoints'),
                        )
                    except Exception as exc:
                        logger.warning('resume update plan failed: %s', exc)

        skip_branch = set()  # condition 未选中的下游

        for nid in order:
            if execution.status == 'canceled':
                break
            if nid in done_ids:
                continue
            # 若所有入边都来自 skip_branch，则跳过
            preds = [e.get('source') for e in edges if e.get('target') == nid]
            if preds and all(p in skip_branch or p in done_ids for p in preds):
                # 若存在未跳过的前驱未完成则等（拓扑保证前驱已处理）
                if preds and all(p in skip_branch for p in preds):
                    node_results.append({
                        'nodeId': nid,
                        'name': (nmap.get(nid) or {}).get('name'),
                        'type': (nmap.get(nid) or {}).get('type'),
                        'status': 'skipped',
                        'output': None,
                    })
                    skip_branch.add(nid)
                    done_ids.add(nid)
                    continue

            node = nmap.get(nid) or {}
            ntype = (node.get('type') or 'transform').lower()
            config = node.get('config') or {}
            result = {
                'nodeId': nid,
                'name': node.get('name') or nid,
                'type': ntype,
                'status': 'running',
                'startedAt': time.strftime('%Y-%m-%d %H:%M:%S'),
            }
            t0 = time.time()
            try:
                out, wait, err = FlowExecutorService._exec_node(
                    session, ntype, config, ctx, user=user
                )
                if err:
                    result['status'] = 'failed'
                    result['error'] = err
                    node_results.append(result)
                    execution.status = 'failed'
                    execution.error_message = '{}: {}'.format(node.get('name') or nid, err)
                    execution.node_results = node_results
                    execution.duration_seconds = int(time.time() - start_ts)
                    session.flush()
                    session.commit()
                    return FlowExecutorService._pack(execution, flow), ''
                if wait:
                    result['status'] = 'waiting_human'
                    result['output'] = out
                    result['outputKey'] = config.get('outputKey') or nid
                    result['waitReason'] = wait
                    node_results.append(result)
                    execution.status = 'waiting_human'
                    execution.node_results = node_results
                    execution.output_payload = dict(execution.output_payload or {}, **{
                        'waitingNodeId': nid,
                        'outputs': outputs,
                    })
                    execution.duration_seconds = int(time.time() - start_ts)
                    session.flush()
                    session.commit()
                    return FlowExecutorService._pack(execution, flow), ''

                result['status'] = 'success'
                result['output'] = out
                result['durationMs'] = int((time.time() - t0) * 1000)
                output_key = config.get('outputKey') or nid
                result['outputKey'] = output_key
                if config.get('modelSetting'):
                    result['model'] = config.get('modelSetting')
                if config.get('skillIds'):
                    result['skillIds'] = config.get('skillIds')
                outputs[output_key] = out
                outputs[nid] = out
                ctx['outputs'] = outputs
                # 快捷：计划 id
                if isinstance(out, dict):
                    if out.get('planId') or (out.get('plan') or {}).get('id'):
                        ctx['planId'] = out.get('planId') or (out.get('plan') or {}).get('id')
                    if out.get('id') and ntype == 'capability' and 'outline' in str(config.get('capability') or ''):
                        ctx['planId'] = out.get('id')
                done_ids.add(nid)

                # condition：根据结果决定跳过哪些边
                if ntype == 'condition':
                    chosen = None
                    if isinstance(out, dict):
                        chosen = out.get('branch') or out.get('next')
                    for e in edges:
                        if e.get('source') != nid:
                            continue
                        label = e.get('label') or e.get('when')
                        if chosen and label and str(label) != str(chosen):
                            skip_branch.add(e.get('target'))
            except Exception as exc:
                logger.exception('node %s failed', nid)
                result['status'] = 'failed'
                result['error'] = str(exc)[:300]
                node_results.append(result)
                execution.status = 'failed'
                execution.error_message = str(exc)[:300]
                execution.node_results = node_results
                execution.duration_seconds = int(time.time() - start_ts)
                session.flush()
                session.commit()
                return FlowExecutorService._pack(execution, flow), ''

            node_results.append(result)
            execution.node_results = node_results
            session.flush()

        if execution.status == 'running':
            execution.status = 'success'
            execution.output_payload = {
                'outputs': outputs,
                'planId': ctx.get('planId'),
            }
            execution.duration_seconds = int(time.time() - start_ts)
            execution.node_results = node_results
            session.flush()
            session.commit()
        return FlowExecutorService._pack(execution, flow), ''

    @staticmethod
    def _pack(execution, flow):
        return {
            'executionId': execution.id,
            'flowId': flow.id,
            'flowCode': flow.flow_code,
            'status': execution.status,
            'nodeResults': execution.node_results or [],
            'output': execution.output_payload or {},
            'errorMessage': execution.error_message,
            'durationSeconds': execution.duration_seconds,
            'input': execution.input_payload or {},
        }

    @staticmethod
    def _exec_node(session, ntype, config, ctx, user=None):
        """返回 (output, wait_reason_or_None, error)"""
        config = FlowExecutorService.interpolate(config, ctx) if ntype != 'condition' else config
        if ntype in ('start', 'end'):
            return {'ok': True, 'type': ntype}, None, ''

        if ntype == 'transform':
            if 'value' in config:
                return FlowExecutorService.interpolate(config.get('value'), ctx), None, ''
            expr = config.get('expr') or config.get('from')
            if expr:
                val = FlowExecutorService._resolve_path(ctx, expr.replace('{{', '').replace('}}', '').strip())
                return val, None, ''
            return FlowExecutorService.interpolate(config.get('data') or {}, ctx), None, ''

        if ntype == 'human_confirm':
            prompt = config.get('prompt') or '请确认后继续'
            preview = FlowExecutorService.interpolate(config.get('preview') or {}, ctx)
            return {'prompt': prompt, 'preview': preview, 'planId': ctx.get('planId')}, prompt, ''

        if ntype == 'condition':
            cfg = FlowExecutorService.interpolate(config, ctx)
            left = cfg.get('left')
            op = (cfg.get('op') or 'eq').lower()
            right = cfg.get('right')
            ok = False
            if op == 'eq':
                ok = left == right
            elif op == 'neq':
                ok = left != right
            elif op == 'gt':
                try:
                    ok = float(left) > float(right)
                except Exception:
                    ok = False
            elif op == 'truthy':
                ok = bool(left)
            elif op == 'contains':
                ok = str(right) in str(left)
            if ok:
                branch = cfg.get('trueBranch') or 'true'
            else:
                branch = cfg.get('falseBranch') or 'false'
            return {'ok': ok, 'branch': branch, 'left': left, 'right': right}, None, ''

        if ntype == 'llm_skill':
            return FlowExecutorService._exec_llm_skill(session, config, ctx, user=user)

        if ntype == 'capability':
            cap = config.get('capability')
            if not cap:
                return None, None, 'capability 节点缺少 capability'
            input_map = config.get('inputMap') or config.get('input') or {}
            payload = FlowExecutorService.interpolate(input_map, ctx)
            if not isinstance(payload, dict):
                payload = {'value': payload}
            # 默认带上项目
            payload.setdefault('projectId', (ctx.get('input') or {}).get('projectId') or ctx.get('projectId'))
            payload.setdefault('project_id', payload.get('projectId'))
            if ctx.get('planId') and 'planId' not in payload:
                payload['planId'] = ctx.get('planId')
            # 节点级 Skills / 模型 / 针对性描述：写入 payload
            skill_ids = config.get('skillIds') or config.get('skill_ids')
            if skill_ids and not payload.get('skillIds') and not payload.get('skill_ids'):
                payload['skillIds'] = skill_ids
            rule_ids = config.get('ruleIds') or config.get('rule_ids')
            if rule_ids and not payload.get('ruleIds') and not payload.get('rule_ids'):
                payload['ruleIds'] = rule_ids
            instruction = config.get('promptTemplate') or config.get('instruction') or config.get('nodeInstruction') or ''
            instruction = FlowExecutorService.interpolate(instruction, ctx)
            if isinstance(instruction, str):
                instruction = instruction.strip()
            else:
                instruction = json.dumps(instruction, ensure_ascii=False) if instruction else ''
            if instruction:
                payload['instruction'] = instruction
                payload['promptTemplate'] = instruction
            model_setting = config.get('modelSetting') or config.get('model_setting')
            template = payload.get('template') if isinstance(payload.get('template'), dict) else {}
            template = dict(template)
            if instruction:
                template['node_instruction'] = instruction
            if model_setting and not payload.get('modelSetting') and not payload.get('model_setting'):
                payload['modelSetting'] = model_setting
                if isinstance(model_setting, dict) and model_setting.get('model'):
                    payload.setdefault('model', model_setting.get('model'))
                    template.setdefault('model', model_setting.get('model'))
                    template.setdefault('modelSetting', model_setting)
            if template:
                payload['template'] = template
            data, err = FlowCapabilityRegistry.invoke(session, cap, payload, user=user)
            # 把本节点描述与 Skills 一并带给下游节点
            if not err:
                if isinstance(data, dict):
                    out = dict(data)
                else:
                    out = {'result': data}
                if instruction:
                    out['instruction'] = instruction
                if skill_ids:
                    out['skillIds'] = skill_ids
                if model_setting:
                    out['modelSetting'] = model_setting
                return out, None, err
            return data, None, err

        return None, None, '不支持的节点类型：{}'.format(ntype)

    @staticmethod
    def _exec_llm_skill(session, config, ctx, user=None):
        from app.api.service.aiService import AIService
        from app.api.service.documentSourceService import DocumentSourceService

        prompt_template = config.get('promptTemplate') or config.get('prompt') or '请根据上下文完成任务。'
        prompt = FlowExecutorService.interpolate(prompt_template, ctx)
        if not isinstance(prompt, str):
            prompt = json.dumps(prompt, ensure_ascii=False)

        skill_ids = config.get('skillIds') or config.get('skill_ids') or []
        rule_ids = config.get('ruleIds') or config.get('rule_ids') or []
        project_id = (ctx.get('input') or {}).get('projectId') or ctx.get('projectId')
        system_parts = []
        if skill_ids or rule_ids:
            template = {
                'project_id': project_id,
                'skill_ids': skill_ids,
                'rule_ids': rule_ids,
            }
            attached, err = DocumentSourceService._attach_generation_context(session, template)
            if err:
                return None, None, err
            for sc in attached.get('skill_contexts') or []:
                system_parts.append(sc.get('content') or '')
            for rc in attached.get('rule_contexts') or []:
                system_parts.append(rc.get('content') or '')
        system_prompt = config.get('systemPrompt') or '\n\n'.join([p for p in system_parts if p]) or None
        model_setting = config.get('modelSetting') or config.get('model_setting')
        user_id = (user or {}).get('user_id') or (user or {}).get('id')
        text, err = AIService.chat_plain(
            prompt,
            system_prompt=system_prompt,
            model_setting=model_setting,
            user_id=user_id,
            max_tokens=config.get('maxTokens') or 4000,
        )
        if err:
            return None, None, err
        # 尝试解析 JSON
        parsed = text
        try:
            raw = (text or '').strip()
            if raw.startswith('{') or raw.startswith('['):
                parsed = json.loads(raw)
            elif '```' in raw:
                m = re.search(r'```(?:json)?\s*([\s\S]*?)```', raw)
                if m:
                    parsed = json.loads(m.group(1).strip())
        except Exception:
            parsed = text
        return {
            'text': text if isinstance(parsed, (dict, list)) else parsed,
            'data': parsed if isinstance(parsed, (dict, list)) else None,
            'modelSetting': model_setting,
            'skillIds': skill_ids,
        }, None, ''
