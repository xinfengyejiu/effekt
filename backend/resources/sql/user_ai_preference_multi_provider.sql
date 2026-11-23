-- 个人中心：支持同一用户多套供应商配置
BEGIN;

ALTER TABLE public.user_ai_preference
    ADD COLUMN IF NOT EXISTS name VARCHAR(128) NOT NULL DEFAULT '默认配置';

ALTER TABLE public.user_ai_preference
    ADD COLUMN IF NOT EXISTS is_active SMALLINT NOT NULL DEFAULT 0;

ALTER TABLE public.user_ai_preference
    ADD COLUMN IF NOT EXISTS image_model VARCHAR(128) DEFAULT '';

-- 历史单行数据：标为当前启用
UPDATE public.user_ai_preference
SET is_active = 1,
    name = CASE WHEN COALESCE(name, '') IN ('', '默认配置') THEN '默认配置' ELSE name END
WHERE is_delete = 0
  AND id IN (
      SELECT DISTINCT ON (user_id) id
      FROM public.user_ai_preference
      WHERE is_delete = 0
      ORDER BY user_id, updated_time DESC NULLS LAST, id DESC
  );

DROP INDEX IF EXISTS uk_user_ai_preference_user;

CREATE UNIQUE INDEX IF NOT EXISTS uk_user_ai_preference_user_name
ON public.user_ai_preference(user_id, name)
WHERE is_delete = 0;

CREATE INDEX IF NOT EXISTS idx_user_ai_preference_user_active
ON public.user_ai_preference(user_id, is_active)
WHERE is_delete = 0;

COMMENT ON COLUMN public.user_ai_preference.name IS '配置显示名，用户内唯一';
COMMENT ON COLUMN public.user_ai_preference.is_active IS '1=当前启用的对话/生图配置';

COMMIT;
