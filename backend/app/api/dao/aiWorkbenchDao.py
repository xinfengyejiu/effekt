# encoding: UTF-8
from datetime import datetime

from logger import logger
from ..model.aiWorkbenchModel import AiWorkbenchSession, AiWorkbenchMessage


def _commit(session):
    try:
        if hasattr(session, 'done'):
            err = session.done(close=False)
            return err or ''
        session.commit()
        return ''
    except Exception as exc:
        try:
            session.rollback()
        except Exception:
            pass
        logger.warning('ai_workbench commit failed: %s', exc)
        return str(exc)


class AiWorkbenchDao(object):

    @staticmethod
    def create_session(session, data):
        row = AiWorkbenchSession(**data)
        session.add(row)
        err = _commit(session)
        if err:
            return None, '创建会话失败：{}'.format(err)
        return row, ''

    @staticmethod
    def get_session(session, session_id, user_id):
        return session.query(AiWorkbenchSession).filter(
            AiWorkbenchSession.id == int(session_id),
            AiWorkbenchSession.user_id == int(user_id),
            AiWorkbenchSession.is_delete == 0,
        ).first()

    @staticmethod
    def list_sessions(session, user_id, limit=50):
        return session.query(AiWorkbenchSession).filter(
            AiWorkbenchSession.user_id == int(user_id),
            AiWorkbenchSession.is_delete == 0,
        ).order_by(AiWorkbenchSession.updated_time.desc()).limit(int(limit)).all()

    @staticmethod
    def update_session(session, row, values):
        for k, v in (values or {}).items():
            setattr(row, k, v)
        row.updated_time = datetime.now()
        err = _commit(session)
        if err:
            return None, '更新会话失败：{}'.format(err)
        return row, ''

    @staticmethod
    def soft_delete_session(session, row):
        row.is_delete = 1
        row.updated_time = datetime.now()
        err = _commit(session)
        if err:
            return '删除会话失败：{}'.format(err)
        return ''

    @staticmethod
    def create_message(session, data):
        row = AiWorkbenchMessage(**data)
        session.add(row)
        err = _commit(session)
        if err:
            return None, '写入消息失败：{}'.format(err)
        return row, ''

    @staticmethod
    def list_messages(session, session_id, limit=200):
        return session.query(AiWorkbenchMessage).filter(
            AiWorkbenchMessage.session_id == int(session_id),
            AiWorkbenchMessage.is_delete == 0,
        ).order_by(AiWorkbenchMessage.id.asc()).limit(int(limit)).all()

    @staticmethod
    def get_message(session, message_id, session_id=None):
        q = session.query(AiWorkbenchMessage).filter(
            AiWorkbenchMessage.id == int(message_id),
            AiWorkbenchMessage.is_delete == 0,
        )
        if session_id is not None:
            q = q.filter(AiWorkbenchMessage.session_id == int(session_id))
        return q.first()
