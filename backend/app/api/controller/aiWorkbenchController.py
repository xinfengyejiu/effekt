# encoding: UTF-8
from app.api.service.aiWorkbenchService import AiWorkbenchService


class AiWorkbenchController(object):

    @staticmethod
    def list_sessions(db, user):
        return AiWorkbenchService.list_sessions(db, user)

    @staticmethod
    def create_session(db, user, data):
        return AiWorkbenchService.create_session(db, user, data or {})

    @staticmethod
    def update_session(db, user, session_id, data):
        return AiWorkbenchService.update_session(db, user, session_id, data or {})

    @staticmethod
    def delete_session(db, user, session_id):
        return AiWorkbenchService.delete_session(db, user, session_id)

    @staticmethod
    def list_messages(db, user, session_id):
        return AiWorkbenchService.list_messages(db, user, session_id)

    @staticmethod
    def post_message(db, user, session_id, data):
        return AiWorkbenchService.post_message(db, user, session_id, data or {})

    @staticmethod
    def iter_post_message_events(db, user, session_id, data):
        return AiWorkbenchService.iter_post_message_events(db, user, session_id, data or {})

    @staticmethod
    def summary_preview(db, user, range_key='week', project_id=None):
        return AiWorkbenchService.summary_preview(db, user, range_key, project_id=project_id)

    @staticmethod
    def save_as_doc_draft(db, user, message_id, data=None):
        return AiWorkbenchService.save_message_as_doc_draft(db, user, message_id, data or {})

    @staticmethod
    def export_markdown(db, user, session_id):
        return AiWorkbenchService.export_session_markdown(db, user, session_id)
