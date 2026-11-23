-- Skill 文件夹包：保留上传相对路径
ALTER TABLE test_skill ADD COLUMN IF NOT EXISTS package_rel_path VARCHAR(512);
COMMENT ON COLUMN test_skill.package_rel_path IS 'Skill 包相对路径（文件夹/zip 上传时保留的目录层级）';

CREATE INDEX IF NOT EXISTS idx_test_skill_package_rel_path
ON test_skill(project_id, package_rel_path)
WHERE is_delete = 0;
