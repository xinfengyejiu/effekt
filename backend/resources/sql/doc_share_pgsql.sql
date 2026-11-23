-- 文档分享（组内博客）表结构（PostgreSQL，幂等）

BEGIN;

CREATE TABLE IF NOT EXISTS public.doc_share_category (
    id BIGSERIAL PRIMARY KEY,
    name VARCHAR(64) NOT NULL,
    code VARCHAR(64) NOT NULL,
    sort INT NOT NULL DEFAULT 0,
    status SMALLINT NOT NULL DEFAULT 1,
    created_by BIGINT,
    is_delete INT NOT NULL DEFAULT 0,
    created_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_doc_share_category_code UNIQUE (code)
);

CREATE TABLE IF NOT EXISTS public.doc_share_post (
    id BIGSERIAL PRIMARY KEY,
    title VARCHAR(256) NOT NULL,
    summary VARCHAR(512),
    cover_url VARCHAR(512),
    content_md TEXT NOT NULL DEFAULT '',
    category_id BIGINT,
    tags JSONB NOT NULL DEFAULT '[]'::jsonb,
    status VARCHAR(32) NOT NULL DEFAULT 'draft',
    is_pinned SMALLINT NOT NULL DEFAULT 0,
    is_featured SMALLINT NOT NULL DEFAULT 0,
    author_id BIGINT NOT NULL,
    published_at TIMESTAMP,
    view_count INT NOT NULL DEFAULT 0,
    like_count INT NOT NULL DEFAULT 0,
    share_enabled SMALLINT NOT NULL DEFAULT 0,
    share_token VARCHAR(64),
    share_expire_at TIMESTAMP,
    created_by BIGINT,
    is_delete INT NOT NULL DEFAULT 0,
    created_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_doc_share_post_share_token UNIQUE (share_token)
);

CREATE INDEX IF NOT EXISTS idx_doc_share_post_status_pub
    ON public.doc_share_post(status, published_at DESC NULLS LAST);
CREATE INDEX IF NOT EXISTS idx_doc_share_post_author
    ON public.doc_share_post(author_id, is_delete);
CREATE INDEX IF NOT EXISTS idx_doc_share_post_category
    ON public.doc_share_post(category_id, is_delete);

CREATE TABLE IF NOT EXISTS public.doc_share_comment (
    id BIGSERIAL PRIMARY KEY,
    post_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    parent_id BIGINT,
    content TEXT NOT NULL,
    is_delete INT NOT NULL DEFAULT 0,
    created_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_doc_share_comment_post
    ON public.doc_share_comment(post_id, is_delete, created_time);

CREATE TABLE IF NOT EXISTS public.doc_share_like (
    id BIGSERIAL PRIMARY KEY,
    post_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    is_delete INT NOT NULL DEFAULT 0,
    created_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_doc_share_like_post_user UNIQUE (post_id, user_id)
);

CREATE TABLE IF NOT EXISTS public.doc_share_favorite (
    id BIGSERIAL PRIMARY KEY,
    post_id BIGINT NOT NULL,
    user_id BIGINT NOT NULL,
    is_delete INT NOT NULL DEFAULT 0,
    created_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT uk_doc_share_favorite_post_user UNIQUE (post_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_doc_share_favorite_user
    ON public.doc_share_favorite(user_id, is_delete);

-- 默认分类
INSERT INTO public.doc_share_category (name, code, sort, status, is_delete)
SELECT item.name, item.code, item.sort, 1, 0
FROM (VALUES
    ('功能演示', 'demo', 1),
    ('技术分享', 'tech', 2),
    ('组内公告', 'notice', 3)
) AS item(name, code, sort)
WHERE NOT EXISTS (
    SELECT 1 FROM public.doc_share_category c WHERE c.code = item.code AND c.is_delete = 0
);

COMMIT;
