-- UI 自动化录制：会话 / 步骤 / 资产
CREATE TABLE IF NOT EXISTS ui_record_session (
    id BIGSERIAL PRIMARY KEY,
    project_id BIGINT NOT NULL,
    case_id BIGINT NOT NULL,
    base_url VARCHAR(1024) NOT NULL,
    status VARCHAR(32) NOT NULL DEFAULT 'open',
    model VARCHAR(128),
    prompt TEXT,
    ws_token VARCHAR(64),
    meta JSONB DEFAULT '{}'::jsonb,
    created_by BIGINT,
    is_delete INTEGER NOT NULL DEFAULT 0,
    created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_ui_record_session_project_case
    ON ui_record_session (project_id, case_id)
    WHERE is_delete = 0;

CREATE TABLE IF NOT EXISTS ui_record_step (
    id BIGSERIAL PRIMARY KEY,
    session_id BIGINT NOT NULL,
    seq INTEGER NOT NULL DEFAULT 0,
    action VARCHAR(64) NOT NULL,
    selectors JSONB DEFAULT '[]'::jsonb,
    input_value TEXT,
    assert_expr TEXT,
    screenshot_b64 TEXT,
    source VARCHAR(32) NOT NULL DEFAULT 'record',
    raw_event JSONB DEFAULT '{}'::jsonb,
    is_delete INTEGER NOT NULL DEFAULT 0,
    created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_ui_record_step_session_seq
    ON ui_record_step (session_id, seq)
    WHERE is_delete = 0;

CREATE TABLE IF NOT EXISTS ui_auto_asset (
    id BIGSERIAL PRIMARY KEY,
    project_id BIGINT NOT NULL,
    case_id BIGINT NOT NULL,
    engine VARCHAR(32) NOT NULL DEFAULT 'playwright',
    steps_json JSONB DEFAULT '[]'::jsonb,
    script_path VARCHAR(1024),
    version INTEGER NOT NULL DEFAULT 1,
    status VARCHAR(32) NOT NULL DEFAULT 'active',
    model VARCHAR(128),
    session_id BIGINT,
    created_by BIGINT,
    is_delete INTEGER NOT NULL DEFAULT 0,
    created_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_ui_auto_asset_case
    ON ui_auto_asset (case_id, status)
    WHERE is_delete = 0;
