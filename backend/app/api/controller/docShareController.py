# encoding: UTF-8
"""文档分享控制器。"""
from app.api.service.docShareService import DocShareService


class DocShareController(object):

    @staticmethod
    def list_categories(db, include_disabled=False):
        return DocShareService.list_categories(db, include_disabled=include_disabled)

    @staticmethod
    def create_category(db, data, user_id=None):
        return DocShareService.create_category(db, data or {}, user_id)

    @staticmethod
    def update_category(db, category_id, data):
        return DocShareService.update_category(db, category_id, data or {})

    @staticmethod
    def delete_category(db, category_id):
        return DocShareService.delete_category(db, category_id)

    @staticmethod
    def list_feed(db, params, user_info=None):
        return DocShareService.list_feed(db, params or {}, user_info)

    @staticmethod
    def list_mine(db, params, user_info):
        return DocShareService.list_mine(db, params or {}, user_info)

    @staticmethod
    def list_favorites(db, params, user_info):
        return DocShareService.list_favorites(db, params or {}, user_info)

    @staticmethod
    def get_post(db, post_id, user_info=None, inc_view=False):
        return DocShareService.get_post(db, post_id, user_info, inc_view=inc_view)

    @staticmethod
    def get_public_post(db, token):
        return DocShareService.get_public_post(db, token)

    @staticmethod
    def create_post(db, data, user_info):
        return DocShareService.create_post(db, data or {}, user_info)

    @staticmethod
    def update_post(db, post_id, data, user_info):
        return DocShareService.update_post(db, post_id, data or {}, user_info)

    @staticmethod
    def publish_post(db, post_id, user_info):
        return DocShareService.publish_post(db, post_id, user_info)

    @staticmethod
    def archive_post(db, post_id, user_info):
        return DocShareService.archive_post(db, post_id, user_info)

    @staticmethod
    def delete_post(db, post_id, user_info):
        return DocShareService.delete_post(db, post_id, user_info)

    @staticmethod
    def set_pin(db, post_id, pinned, user_info):
        return DocShareService.set_pin(db, post_id, pinned, user_info)

    @staticmethod
    def set_featured(db, post_id, featured, user_info):
        return DocShareService.set_featured(db, post_id, featured, user_info)

    @staticmethod
    def enable_share(db, post_id, data, user_info):
        return DocShareService.enable_share(db, post_id, data or {}, user_info)

    @staticmethod
    def disable_share(db, post_id, user_info):
        return DocShareService.disable_share(db, post_id, user_info)

    @staticmethod
    def upload_image(file_bytes, filename, user_info):
        return DocShareService.upload_image(file_bytes, filename, user_info)

    @staticmethod
    def import_markdown(db, data, user_info):
        return DocShareService.import_markdown(db, data or {}, user_info)

    @staticmethod
    def list_comments(db, post_id):
        return DocShareService.list_comments(db, post_id)

    @staticmethod
    def add_comment(db, post_id, data, user_info):
        return DocShareService.add_comment(db, post_id, data or {}, user_info)

    @staticmethod
    def delete_comment(db, comment_id, user_info):
        return DocShareService.delete_comment(db, comment_id, user_info)

    @staticmethod
    def toggle_like(db, post_id, user_info):
        return DocShareService.toggle_like(db, post_id, user_info)

    @staticmethod
    def toggle_favorite(db, post_id, user_info):
        return DocShareService.toggle_favorite(db, post_id, user_info)
