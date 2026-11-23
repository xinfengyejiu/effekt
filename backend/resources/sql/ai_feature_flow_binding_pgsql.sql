-- 功能入口 ↔ 工作流绑定
CREATE TABLE IF NOT EXISTS public.ai_feature_flow_binding (
    id BIGSERIAL PRIMARY KEY,
    product_id BIGINT,
    project_id BIGINT NOT NULL,
    feature_key VARCHAR(128) NOT NULL,
    flow_id BIGINT NOT NULL,
    enabled SMALLINT NOT NULL DEFAULT 1,
    default_mode VARCHAR(32) NOT NULL DEFAULT 'legacy',
    meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_by BIGINT,
    is_delete INTEGER NOT NULL DEFAULT 0,
    created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS uk_ai_feature_flow_binding_active
    ON public.ai_feature_flow_binding (project_id, feature_key)
    WHERE is_delete = 0;

COMMENT ON TABLE public.ai_feature_flow_binding IS '业务功能与工作流绑定';
COMMENT ON COLUMN public.ai_feature_flow_binding.feature_key IS '功能键，如 case.ai_generate';
COMMENT ON COLUMN public.ai_feature_flow_binding.default_mode IS 'legacy|workflow';

-- 流程版本快照（治理）
CREATE TABLE IF NOT EXISTS public.ai_skill_flow_version (
    id BIGSERIAL PRIMARY KEY,
    flow_id BIGINT NOT NULL,
    version INTEGER NOT NULL DEFAULT 1,
    name VARCHAR(128),
    flow_definition JSONB NOT NULL DEFAULT '{}'::jsonb,
    input_schema JSONB NOT NULL DEFAULT '{}'::jsonb,
    output_schema JSONB NOT NULL DEFAULT '{}'::jsonb,
    change_note TEXT,
    created_by BIGINT,
    created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_ai_skill_flow_version_flow
    ON public.ai_skill_flow_version (flow_id, version DESC);
