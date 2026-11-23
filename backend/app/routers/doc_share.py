# encoding: UTF-8
"""文档分享路由。"""
from fastapi import APIRouter, Depends, File, Request, UploadFile
from sqlalchemy.orm import Session

from app.api.controller.docShareController import DocShareController
from app.core.database import get_db
from app.core.response import api_failure, api_success
from app.core.security import require_permission

router = APIRouter(tags=['doc_share'])


def _result(action):
    result = action()
    if isinstance(result, tuple):
        data, err_msg = result
        if err_msg:
            return api_failure(40009, msg=err_msg)
        return api_success(data=data)
    return api_success(data=result)


# ── 公开接口（无鉴权）──────────────────────────────────

@router.get('/public/doc-share/{token}')
async def public_post(token: str, db: Session = Depends(get_db)):
    return _result(lambda: DocShareController.get_public_post(db, token))


# ── 分类 ────────────────────────────────────────────────

@router.get('/doc-share/categories')
async def category_list(request: Request, db: Session = Depends(get_db),
                        user=Depends(require_permission('doc_share:post:list'))):
    include_disabled = str(request.query_params.get('include_disabled') or '') in ('1', 'true', 'True')
    return api_success(data=DocShareController.list_categories(db, include_disabled=include_disabled))


@router.post('/doc-share/categories')
async def category_create(request: Request, db: Session = Depends(get_db),
                          user=Depends(require_permission('doc_share:category:manage'))):
    body = await request.json()
    return _result(lambda: DocShareController.create_category(db, body, user.get('user_id')))


@router.put('/doc-share/categories/{category_id}')
async def category_update(category_id: int, request: Request, db: Session = Depends(get_db),
                          user=Depends(require_permission('doc_share:category:manage'))):
    body = await request.json()
    return _result(lambda: DocShareController.update_category(db, category_id, body))


@router.delete('/doc-share/categories/{category_id}')
async def category_delete(category_id: int, db: Session = Depends(get_db),
                          user=Depends(require_permission('doc_share:category:manage'))):
    return _result(lambda: DocShareController.delete_category(db, category_id))


# ── 文章 ────────────────────────────────────────────────

@router.get('/doc-share/posts')
async def post_feed(request: Request, db: Session = Depends(get_db),
                    user=Depends(require_permission('doc_share:post:list'))):
    return api_success(data=DocShareController.list_feed(db, dict(request.query_params), user))


@router.get('/doc-share/posts/mine')
async def post_mine(request: Request, db: Session = Depends(get_db),
                    user=Depends(require_permission('doc_share:post:list'))):
    return _result(lambda: DocShareController.list_mine(db, dict(request.query_params), user))


@router.get('/doc-share/posts/favorites')
async def post_favorites(request: Request, db: Session = Depends(get_db),
                         user=Depends(require_permission('doc_share:post:list'))):
    return _result(lambda: DocShareController.list_favorites(db, dict(request.query_params), user))


@router.get('/doc-share/posts/{post_id}')
async def post_detail(post_id: int, request: Request, db: Session = Depends(get_db),
                      user=Depends(require_permission('doc_share:post:list'))):
    inc_view = str(request.query_params.get('inc_view') or '1') not in ('0', 'false', 'False')
    return _result(lambda: DocShareController.get_post(db, post_id, user, inc_view=inc_view))


@router.post('/doc-share/posts')
async def post_create(request: Request, db: Session = Depends(get_db),
                      user=Depends(require_permission('doc_share:post:manage'))):
    body = await request.json()
    return _result(lambda: DocShareController.create_post(db, body, user))


@router.put('/doc-share/posts/{post_id}')
async def post_update(post_id: int, request: Request, db: Session = Depends(get_db),
                      user=Depends(require_permission('doc_share:post:manage'))):
    body = await request.json()
    return _result(lambda: DocShareController.update_post(db, post_id, body, user))


@router.post('/doc-share/posts/{post_id}/publish')
async def post_publish(post_id: int, db: Session = Depends(get_db),
                       user=Depends(require_permission('doc_share:post:manage'))):
    return _result(lambda: DocShareController.publish_post(db, post_id, user))


@router.post('/doc-share/posts/{post_id}/archive')
async def post_archive(post_id: int, db: Session = Depends(get_db),
                       user=Depends(require_permission('doc_share:post:manage'))):
    return _result(lambda: DocShareController.archive_post(db, post_id, user))


@router.delete('/doc-share/posts/{post_id}')
async def post_delete(post_id: int, db: Session = Depends(get_db),
                      user=Depends(require_permission('doc_share:post:manage'))):
    return _result(lambda: DocShareController.delete_post(db, post_id, user))


@router.post('/doc-share/posts/{post_id}/pin')
async def post_pin(post_id: int, request: Request, db: Session = Depends(get_db),
                   user=Depends(require_permission('doc_share:post:moderate'))):
    body = await request.json()
    pinned = bool(body.get('pinned', True))
    return _result(lambda: DocShareController.set_pin(db, post_id, pinned, user))


@router.post('/doc-share/posts/{post_id}/feature')
async def post_feature(post_id: int, request: Request, db: Session = Depends(get_db),
                       user=Depends(require_permission('doc_share:post:moderate'))):
    body = await request.json()
    featured = bool(body.get('featured', True))
    return _result(lambda: DocShareController.set_featured(db, post_id, featured, user))


@router.post('/doc-share/posts/{post_id}/share')
async def post_share(post_id: int, request: Request, db: Session = Depends(get_db),
                     user=Depends(require_permission('doc_share:post:manage'))):
    try:
        body = await request.json()
    except Exception:
        body = {}
    return _result(lambda: DocShareController.enable_share(db, post_id, body, user))


@router.post('/doc-share/posts/{post_id}/share/disable')
async def post_share_disable(post_id: int, db: Session = Depends(get_db),
                             user=Depends(require_permission('doc_share:post:manage'))):
    return _result(lambda: DocShareController.disable_share(db, post_id, user))


@router.post('/doc-share/upload')
async def upload_image(file: UploadFile = File(...),
                       user=Depends(require_permission('doc_share:post:manage'))):
    contents = await file.read()
    return _result(lambda: DocShareController.upload_image(contents, file.filename, user))


@router.post('/doc-share/import-md')
async def import_md(request: Request, db: Session = Depends(get_db),
                    user=Depends(require_permission('doc_share:post:manage'))):
    body = await request.json()
    return _result(lambda: DocShareController.import_markdown(db, body, user))


# ── 互动 ────────────────────────────────────────────────

@router.get('/doc-share/posts/{post_id}/comments')
async def comment_list(post_id: int, db: Session = Depends(get_db),
                       user=Depends(require_permission('doc_share:post:list'))):
    return api_success(data=DocShareController.list_comments(db, post_id))


@router.post('/doc-share/posts/{post_id}/comments')
async def comment_add(post_id: int, request: Request, db: Session = Depends(get_db),
                      user=Depends(require_permission('doc_share:post:list'))):
    body = await request.json()
    return _result(lambda: DocShareController.add_comment(db, post_id, body, user))


@router.delete('/doc-share/comments/{comment_id}')
async def comment_delete(comment_id: int, db: Session = Depends(get_db),
                         user=Depends(require_permission('doc_share:post:list'))):
    return _result(lambda: DocShareController.delete_comment(db, comment_id, user))


@router.post('/doc-share/posts/{post_id}/like')
async def post_like(post_id: int, db: Session = Depends(get_db),
                    user=Depends(require_permission('doc_share:post:list'))):
    return _result(lambda: DocShareController.toggle_like(db, post_id, user))


@router.post('/doc-share/posts/{post_id}/favorite')
async def post_favorite(post_id: int, db: Session = Depends(get_db),
                        user=Depends(require_permission('doc_share:post:list'))):
    return _result(lambda: DocShareController.toggle_favorite(db, post_id, user))
