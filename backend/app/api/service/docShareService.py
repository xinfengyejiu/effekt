# encoding: UTF-8
"""文档分享（组内博客）业务服务。"""
import os
import re
import secrets
import uuid
from datetime import datetime

from sqlalchemy import or_, func

from app.api.model.docShareModel import (
    DocShareCategory, DocSharePost, DocShareComment, DocShareLike, DocShareFavorite,
)
from app.api.model.userModel import User

_ROOT_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DOC_SHARE_UPLOAD_DIR = os.path.join(_ROOT_DIR, 'attachment', 'doc_share')
DOC_SHARE_URL_PREFIX = '/attachment/doc_share'


def _parse_int(value, default=None):
    if value is None or value == '':
        return default
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _parse_tags(raw):
    if raw is None:
        return []
    if isinstance(raw, list):
        return [str(x).strip() for x in raw if str(x).strip()]
    if isinstance(raw, str):
        parts = re.split(r'[,，\s]+', raw.strip())
        return [p for p in parts if p]
    return []


def _user_map(db, user_ids):
    ids = [i for i in set(user_ids or []) if i]
    if not ids:
        return {}
    rows = db.query(User).filter(User.id.in_(ids), User.is_delete == 0).all()
    result = {}
    for u in rows:
        result[u.id] = {
            'id': u.id,
            'username': u.username,
            'real_name': u.real_name or u.username,
            'avatar': u.avatar,
        }
    return result


def _has_code(user_info, code):
    codes = (user_info or {}).get('permission_codes') or []
    return code in codes


def _can_edit_post(post, user_info):
    uid = (user_info or {}).get('user_id')
    if not uid:
        return False
    if int(post.author_id) == int(uid):
        return True
    return _has_code(user_info, 'doc_share:post:moderate')


def _serialize_post(post, authors=None, category=None, extra=None):
    data = post.to_dict()
    author = (authors or {}).get(post.author_id) or {}
    data['author_name'] = author.get('real_name') or author.get('username') or ''
    data['author'] = author
    if category:
        data['category_name'] = category.name
        data['category_code'] = category.code
    else:
        data['category_name'] = None
        data['category_code'] = None
    if extra:
        data.update(extra)
    # 列表不必带全文时可裁剪，由调用方决定
    return data


class DocShareService(object):

    # ── 分类 ─────────────────────────────────────────────

    @staticmethod
    def list_categories(db, include_disabled=False):
        q = db.query(DocShareCategory).filter(DocShareCategory.is_delete == 0)
        if not include_disabled:
            q = q.filter(DocShareCategory.status == 1)
        rows = q.order_by(DocShareCategory.sort.asc(), DocShareCategory.id.asc()).all()
        return [r.to_dict() for r in rows]

    @staticmethod
    def create_category(db, data, user_id=None):
        name = (data.get('name') or '').strip()
        code = (data.get('code') or '').strip()
        if not name or not code:
            return None, '名称和编码不能为空'
        exists = db.query(DocShareCategory).filter(
            DocShareCategory.code == code, DocShareCategory.is_delete == 0
        ).first()
        if exists:
            return None, '分类编码已存在'
        row = DocShareCategory(
            name=name,
            code=code,
            sort=_parse_int(data.get('sort'), 0) or 0,
            status=_parse_int(data.get('status'), 1),
            created_by=user_id,
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        return row.to_dict(), ''

    @staticmethod
    def update_category(db, category_id, data):
        row = db.query(DocShareCategory).filter(
            DocShareCategory.id == int(category_id), DocShareCategory.is_delete == 0
        ).first()
        if not row:
            return None, '分类不存在'
        if 'name' in data and data.get('name') is not None:
            row.name = str(data.get('name')).strip()
        if 'code' in data and data.get('code') is not None:
            new_code = str(data.get('code')).strip()
            if new_code != row.code:
                exists = db.query(DocShareCategory).filter(
                    DocShareCategory.code == new_code,
                    DocShareCategory.is_delete == 0,
                    DocShareCategory.id != row.id,
                ).first()
                if exists:
                    return None, '分类编码已存在'
                row.code = new_code
        if 'sort' in data:
            row.sort = _parse_int(data.get('sort'), row.sort)
        if 'status' in data:
            row.status = _parse_int(data.get('status'), row.status)
        db.commit()
        db.refresh(row)
        return row.to_dict(), ''

    @staticmethod
    def delete_category(db, category_id):
        row = db.query(DocShareCategory).filter(
            DocShareCategory.id == int(category_id), DocShareCategory.is_delete == 0
        ).first()
        if not row:
            return None, '分类不存在'
        row.is_delete = 1
        db.commit()
        return {'id': int(category_id)}, ''

    # ── 文章列表 / 详情 ─────────────────────────────────

    @staticmethod
    def list_feed(db, params, user_info=None):
        page_no = max(_parse_int(params.get('page_no'), 1) or 1, 1)
        page_size = min(max(_parse_int(params.get('page_size'), 20) or 20, 1), 100)
        q = db.query(DocSharePost).filter(
            DocSharePost.is_delete == 0,
            DocSharePost.status == 'published',
        )
        category_id = _parse_int(params.get('category_id'))
        if category_id:
            q = q.filter(DocSharePost.category_id == category_id)
        keyword = (params.get('keyword') or '').strip()
        if keyword:
            like = '%{}%'.format(keyword.replace('%', r'\%').replace('_', r'\_'))
            q = q.filter(or_(DocSharePost.title.ilike(like), DocSharePost.summary.ilike(like)))
        tag = (params.get('tag') or '').strip()
        if tag:
            q = q.filter(DocSharePost.tags.contains([tag]))
        total = q.count()
        rows = q.order_by(
            DocSharePost.is_pinned.desc(),
            DocSharePost.published_at.desc().nullslast(),
            DocSharePost.id.desc(),
        ).offset((page_no - 1) * page_size).limit(page_size).all()
        authors = _user_map(db, [r.author_id for r in rows])
        cat_ids = [r.category_id for r in rows if r.category_id]
        cats = {}
        if cat_ids:
            for c in db.query(DocShareCategory).filter(DocShareCategory.id.in_(cat_ids)).all():
                cats[c.id] = c
        items = []
        for r in rows:
            item = _serialize_post(r, authors, cats.get(r.category_id))
            item.pop('content_md', None)
            items.append(item)
        return {'items': items, 'total': total, 'page_no': page_no, 'page_size': page_size}

    @staticmethod
    def list_mine(db, params, user_info):
        uid = (user_info or {}).get('user_id')
        if not uid:
            return None, '未登录'
        page_no = max(_parse_int(params.get('page_no'), 1) or 1, 1)
        page_size = min(max(_parse_int(params.get('page_size'), 20) or 20, 1), 100)
        q = db.query(DocSharePost).filter(
            DocSharePost.is_delete == 0,
            DocSharePost.author_id == int(uid),
        )
        status = (params.get('status') or '').strip()
        if status:
            q = q.filter(DocSharePost.status == status)
        keyword = (params.get('keyword') or '').strip()
        if keyword:
            like = '%{}%'.format(keyword.replace('%', r'\%').replace('_', r'\_'))
            q = q.filter(DocSharePost.title.ilike(like))
        total = q.count()
        rows = q.order_by(DocSharePost.updated_time.desc(), DocSharePost.id.desc()).offset(
            (page_no - 1) * page_size
        ).limit(page_size).all()
        authors = _user_map(db, [r.author_id for r in rows])
        items = []
        for r in rows:
            item = _serialize_post(r, authors)
            item.pop('content_md', None)
            items.append(item)
        return {'items': items, 'total': total, 'page_no': page_no, 'page_size': page_size}, ''

    @staticmethod
    def list_favorites(db, params, user_info):
        uid = (user_info or {}).get('user_id')
        if not uid:
            return None, '未登录'
        page_no = max(_parse_int(params.get('page_no'), 1) or 1, 1)
        page_size = min(max(_parse_int(params.get('page_size'), 20) or 20, 1), 100)
        q = db.query(DocShareFavorite, DocSharePost).join(
            DocSharePost, DocSharePost.id == DocShareFavorite.post_id
        ).filter(
            DocShareFavorite.user_id == int(uid),
            DocShareFavorite.is_delete == 0,
            DocSharePost.is_delete == 0,
            DocSharePost.status == 'published',
        )
        total = q.count()
        rows = q.order_by(DocShareFavorite.created_time.desc()).offset(
            (page_no - 1) * page_size
        ).limit(page_size).all()
        posts = [p for _, p in rows]
        authors = _user_map(db, [p.author_id for p in posts])
        items = []
        for p in posts:
            item = _serialize_post(p, authors)
            item.pop('content_md', None)
            items.append(item)
        return {'items': items, 'total': total, 'page_no': page_no, 'page_size': page_size}, ''

    @staticmethod
    def get_post(db, post_id, user_info=None, inc_view=False):
        post = db.query(DocSharePost).filter(
            DocSharePost.id == int(post_id), DocSharePost.is_delete == 0
        ).first()
        if not post:
            return None, '文档不存在'
        uid = (user_info or {}).get('user_id')
        if post.status != 'published':
            if not uid or (int(post.author_id) != int(uid) and not _has_code(user_info, 'doc_share:post:moderate')):
                return None, '文档不存在或未发布'
        if inc_view and post.status == 'published':
            post.view_count = (post.view_count or 0) + 1
            db.commit()
            db.refresh(post)
        authors = _user_map(db, [post.author_id])
        category = None
        if post.category_id:
            category = db.query(DocShareCategory).filter(
                DocShareCategory.id == post.category_id, DocShareCategory.is_delete == 0
            ).first()
        extra = {
            'can_edit': _can_edit_post(post, user_info),
            'liked': False,
            'favorited': False,
        }
        if uid:
            liked = db.query(DocShareLike).filter(
                DocShareLike.post_id == post.id,
                DocShareLike.user_id == int(uid),
                DocShareLike.is_delete == 0,
            ).first()
            fav = db.query(DocShareFavorite).filter(
                DocShareFavorite.post_id == post.id,
                DocShareFavorite.user_id == int(uid),
                DocShareFavorite.is_delete == 0,
            ).first()
            extra['liked'] = bool(liked)
            extra['favorited'] = bool(fav)
        return _serialize_post(post, authors, category, extra), ''

    @staticmethod
    def get_public_post(db, token):
        token = (token or '').strip()
        if not token:
            return None, '无效分享链接'
        post = db.query(DocSharePost).filter(
            DocSharePost.share_token == token,
            DocSharePost.is_delete == 0,
        ).first()
        if not post:
            return None, '分享不存在或已失效'
        if post.status != 'published' or int(post.share_enabled or 0) != 1:
            return None, '分享不存在或已关闭'
        if post.share_expire_at and post.share_expire_at < datetime.now():
            return None, '分享链接已过期'
        post.view_count = (post.view_count or 0) + 1
        db.commit()
        db.refresh(post)
        authors = _user_map(db, [post.author_id])
        category = None
        if post.category_id:
            category = db.query(DocShareCategory).filter(
                DocShareCategory.id == post.category_id
            ).first()
        data = _serialize_post(post, authors, category)
        # 公开脱敏：去掉 token 管理字段外的敏感信息
        data.pop('share_token', None)
        data['share_enabled'] = 1
        return data, ''

    # ── 文章写操作 ───────────────────────────────────────

    @staticmethod
    def create_post(db, data, user_info):
        uid = (user_info or {}).get('user_id')
        if not uid:
            return None, '未登录'
        title = (data.get('title') or '').strip()
        if not title:
            return None, '标题不能为空'
        status = (data.get('status') or 'draft').strip()
        if status not in ('draft', 'published', 'archived'):
            status = 'draft'
        post = DocSharePost(
            title=title,
            summary=(data.get('summary') or '').strip() or None,
            cover_url=(data.get('cover_url') or '').strip() or None,
            content_md=data.get('content_md') if data.get('content_md') is not None else '',
            category_id=_parse_int(data.get('category_id')),
            tags=_parse_tags(data.get('tags')),
            status=status,
            author_id=int(uid),
            created_by=int(uid),
            published_at=datetime.now() if status == 'published' else None,
        )
        db.add(post)
        db.commit()
        db.refresh(post)
        return post.to_dict(), ''

    @staticmethod
    def update_post(db, post_id, data, user_info):
        post = db.query(DocSharePost).filter(
            DocSharePost.id == int(post_id), DocSharePost.is_delete == 0
        ).first()
        if not post:
            return None, '文档不存在'
        if not _can_edit_post(post, user_info):
            return None, '无权编辑该文档'
        if 'title' in data and data.get('title') is not None:
            title = str(data.get('title')).strip()
            if not title:
                return None, '标题不能为空'
            post.title = title
        if 'summary' in data:
            post.summary = (data.get('summary') or '').strip() or None
        if 'cover_url' in data:
            post.cover_url = (data.get('cover_url') or '').strip() or None
        if 'content_md' in data and data.get('content_md') is not None:
            post.content_md = data.get('content_md') or ''
        if 'category_id' in data:
            post.category_id = _parse_int(data.get('category_id'))
        if 'tags' in data:
            post.tags = _parse_tags(data.get('tags'))
        db.commit()
        db.refresh(post)
        return post.to_dict(), ''

    @staticmethod
    def publish_post(db, post_id, user_info):
        post = db.query(DocSharePost).filter(
            DocSharePost.id == int(post_id), DocSharePost.is_delete == 0
        ).first()
        if not post:
            return None, '文档不存在'
        if not _can_edit_post(post, user_info):
            return None, '无权发布该文档'
        if not (post.title or '').strip():
            return None, '标题不能为空'
        post.status = 'published'
        if not post.published_at:
            post.published_at = datetime.now()
        db.commit()
        db.refresh(post)
        return post.to_dict(), ''

    @staticmethod
    def archive_post(db, post_id, user_info):
        post = db.query(DocSharePost).filter(
            DocSharePost.id == int(post_id), DocSharePost.is_delete == 0
        ).first()
        if not post:
            return None, '文档不存在'
        if not _can_edit_post(post, user_info):
            return None, '无权下架该文档'
        post.status = 'archived'
        post.share_enabled = 0
        db.commit()
        db.refresh(post)
        return post.to_dict(), ''

    @staticmethod
    def delete_post(db, post_id, user_info):
        post = db.query(DocSharePost).filter(
            DocSharePost.id == int(post_id), DocSharePost.is_delete == 0
        ).first()
        if not post:
            return None, '文档不存在'
        if not _can_edit_post(post, user_info):
            return None, '无权删除该文档'
        post.is_delete = 1
        post.share_enabled = 0
        db.commit()
        return {'id': int(post_id)}, ''

    @staticmethod
    def set_pin(db, post_id, pinned, user_info):
        if not _has_code(user_info, 'doc_share:post:moderate'):
            return None, '需要审核权限'
        post = db.query(DocSharePost).filter(
            DocSharePost.id == int(post_id), DocSharePost.is_delete == 0
        ).first()
        if not post:
            return None, '文档不存在'
        post.is_pinned = 1 if pinned else 0
        db.commit()
        db.refresh(post)
        return post.to_dict(), ''

    @staticmethod
    def set_featured(db, post_id, featured, user_info):
        if not _has_code(user_info, 'doc_share:post:moderate'):
            return None, '需要审核权限'
        post = db.query(DocSharePost).filter(
            DocSharePost.id == int(post_id), DocSharePost.is_delete == 0
        ).first()
        if not post:
            return None, '文档不存在'
        post.is_featured = 1 if featured else 0
        db.commit()
        db.refresh(post)
        return post.to_dict(), ''

    @staticmethod
    def enable_share(db, post_id, data, user_info):
        post = db.query(DocSharePost).filter(
            DocSharePost.id == int(post_id), DocSharePost.is_delete == 0
        ).first()
        if not post:
            return None, '文档不存在'
        if not _can_edit_post(post, user_info):
            return None, '无权操作分享'
        if post.status != 'published':
            return None, '请先发布文档再生成外链'
        refresh = bool(data.get('refresh')) if data else False
        if refresh or not post.share_token:
            post.share_token = secrets.token_urlsafe(24)
        post.share_enabled = 1
        expire_at = None
        if data and data.get('expire_at'):
            try:
                expire_at = datetime.strptime(str(data.get('expire_at'))[:19], '%Y-%m-%d %H:%M:%S')
            except Exception:
                try:
                    expire_at = datetime.strptime(str(data.get('expire_at'))[:10], '%Y-%m-%d')
                except Exception:
                    return None, '过期时间格式错误'
        if data and 'expire_at' in data:
            post.share_expire_at = expire_at
        db.commit()
        db.refresh(post)
        return {
            'id': post.id,
            'share_enabled': post.share_enabled,
            'share_token': post.share_token,
            'share_expire_at': post.share_expire_at.strftime('%Y-%m-%d %H:%M:%S') if post.share_expire_at else None,
            'share_path': '/share/p/{}'.format(post.share_token),
        }, ''

    @staticmethod
    def disable_share(db, post_id, user_info):
        post = db.query(DocSharePost).filter(
            DocSharePost.id == int(post_id), DocSharePost.is_delete == 0
        ).first()
        if not post:
            return None, '文档不存在'
        if not _can_edit_post(post, user_info):
            return None, '无权操作分享'
        post.share_enabled = 0
        db.commit()
        return {'id': post.id, 'share_enabled': 0}, ''

    @staticmethod
    def upload_image(file_bytes, filename, user_info):
        if not (user_info or {}).get('user_id'):
            return None, '未登录'
        if not file_bytes:
            return None, '空文件'
        ext = os.path.splitext(filename or '')[1].lower()
        if ext not in ('.png', '.jpg', '.jpeg', '.gif', '.webp', '.bmp'):
            return None, '仅支持图片文件'
        if len(file_bytes) > 8 * 1024 * 1024:
            return None, '图片不能超过 8MB'
        os.makedirs(DOC_SHARE_UPLOAD_DIR, exist_ok=True)
        new_name = '{}{}'.format(uuid.uuid4().hex, ext or '.png')
        path = os.path.join(DOC_SHARE_UPLOAD_DIR, new_name)
        with open(path, 'wb') as f:
            f.write(file_bytes)
        url = '{}/{}'.format(DOC_SHARE_URL_PREFIX, new_name)
        return {'url': url, 'filename': new_name}, ''

    @staticmethod
    def import_markdown(db, data, user_info):
        uid = (user_info or {}).get('user_id')
        if not uid:
            return None, '未登录'
        content = data.get('content_md') or data.get('content') or ''
        title = (data.get('title') or '').strip()
        if not title:
            for line in content.splitlines():
                m = re.match(r'^#\s+(.+)$', line.strip())
                if m:
                    title = m.group(1).strip()
                    break
        if not title:
            title = (data.get('filename') or '导入文档').replace('.md', '').replace('.markdown', '')
        payload = {
            'title': title[:256],
            'summary': (data.get('summary') or '')[:512],
            'content_md': content,
            'category_id': data.get('category_id'),
            'tags': data.get('tags'),
            'status': 'draft',
        }
        return DocShareService.create_post(db, payload, user_info)

    # ── 评论 / 点赞 / 收藏 ───────────────────────────────

    @staticmethod
    def list_comments(db, post_id):
        rows = db.query(DocShareComment).filter(
            DocShareComment.post_id == int(post_id),
            DocShareComment.is_delete == 0,
        ).order_by(DocShareComment.created_time.asc()).all()
        authors = _user_map(db, [r.user_id for r in rows])
        items = []
        for r in rows:
            d = r.to_dict()
            u = authors.get(r.user_id) or {}
            d['user_name'] = u.get('real_name') or u.get('username') or ''
            d['avatar'] = u.get('avatar')
            items.append(d)
        return {'items': items, 'total': len(items)}

    @staticmethod
    def add_comment(db, post_id, data, user_info):
        uid = (user_info or {}).get('user_id')
        if not uid:
            return None, '未登录'
        post = db.query(DocSharePost).filter(
            DocSharePost.id == int(post_id),
            DocSharePost.is_delete == 0,
            DocSharePost.status == 'published',
        ).first()
        if not post:
            return None, '文档不存在或未发布'
        content = (data.get('content') or '').strip()
        if not content:
            return None, '评论不能为空'
        parent_id = _parse_int(data.get('parent_id'))
        row = DocShareComment(
            post_id=int(post_id),
            user_id=int(uid),
            parent_id=parent_id,
            content=content[:4000],
        )
        db.add(row)
        db.commit()
        db.refresh(row)
        authors = _user_map(db, [uid])
        d = row.to_dict()
        u = authors.get(int(uid)) or {}
        d['user_name'] = u.get('real_name') or u.get('username') or ''
        return d, ''

    @staticmethod
    def delete_comment(db, comment_id, user_info):
        uid = (user_info or {}).get('user_id')
        row = db.query(DocShareComment).filter(
            DocShareComment.id == int(comment_id), DocShareComment.is_delete == 0
        ).first()
        if not row:
            return None, '评论不存在'
        if int(row.user_id) != int(uid or 0) and not _has_code(user_info, 'doc_share:post:moderate'):
            return None, '无权删除该评论'
        row.is_delete = 1
        db.commit()
        return {'id': int(comment_id)}, ''

    @staticmethod
    def toggle_like(db, post_id, user_info):
        uid = (user_info or {}).get('user_id')
        if not uid:
            return None, '未登录'
        post = db.query(DocSharePost).filter(
            DocSharePost.id == int(post_id), DocSharePost.is_delete == 0
        ).first()
        if not post or post.status != 'published':
            return None, '文档不存在或未发布'
        row = db.query(DocShareLike).filter(
            DocShareLike.post_id == int(post_id),
            DocShareLike.user_id == int(uid),
        ).first()
        liked = False
        if row and row.is_delete == 0:
            row.is_delete = 1
            post.like_count = max((post.like_count or 0) - 1, 0)
            liked = False
        elif row:
            row.is_delete = 0
            post.like_count = (post.like_count or 0) + 1
            liked = True
        else:
            db.add(DocShareLike(post_id=int(post_id), user_id=int(uid)))
            post.like_count = (post.like_count or 0) + 1
            liked = True
        db.commit()
        return {'liked': liked, 'like_count': post.like_count}, ''

    @staticmethod
    def toggle_favorite(db, post_id, user_info):
        uid = (user_info or {}).get('user_id')
        if not uid:
            return None, '未登录'
        post = db.query(DocSharePost).filter(
            DocSharePost.id == int(post_id), DocSharePost.is_delete == 0
        ).first()
        if not post or post.status != 'published':
            return None, '文档不存在或未发布'
        row = db.query(DocShareFavorite).filter(
            DocShareFavorite.post_id == int(post_id),
            DocShareFavorite.user_id == int(uid),
        ).first()
        favorited = False
        if row and row.is_delete == 0:
            row.is_delete = 1
            favorited = False
        elif row:
            row.is_delete = 0
            favorited = True
        else:
            db.add(DocShareFavorite(post_id=int(post_id), user_id=int(uid)))
            favorited = True
        db.commit()
        return {'favorited': favorited}, ''
