-- Project unit-test codegen records (idempotent).

BEGIN;

CREATE TABLE IF NOT EXISTS public.project_unit_test_record (
    id BIGSERIAL PRIMARY KEY,
    project_id BIGINT NOT NULL,
    git_repo_id BIGINT,
    repo_url VARCHAR(512) NOT NULL,
    branch VARCHAR(128) NOT NULL,
    commit_sha VARCHAR(64),
    framework VARCHAR(32) NOT NULL DEFAULT 'pytest',
    status SMALLINT NOT NULL DEFAULT 0,
    selected_paths JSONB NOT NULL DEFAULT '[]'::jsonb,
    summary TEXT,
    artifact_meta JSONB NOT NULL DEFAULT '{}'::jsonb,
    error_message TEXT,
    created_by BIGINT,
    is_delete INTEGER NOT NULL DEFAULT 0,
    created_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_time TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);

COMMENT ON TABLE public.project_unit_test_record IS '项目代码转单元测试生成记录';
COMMENT ON COLUMN public.project_unit_test_record.commit_sha IS '目标提交 SHA，按该提交变更生成单测';
COMMENT ON COLUMN public.project_unit_test_record.framework IS 'pytest / junit5 / jest';
COMMENT ON COLUMN public.project_unit_test_record.status IS '0待生成 1生成中 2成功 3失败';
COMMENT ON COLUMN public.project_unit_test_record.selected_paths IS '参与生成的源文件相对路径列表';
COMMENT ON COLUMN public.project_unit_test_record.artifact_meta IS '进度与产物文件元数据';

ALTER TABLE public.project_unit_test_record
    ADD COLUMN IF NOT EXISTS commit_sha VARCHAR(64);

CREATE INDEX IF NOT EXISTS idx_project_unit_test_record_project
ON public.project_unit_test_record(project_id, created_time DESC)
WHERE is_delete = 0;

COMMIT;
