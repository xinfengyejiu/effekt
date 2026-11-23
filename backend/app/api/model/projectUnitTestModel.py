# encoding: UTF-8
from sqlalchemy import BigInteger, Column, Integer, SmallInteger, String, Text, TIMESTAMP, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.declarative import declarative_base

from common.sqlSession import to_dict

Base = declarative_base()
Base.to_dict = to_dict


class ProjectUnitTestRecord(Base):
    __tablename__ = 'project_unit_test_record'

    id = Column(BigInteger, primary_key=True, autoincrement=True, comment='id')
    project_id = Column(BigInteger, nullable=False, comment='项目id')
    git_repo_id = Column(BigInteger, comment='project_git_repo.id')
    repo_url = Column(String(512), nullable=False, comment='Git仓库地址')
    branch = Column(String(128), nullable=False, comment='Git分支')
    commit_sha = Column(String(64), comment='目标提交 SHA（按提交增量生成）')
    framework = Column(String(32), nullable=False, default='pytest', comment='pytest/junit5/jest')
    status = Column(SmallInteger, default=0, comment='0待生成 1生成中 2成功 3失败')
    selected_paths = Column(JSONB, server_default=text("'[]'::jsonb"), comment='源文件相对路径')
    summary = Column(Text, comment='语言检测与统计摘要')
    artifact_meta = Column(JSONB, server_default=text("'{}'::jsonb"), comment='进度与产物元数据')
    error_message = Column(Text, comment='错误信息')
    created_by = Column(BigInteger, comment='创建人')
    is_delete = Column(Integer, default=0, comment='0未删除 1已删除')
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), nullable=True)
    updated_time = Column(
        TIMESTAMP,
        server_default=text('CURRENT_TIMESTAMP'),
        server_onupdate=text('CURRENT_TIMESTAMP'),
        nullable=True,
    )
