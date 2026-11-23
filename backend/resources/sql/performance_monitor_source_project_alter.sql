-- 性能测试监控源：绑定项目，支持 server_agent / redis
-- 兼容低版本 PG：逐列添加
DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'performance_monitor_source' AND column_name = 'project_id'
    ) THEN
        ALTER TABLE performance_monitor_source ADD COLUMN project_id BIGINT;
    END IF;
    IF NOT EXISTS (
        SELECT 1 FROM information_schema.columns
        WHERE table_name = 'performance_monitor_source' AND column_name = 'product_id'
    ) THEN
        ALTER TABLE performance_monitor_source ADD COLUMN product_id BIGINT;
    END IF;
END $$;

UPDATE performance_monitor_source SET project_id = 0 WHERE project_id IS NULL;

ALTER TABLE performance_monitor_source
    ALTER COLUMN project_id SET NOT NULL;

CREATE INDEX IF NOT EXISTS idx_performance_monitor_source_project_type
    ON performance_monitor_source (project_id, source_type, enabled)
    WHERE is_delete = 0;

COMMENT ON COLUMN performance_monitor_source.project_id IS '项目ID';
COMMENT ON COLUMN performance_monitor_source.product_id IS '产品ID';
COMMENT ON COLUMN performance_monitor_source.source_type IS '监控源类型：server_agent/redis';
