-- AI 工作台：会话与消息
CREATE TABLE IF NOT EXISTS public.ai_workbench_session (
    id BIGSERIAL PRIMARY KEY,
    user_id BIGINT NOT NULL,
    title VARCHAR(256) NOT NULL DEFAULT '新对话',
    chat_model VARCHAR(128),
    image_model VARCHAR(128),
    is_delete INTEGER NOT NULL DEFAULT 0,
    created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_ai_workbench_session_user
    ON public.ai_workbench_session (user_id, is_delete, updated_time DESC);

CREATE TABLE IF NOT EXISTS public.ai_workbench_message (
    id BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL,
    role VARCHAR(32) NOT NULL,
    content_type VARCHAR(32) NOT NULL DEFAULT 'text',
    content JSONB NOT NULL DEFAULT '{}'::jsonb,
    model VARCHAR(128),
    tool_name VARCHAR(64),
    tool_trace JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_delete INTEGER NOT NULL DEFAULT 0,
    created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_ai_workbench_message_session
    ON public.ai_workbench_message (session_id, is_delete, id);

-- 个人中心：默认生图模型
ALTER TABLE public.user_ai_preference
    ADD COLUMN IF NOT EXISTS image_model VARCHAR(128) DEFAULT '';

COMMENT ON TABLE public.ai_workbench_session IS 'AI 工作台会话';
COMMENT ON TABLE public.ai_workbench_message IS 'AI 工作台消息';
