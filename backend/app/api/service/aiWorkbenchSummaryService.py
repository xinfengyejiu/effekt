# encoding: UTF-8
"""当前用户本周 / 本年工作数据聚合。"""
from __future__ import unicode_literals

from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy import func, text


class AiWorkbenchSummaryService(object):

    @staticmethod
    def _week_start(now=None):
        now = now or datetime.now()
        # 周一 00:00
        start = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
        return start

    @staticmethod
    def _year_start(now=None):
        now = now or datetime.now()
        return datetime(now.year, 1, 1)

    @staticmethod
    def range_bounds(range_key):
        now = datetime.now()
        key = (range_key or 'week').strip().lower()
        if key in ('year', 'yearly', '本年', '今年'):
            return 'year', AiWorkbenchSummaryService._year_start(now), now
        return 'week', AiWorkbenchSummaryService._week_start(now), now

    @staticmethod
    def _safe_count(session, sql, params):
        try:
            row = session.execute(text(sql), params).fetchone()
            if not row:
                return 0
            return int(row[0] or 0)
        except Exception:
            try:
                session.rollback()
            except Exception:
                pass
            return None  # 表不存在等

    @staticmethod
    def _safe_rows(session, sql, params):
        try:
            return session.execute(text(sql), params).fetchall() or []
        except Exception:
            try:
                session.rollback()
            except Exception:
                pass
            return None

    @staticmethod
    def aggregate(session, user_id, range_key='week', project_id=None):
        range_name, start, end = AiWorkbenchSummaryService.range_bounds(range_key)
        uid = int(user_id)
        params = {'uid': uid, 'start': start, 'end': end}
        pid = None
        try:
            if project_id not in (None, '', 0, '0'):
                pid = int(project_id)
                params['pid'] = pid
        except (TypeError, ValueError):
            pid = None
        proj_filter = ' AND project_id=:pid' if pid else ''
        metrics = {}
        traces = []

        def put(name, sql, label):
            val = AiWorkbenchSummaryService._safe_count(session, sql, params)
            if val is None:
                traces.append({'source': name, 'ok': False, 'note': '跳过（表或字段不可用）'})
            else:
                metrics[name] = val
                traces.append({'source': name, 'ok': True, 'count': val, 'label': label})

        put(
            'casesCreated',
            "SELECT COUNT(1) FROM test_case WHERE is_delete=0 AND created_by=:uid "
            "AND created_time >= :start AND created_time < :end" + proj_filter,
            '创建用例',
        )
        put(
            'bugsReported',
            "SELECT COUNT(1) FROM bug WHERE is_delete=0 AND reporter_id=:uid "
            "AND created_time >= :start AND created_time < :end" + proj_filter,
            '提交 Bug',
        )
        put(
            'exploreSessions',
            "SELECT COUNT(1) FROM explore_session WHERE is_delete=0 AND created_by=:uid "
            "AND created_time >= :start AND created_time < :end" + proj_filter,
            '探索 Session',
        )
        put(
            'aiTasks',
            "SELECT COUNT(1) FROM ai_test_task WHERE is_delete=0 AND created_by=:uid "
            "AND created_time >= :start AND created_time < :end" + proj_filter,
            'AI 任务',
        )
        put(
            'aiReviews',
            "SELECT COUNT(1) FROM ai_test_review WHERE is_delete=0 AND created_by=:uid "
            "AND created_time >= :start AND created_time < :end" + proj_filter,
            'AI 评审',
        )
        put(
            'workloadEstimates',
            "SELECT COUNT(1) FROM ai_workload_estimate WHERE is_delete=0 AND created_by=:uid "
            "AND created_time >= :start AND created_time < :end" + proj_filter,
            '工作量预估',
        )
        put(
            'docSharePosts',
            "SELECT COUNT(1) FROM doc_share_post WHERE is_delete=0 AND author_id=:uid "
            "AND created_time >= :start AND created_time < :end",
            '文档分享发文',
        )
        put(
            'flowExecutions',
            "SELECT COUNT(1) FROM ai_skill_flow_execution e "
            "JOIN ai_skill_flow f ON f.id=e.flow_id "
            "WHERE COALESCE(f.is_delete,0)=0 AND f.created_by=:uid "
            "AND e.created_time >= :start AND e.created_time < :end"
            + (' AND f.project_id=:pid' if pid else ''),
            '工作流执行（我创建的流）',
        )

        # 按项目 Top：用例
        project_top = []
        rows = AiWorkbenchSummaryService._safe_rows(
            session,
            "SELECT project_id, COUNT(1) AS c FROM test_case "
            "WHERE is_delete=0 AND created_by=:uid AND created_time >= :start AND created_time < :end"
            + proj_filter +
            " GROUP BY project_id ORDER BY c DESC LIMIT 5",
            params,
        )
        if rows is None:
            traces.append({'source': 'projectTopCases', 'ok': False})
        else:
            for r in rows:
                project_top.append({'projectId': int(r[0] or 0), 'casesCreated': int(r[1] or 0)})
            traces.append({'source': 'projectTopCases', 'ok': True, 'count': len(project_top)})

        # 补项目名
        for item in project_top:
            pid = item.get('projectId')
            if not pid:
                item['projectName'] = ''
                continue
            name_rows = AiWorkbenchSummaryService._safe_rows(
                session, "SELECT name FROM project WHERE id=:pid LIMIT 1", {'pid': pid}
            )
            item['projectName'] = (name_rows[0][0] if name_rows else '') or '项目{}'.format(pid)

        total = 0
        for k, v in metrics.items():
            if isinstance(v, int):
                total += v

        project_name = ''
        if pid:
            name_rows = AiWorkbenchSummaryService._safe_rows(
                session, "SELECT name FROM project WHERE id=:pid LIMIT 1", {'pid': pid}
            )
            project_name = (name_rows[0][0] if name_rows else '') or '项目{}'.format(pid)

        return {
            'range': range_name,
            'rangeLabel': '本年' if range_name == 'year' else '本周',
            'start': start.isoformat(sep=' ', timespec='seconds'),
            'end': end.isoformat(sep=' ', timespec='seconds'),
            'userId': uid,
            'projectId': pid,
            'projectName': project_name,
            'metrics': metrics,
            'projectTop': project_top,
            'totalEvents': total,
            'toolTrace': traces,
            'empty': total == 0,
        }
