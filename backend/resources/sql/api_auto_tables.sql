-- 接口自动化工作室：会话 / 文档接口缓存 / 步骤 / 资产
CREATE TABLE IF NOT EXISTS api_auto_session (
    id BIGSERIAL PRIMARY KEY,
    project_id BIGINT NOT NULL,
    case_id BIGINT NOT NULL,
    source_type VARCHAR(32) NOT NULL DEFAULT 'openapi',
    source_ref VARCHAR(2048),
    base_url VARCHAR(1024) NOT NULL DEFAULT '',
    auth_config JSONB DEFAULT '{}'::jsonb,
    fetch_auth JSONB DEFAULT '{}'::jsonb,
    model VARCHAR(128),
    prompt TEXT,
    status VARCHAR(32) NOT NULL DEFAULT 'open',
    meta JSONB DEFAULT '{}'::jsonb,
    created_by BIGINT,
    is_delete INTEGER NOT NULL DEFAULT 0,
    created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_api_auto_session_project_case
    ON api_auto_session (project_id, case_id)
    WHERE is_delete = 0;

CREATE TABLE IF NOT EXISTS api_auto_operation (
    id BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL,
    name VARCHAR(512),
    method VARCHAR(16) NOT NULL,
    path VARCHAR(1024) NOT NULL,
    tag VARCHAR(256),
    description TEXT,
    headers_schema JSONB DEFAULT '[]'::jsonb,
    query_schema JSONB DEFAULT '[]'::jsonb,
    body_schema JSONB DEFAULT '{}'::jsonb,
    response_schema JSONB DEFAULT '{}'::jsonb,
    raw_schema JSONB DEFAULT '{}'::jsonb,
    is_delete INTEGER NOT NULL DEFAULT 0,
    created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_api_auto_operation_session
    ON api_auto_operation (session_id)
    WHERE is_delete = 0;

CREATE TABLE IF NOT EXISTS api_auto_step (
    id BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL,
    seq INTEGER NOT NULL DEFAULT 0,
    name VARCHAR(512),
    method VARCHAR(16) NOT NULL,
    path VARCHAR(1024) NOT NULL,
    headers JSONB DEFAULT '{}'::jsonb,
    query JSONB DEFAULT '{}'::jsonb,
    body JSONB,
    body_type VARCHAR(32) DEFAULT 'json',
    extracts JSONB DEFAULT '[]'::jsonb,
    asserts JSONB DEFAULT '[]'::jsonb,
    source VARCHAR(32) NOT NULL DEFAULT 'doc',
    operation_id BIGINT,
    debug_result JSONB DEFAULT '{}'::jsonb,
    is_delete INTEGER NOT NULL DEFAULT 0,
    created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_api_auto_step_session_seq
    ON api_auto_step (session_id, seq)
    WHERE is_delete = 0;

CREATE TABLE IF NOT EXISTS api_auto_asset (
    id BIGSERIAL PRIMARY KEY,
    project_id BIGINT NOT NULL,
    case_id BIGINT NOT NULL,
    engine VARCHAR(32) NOT NULL DEFAULT 'pytest',
    steps_json JSONB DEFAULT '[]'::jsonb,
    script_path VARCHAR(1024),
    version INTEGER NOT NULL DEFAULT 1,
    source_type VARCHAR(32),
    source_ref VARCHAR(2048),
    base_url VARCHAR(1024),
    status VARCHAR(32) NOT NULL DEFAULT 'active',
    model VARCHAR(128),
    session_id BIGINT,
    created_by BIGINT,
    is_delete INTEGER NOT NULL DEFAULT 0,
    created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_api_auto_asset_case
    ON api_auto_asset (case_id, status)
    WHERE is_delete = 0;
