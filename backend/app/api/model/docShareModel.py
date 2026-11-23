# encoding: UTF-8
"""文档分享（组内博客）ORM 模型。"""
from sqlalchemy import BigInteger, Column, Integer, SmallInteger, String, TIMESTAMP, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.declarative import declarative_base

from common.sqlSession import to_dict

Base = declarative_base()
Base.to_dict = to_dict


class DocShareCategory(Base):
    __tablename__ = 'doc_share_category'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='id')
    name = Column(String(64), nullable=False, comment='分类名')
    code = Column(String(64), nullable=False, comment='分类编码')
    sort = Column(Integer, nullable=False, default=0, comment='排序')
    status = Column(SmallInteger, nullable=False, default=1, comment='1启用0禁用')
    created_by = Column(BigInteger, comment='创建人')
    is_delete = Column(Integer, nullable=False, default=0, comment='软删')
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), comment='创建时间')
    updated_time = Column(
        TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'),
        server_onupdate=text('CURRENT_TIMESTAMP'), comment='更新时间'
    )


class DocSharePost(Base):
    __tablename__ = 'doc_share_post'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='id')
    title = Column(String(256), nullable=False, comment='标题')
    summary = Column(String(512), comment='摘要')
    cover_url = Column(String(512), comment='封面')
    content_md = Column(Text, nullable=False, default='', comment='Markdown正文')
    category_id = Column(BigInteger, comment='分类id')
    tags = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"), comment='标签')
    status = Column(String(32), nullable=False, default='draft', comment='draft/published/archived')
    is_pinned = Column(SmallInteger, nullable=False, default=0, comment='置顶')
    is_featured = Column(SmallInteger, nullable=False, default=0, comment='精华')
    author_id = Column(BigInteger, nullable=False, comment='作者')
    published_at = Column(TIMESTAMP, comment='发布时间')
    view_count = Column(Integer, nullable=False, default=0, comment='浏览数')
    like_count = Column(Integer, nullable=False, default=0, comment='点赞数')
    share_enabled = Column(SmallInteger, nullable=False, default=0, comment='是否开启外链')
    share_token = Column(String(64), comment='外链token')
    share_expire_at = Column(TIMESTAMP, comment='外链过期时间')
    created_by = Column(BigInteger, comment='创建人')
    is_delete = Column(Integer, nullable=False, default=0, comment='软删')
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), comment='创建时间')
    updated_time = Column(
        TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'),
        server_onupdate=text('CURRENT_TIMESTAMP'), comment='更新时间'
    )


class DocShareComment(Base):
    __tablename__ = 'doc_share_comment'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='id')
    post_id = Column(BigInteger, nullable=False, comment='文档id')
    user_id = Column(BigInteger, nullable=False, comment='评论人')
    parent_id = Column(BigInteger, comment='父评论')
    content = Column(Text, nullable=False, comment='内容')
    is_delete = Column(Integer, nullable=False, default=0, comment='软删')
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), comment='创建时间')
    updated_time = Column(
        TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'),
        server_onupdate=text('CURRENT_TIMESTAMP'), comment='更新时间'
    )


class DocShareLike(Base):
    __tablename__ = 'doc_share_like'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='id')
    post_id = Column(BigInteger, nullable=False, comment='文档id')
    user_id = Column(BigInteger, nullable=False, comment='用户id')
    is_delete = Column(Integer, nullable=False, default=0, comment='软删')
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), comment='创建时间')


class DocShareFavorite(Base):
    __tablename__ = 'doc_share_favorite'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='id')
    post_id = Column(BigInteger, nullable=False, comment='文档id')
    user_id = Column(BigInteger, nullable=False, comment='用户id')
    is_delete = Column(Integer, nullable=False, default=0, comment='软删')
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), comment='创建时间')
