# encoding: UTF-8
"""项目质量指标聚合：驾驶舱与提测检查单同源计算器。"""
from __future__ import print_function

from datetime import datetime, timedelta

from sqlalchemy import func

from app.api.dao.bugDao import BugDao
from app.api.model.apiAutoModel import ApiAutoAsset
from app.api.model.caseModel import TestCase
from app.api.model.contractModel import ContractRun
from app.api.model.inspectionModel import InspectionExecution
from app.api.model.planModel import PlanCase, TestPlan
from app.api.model.preciseTestModel import PreciseAnalysis, PreciseQualityGate


# 健康分权重（常量，本期不做 UI 配置）
_WEIGHTS = {
    'auto_rate': 25,
    'open_bugs': 20,
    'breaking': 25,
    'inspection_fail': 20,
    'plan_progress': 10,
}


class ProjectQualityMetricsService(object):

    @staticmethod
    def _time_window(time_range='last_24h'):
        tr = time_range or 'last_24h'
        now = datetime.now()
        if tr == 'today':
            start = datetime(now.year, now.month, now.day)
        elif tr == 'last_7d':
            start = now - timedelta(days=7)
        else:
            start = now - timedelta(hours=24)
            tr = 'last_24h'
        return start, now, tr

    @staticmethod
    def _tr_label(tr):
        return {
            'today': '今天',
            'last_24h': '24 小时',
            'last_7d': '7 天',
        }.get(tr, tr or '近期')

    @staticmethod
    def collect(db, project_id, time_range='last_24h'):
        """聚合项目质量事实，供驾驶舱与 precheck 共用。"""
        project_id = int(project_id)
        start, end, tr = ProjectQualityMetricsService._time_window(time_range)

        case_q = db.query(TestCase).filter(
            TestCase.project_id == project_id,
            TestCase.is_delete == 0,
        )
        case_total = case_q.count()
        case_ai = case_q.filter(TestCase.is_ai_generated == 1).count()
        case_auto = case_q.filter(TestCase.is_auto == 1).count()
        asset_n = db.query(func.count(ApiAutoAsset.id)).filter(
            ApiAutoAsset.project_id == project_id,
            ApiAutoAsset.is_delete == 0,
            ApiAutoAsset.status == 'active',
        ).scalar()
        asset_n = int(asset_n or 0)
        has_auto_asset = asset_n > 0 or case_auto > 0
        auto_rate = round(100.0 * case_auto / case_total, 1) if case_total else None
        ai_rate = round(100.0 * case_ai / case_total, 1) if case_total else 0.0

        plans = db.query(TestPlan).filter(
            TestPlan.project_id == project_id,
            TestPlan.is_delete == 0,
        ).all()
        plan_total = len(plans)
        plan_done = sum(1 for p in plans if int(p.status or 0) in (2, 4))
        plan_active = sum(1 for p in plans if int(p.status or 0) == 1)
        plan_ids = [p.id for p in plans]
        unexecuted_cases = 0
        if plan_ids:
            unexecuted_cases = db.query(func.count(PlanCase.id)).filter(
                PlanCase.plan_id.in_(plan_ids),
                PlanCase.status == 0,
            ).scalar() or 0
            unexecuted_cases = int(unexecuted_cases)

        bug_stats = BugDao.get_stats(db, project_id=project_id)
        open_bugs = int(
            (bug_stats.get('new') or 0)
            + (bug_stats.get('pending') or 0)
            + (bug_stats.get('in_progress') or 0)
        )

        breaking = db.query(func.coalesce(func.sum(ContractRun.breaking_count), 0)).filter(
            ContractRun.project_id == project_id,
            ContractRun.created_time >= start,
            ContractRun.created_time <= end,
        ).scalar()
        breaking = int(breaking or 0)
        latest_break_run = db.query(ContractRun).filter(
            ContractRun.project_id == project_id,
            ContractRun.breaking_count > 0,
        ).order_by(ContractRun.id.desc()).first()
        suite_id_for_rerun = None
        if latest_break_run and latest_break_run.suite_id:
            suite_id_for_rerun = latest_break_run.suite_id

        inspection_fail = db.query(func.count(InspectionExecution.id)).filter(
            InspectionExecution.project_id == project_id,
            InspectionExecution.created_time >= start,
            InspectionExecution.status.in_([3, 4, 5]),
        ).scalar()
        inspection_fail = int(inspection_fail or 0)
        latest_fail_exec = db.query(InspectionExecution).filter(
            InspectionExecution.project_id == project_id,
            InspectionExecution.status.in_([3, 4, 5]),
        ).order_by(InspectionExecution.id.desc()).first()

        gate = None
        analysis = db.query(PreciseAnalysis).filter(
            PreciseAnalysis.project_id == project_id,
            PreciseAnalysis.is_delete == 0,
        ).order_by(PreciseAnalysis.id.desc()).first()
        if analysis:
            gate_row = db.query(PreciseQualityGate).filter(
                PreciseQualityGate.analysis_id == analysis.id,
                PreciseQualityGate.is_delete == 0,
            ).order_by(PreciseQualityGate.id.desc()).first()
            if gate_row:
                gate = {
                    'analysisId': analysis.id,
                    'gateStatus': gate_row.gate_status,
                    'riskLevel': gate_row.risk_level,
                    'actualLineRate': float(gate_row.actual_line_rate) if gate_row.actual_line_rate is not None else None,
                    'blockReasons': gate_row.block_reasons or [],
                }

        cards = {
            'cases': {
                'key': 'cases',
                'title': '用例规模',
                'total': case_total,
                'aiCount': case_ai,
                'aiRate': ai_rate,
                'autoCount': case_auto,
                'autoRate': auto_rate,
                'hasAutoAsset': has_auto_asset,
                'assetCount': asset_n,
                'route': '/test-platform/case?projectId={}'.format(project_id),
                'level': 'ok' if has_auto_asset else 'info',
                'summary': (
                    '用例 {} · AI {:.0f}% · 自动化 {:.1f}%'.format(case_total, ai_rate or 0, auto_rate or 0)
                    if has_auto_asset
                    else '用例 {} · 暂无接口自动化资产'.format(case_total)
                ),
            },
            'plans': {
                'key': 'plans',
                'title': '计划进度',
                'total': plan_total,
                'done': plan_done,
                'active': plan_active,
                'unexecutedCases': unexecuted_cases,
                'route': '/test-platform/plan?projectId={}'.format(project_id),
                'level': 'warn' if unexecuted_cases > 0 else 'ok',
                'summary': '计划 {} · 完成 {} · 未执行用例 {}'.format(plan_total, plan_done, unexecuted_cases),
            },
            'bugs': {
                'key': 'bugs',
                'title': '未关闭 Bug',
                'openCount': open_bugs,
                'total': int(bug_stats.get('total') or 0),
                'route': '/bug/list?projectId={}&status=open'.format(project_id),
                'level': 'block' if open_bugs >= 20 else ('warn' if open_bugs > 0 else 'ok'),
                'summary': '未关闭 {} / 共 {}'.format(open_bugs, bug_stats.get('total') or 0),
            },
            'contract': {
                'key': 'contract',
                'title': '契约漂移',
                'breakingCount': breaking,
                'timeRange': tr,
                'suiteId': suite_id_for_rerun,
                'runId': latest_break_run.id if latest_break_run else None,
                'route': '/contract/runs?project_id={}'.format(project_id),
                'level': 'block' if breaking > 0 else 'ok',
                'summary': '近 {} breaking {}'.format(ProjectQualityMetricsService._tr_label(tr), breaking),
            },
            'inspection': {
                'key': 'inspection',
                'title': '巡检健康',
                'failCount': inspection_fail,
                'timeRange': tr,
                'executionId': latest_fail_exec.id if latest_fail_exec else None,
                'route': (
                    '/inspection/executions?id={}'.format(latest_fail_exec.id)
                    if latest_fail_exec else '/inspection/executions'
                ),
                'level': 'block' if inspection_fail > 0 else 'ok',
                'summary': '近 {} 失败/异常 {}'.format(
                    ProjectQualityMetricsService._tr_label(tr), inspection_fail
                ),
            },
            'precise': {
                'key': 'precise',
                'title': '精准/门禁',
                'available': bool(gate),
                'gate': gate,
                'route': '/precise/quality-gate?projectId={}'.format(project_id),
                'level': (
                    'block' if gate and str(gate.get('gateStatus') or '').lower() in ('block', 'fail', 'failed')
                    else ('ok' if gate else 'info')
                ),
                'summary': (
                    '门禁 {} · 风险 {}'.format(gate.get('gateStatus'), gate.get('riskLevel'))
                    if gate else '暂无精准门禁记录'
                ),
            },
        }

        health_score, health_level = ProjectQualityMetricsService._score(cards, has_auto_asset)
        checklist = ProjectQualityMetricsService.build_checklist(project_id, cards, tr)

        return {
            'projectId': project_id,
            'timeRange': tr,
            'timeRangeLabel': ProjectQualityMetricsService._tr_label(tr),
            'generatedAt': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            'healthScore': health_score,
            'healthLevel': health_level,
            'cards': cards,
            'checklist': checklist,
            'dashboardRoute': '/test-platform/project/detail?projectId={}&tab=quality'.format(project_id),
        }

    @staticmethod
    def _score(cards, has_auto_asset):
        score = 100
        # 自动化
        if not has_auto_asset:
            score -= 10  # 信息性扣分，不按假 0 重罚
        else:
            rate = cards['cases'].get('autoRate') or 0
            if rate < 10:
                score -= int(_WEIGHTS['auto_rate'] * 0.8)
            elif rate < 30:
                score -= int(_WEIGHTS['auto_rate'] * 0.4)
        # Bug
        open_bugs = cards['bugs'].get('openCount') or 0
        if open_bugs >= 20:
            score -= _WEIGHTS['open_bugs']
        elif open_bugs >= 5:
            score -= int(_WEIGHTS['open_bugs'] * 0.5)
        elif open_bugs > 0:
            score -= int(_WEIGHTS['open_bugs'] * 0.2)
        # breaking
        if (cards['contract'].get('breakingCount') or 0) > 0:
            score -= _WEIGHTS['breaking']
        # inspection
        if (cards['inspection'].get('failCount') or 0) > 0:
            score -= _WEIGHTS['inspection_fail']
        # plan
        if (cards['plans'].get('unexecutedCases') or 0) > 50:
            score -= _WEIGHTS['plan_progress']
        elif (cards['plans'].get('unexecutedCases') or 0) > 0:
            score -= int(_WEIGHTS['plan_progress'] * 0.4)

        score = max(0, min(100, score))
        if score >= 80:
            level = 'green'
        elif score >= 60:
            level = 'yellow'
        else:
            level = 'red'
        return score, level

    @staticmethod
    def build_checklist(project_id, cards, tr):
        """结构化提测检查单：结论 + 依据卡片。"""
        blockers = []
        warnings = []
        passed = []
        evidence = []

        c = cards['contract']
        evidence.append({
            'key': 'contract',
            'title': c['title'],
            'value': c['breakingCount'],
            'summary': c['summary'],
            'level': c['level'],
            'route': c['route'],
        })
        if c['breakingCount'] > 0:
            blockers.append(c['summary'])
        else:
            passed.append('近 {} 无契约 breaking'.format(ProjectQualityMetricsService._tr_label(tr)))

        i = cards['inspection']
        evidence.append({
            'key': 'inspection',
            'title': i['title'],
            'value': i['failCount'],
            'summary': i['summary'],
            'level': i['level'],
            'route': i['route'],
        })
        if i['failCount'] > 0:
            blockers.append(i['summary'])
        else:
            passed.append('近 {} 无巡检失败/异常'.format(ProjectQualityMetricsService._tr_label(tr)))

        b = cards['bugs']
        evidence.append({
            'key': 'bugs',
            'title': b['title'],
            'value': b['openCount'],
            'summary': b['summary'],
            'level': b['level'],
            'route': b['route'],
        })
        if b['openCount'] >= 20:
            blockers.append('未关闭 Bug {}（阈值）'.format(b['openCount']))
        elif b['openCount'] > 0:
            warnings.append('未关闭 Bug {}'.format(b['openCount']))
        else:
            passed.append('无未关闭 Bug')

        p = cards['plans']
        evidence.append({
            'key': 'plans',
            'title': p['title'],
            'value': p['unexecutedCases'],
            'summary': p['summary'],
            'level': p['level'],
            'route': p['route'],
        })
        if p['unexecutedCases'] > 0:
            warnings.append('计划未执行用例 {}'.format(p['unexecutedCases']))
        else:
            passed.append('计划用例均已执行或暂无计划用例')

        ca = cards['cases']
        evidence.append({
            'key': 'cases',
            'title': '自动化率',
            'value': ca.get('autoRate'),
            'summary': ca['summary'],
            'level': ca['level'],
            'route': ca['route'],
        })
        if not ca.get('hasAutoAsset'):
            warnings.append('暂无接口自动化资产（不按 0% 计）')
        elif (ca.get('autoRate') or 0) < 10:
            warnings.append('自动化率偏低 {:.1f}%'.format(ca.get('autoRate') or 0))
        else:
            passed.append('自动化率 {:.1f}%'.format(ca.get('autoRate') or 0))

        pr = cards['precise']
        if pr.get('available'):
            evidence.append({
                'key': 'precise',
                'title': pr['title'],
                'value': (pr.get('gate') or {}).get('gateStatus'),
                'summary': pr['summary'],
                'level': pr['level'],
                'route': pr['route'],
            })
            if pr['level'] == 'block':
                blockers.append(pr['summary'])
            else:
                passed.append(pr['summary'])

        if blockers:
            conclusion = '阻断'
            conclusion_level = 'block'
            text = '提测前检查：存在 {} 个阻断项，建议暂缓提测。'.format(len(blockers))
        elif warnings:
            conclusion = '有风险'
            conclusion_level = 'warn'
            text = '提测前检查：无硬性阻断，但有 {} 个风险项需确认。'.format(len(warnings))
        else:
            conclusion = '可提测'
            conclusion_level = 'ok'
            text = '提测前检查：当前窗内门禁项均已通过。'

        return {
            'conclusion': conclusion,
            'conclusionLevel': conclusion_level,
            'summaryText': text,
            'blockers': blockers,
            'warnings': warnings,
            'passed': passed,
            'evidence': evidence,
            'dashboardRoute': '/test-platform/project/detail?projectId={}&tab=quality'.format(project_id),
        }

    @staticmethod
    def release_checklist(db, project_id, time_range='last_24h'):
        metrics = ProjectQualityMetricsService.collect(db, project_id, time_range=time_range)
        return {
            'projectId': metrics['projectId'],
            'timeRange': metrics['timeRange'],
            'timeRangeLabel': metrics['timeRangeLabel'],
            'generatedAt': metrics['generatedAt'],
            'healthScore': metrics['healthScore'],
            'healthLevel': metrics['healthLevel'],
            'checklist': metrics['checklist'],
            'cards': metrics['cards'],
            'dashboardRoute': metrics['dashboardRoute'],
        }
