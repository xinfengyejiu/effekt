-- 文档分享权限与菜单初始化（PostgreSQL，幂等）

BEGIN;

INSERT INTO sys_permission (code, name, module, action, description, status, is_delete)
SELECT item.code, item.name, 'doc_share', item.action, item.description, 1, 0
FROM (VALUES
    ('doc_share:post:list', '查看文档分享', 'post:list', '查看分享广场与文档详情'),
    ('doc_share:post:manage', '管理本人文档', 'post:manage', '创建/编辑/发布/分享本人文档'),
    ('doc_share:post:moderate', '文档管理审核', 'post:moderate', '下架/置顶/精华他人文档'),
    ('doc_share:category:manage', '管理文档分类', 'category:manage', '分类增删改')
) AS item(code, name, action, description)
WHERE NOT EXISTS (SELECT 1 FROM sys_permission p WHERE p.code = item.code);

INSERT INTO sys_menu (parent_id, name, code, type, path, component, icon, permission_code, sort, visible, status, is_delete)
SELECT 0, '文档分享', 'doc_share', 1, '/doc-share', '', 'el-icon-notebook-2', 'doc_share:post:list', 88, 1, 1, 0
WHERE NOT EXISTS (SELECT 1 FROM sys_menu WHERE code = 'doc_share');

INSERT INTO sys_menu (parent_id, name, code, type, path, component, icon, permission_code, sort, visible, status, is_delete)
SELECT parent.id, item.name, item.code, 2, item.path, item.component, item.icon, item.permission_code, item.sort, 1, 1, 0
FROM sys_menu parent
CROSS JOIN (VALUES
    ('分享广场', 'doc_share_feed', '/doc-share/feed', 'DocShare/Feed', 'el-icon-s-grid', 'doc_share:post:list', 1),
    ('我的文档', 'doc_share_mine', '/doc-share/mine', 'DocShare/Mine', 'el-icon-document', 'doc_share:post:list', 2),
    ('写文档', 'doc_share_edit', '/doc-share/edit', 'DocShare/Editor', 'el-icon-edit', 'doc_share:post:manage', 3),
    ('分类管理', 'doc_share_categories', '/doc-share/categories', 'DocShare/CategoryManage', 'el-icon-menu', 'doc_share:category:manage', 4)
) AS item(name, code, path, component, icon, permission_code, sort)
WHERE parent.code = 'doc_share'
  AND NOT EXISTS (SELECT 1 FROM sys_menu child WHERE child.code = item.code);

INSERT INTO sys_role_permission (role_id, permission_id, is_delete, created_time)
SELECT r.id, p.id, 0, NOW()
FROM sys_role r
CROSS JOIN sys_permission p
WHERE r.status = 1
  AND r.is_delete = 0
  AND p.is_delete = 0
  AND p.code LIKE 'doc_share:%'
  AND NOT EXISTS (
      SELECT 1 FROM sys_role_permission rp
      WHERE rp.role_id = r.id
        AND rp.permission_id = p.id
        AND rp.is_delete = 0
  );

INSERT INTO sys_role_menu (role_id, menu_id, is_delete, created_time)
SELECT r.id, m.id, 0, NOW()
FROM sys_role r
CROSS JOIN sys_menu m
WHERE r.status = 1
  AND r.is_delete = 0
  AND m.is_delete = 0
  AND (m.code = 'doc_share' OR m.code LIKE 'doc_share_%')
  AND NOT EXISTS (
      SELECT 1 FROM sys_role_menu rm
      WHERE rm.role_id = r.id
        AND rm.menu_id = m.id
        AND rm.is_delete = 0
  );

COMMIT;
