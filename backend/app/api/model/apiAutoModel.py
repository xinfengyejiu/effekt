# encoding: UTF-8
from sqlalchemy import BigInteger, Column, Integer, String, TIMESTAMP, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.declarative import declarative_base

from common.sqlSession import to_dict

Base = declarative_base()
Base.to_dict = to_dict


class ApiAutoSession(Base):
    __tablename__ = 'api_auto_session'
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, nullable=False)
    case_id = Column(BigInteger, nullable=False)
    source_type = Column(String(32), nullable=False, default='openapi')
    source_ref = Column(String(2048))
    base_url = Column(String(1024), nullable=False, default='')
    auth_config = Column(JSONB, server_default=text("'{}'::jsonb"))
    fetch_auth = Column(JSONB, server_default=text("'{}'::jsonb"))
    model = Column(String(128))
    prompt = Column(Text)
    status = Column(String(32), nullable=False, default='open')
    meta = Column(JSONB, server_default=text("'{}'::jsonb"))
    created_by = Column(BigInteger)
    is_delete = Column(Integer, default=0)
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'))
    updated_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), server_onupdate=text('CURRENT_TIMESTAMP'))


class ApiAutoOperation(Base):
    __tablename__ = 'api_auto_operation'
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(BigInteger, nullable=False)
    name = Column(String(512))
    method = Column(String(16), nullable=False)
    path = Column(String(1024), nullable=False)
    tag = Column(String(256))
    description = Column(Text)
    headers_schema = Column(JSONB, server_default=text("'[]'::jsonb"))
    query_schema = Column(JSONB, server_default=text("'[]'::jsonb"))
    body_schema = Column(JSONB, server_default=text("'{}'::jsonb"))
    response_schema = Column(JSONB, server_default=text("'{}'::jsonb"))
    raw_schema = Column(JSONB, server_default=text("'{}'::jsonb"))
    is_delete = Column(Integer, default=0)
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'))
    updated_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), server_onupdate=text('CURRENT_TIMESTAMP'))


class ApiAutoStep(Base):
    __tablename__ = 'api_auto_step'
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(BigInteger, nullable=False)
    seq = Column(Integer, nullable=False, default=0)
    name = Column(String(512))
    method = Column(String(16), nullable=False)
    path = Column(String(1024), nullable=False)
    headers = Column(JSONB, server_default=text("'{}'::jsonb"))
    query = Column(JSONB, server_default=text("'{}'::jsonb"))
    body = Column(JSONB)
    body_type = Column(String(32), default='json')
    extracts = Column(JSONB, server_default=text("'[]'::jsonb"))
    asserts = Column(JSONB, server_default=text("'[]'::jsonb"))
    source = Column(String(32), nullable=False, default='doc')
    operation_id = Column(BigInteger)
    debug_result = Column(JSONB, server_default=text("'{}'::jsonb"))
    is_delete = Column(Integer, default=0)
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'))
    updated_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), server_onupdate=text('CURRENT_TIMESTAMP'))


class ApiAutoAsset(Base):
    __tablename__ = 'api_auto_asset'
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, nullable=False)
    case_id = Column(BigInteger, nullable=False)
    engine = Column(String(32), nullable=False, default='pytest')
    steps_json = Column(JSONB, server_default=text("'[]'::jsonb"))
    script_path = Column(String(1024))
    version = Column(Integer, nullable=False, default=1)
    source_type = Column(String(32))
    source_ref = Column(String(2048))
    base_url = Column(String(1024))
    status = Column(String(32), nullable=False, default='active')
    model = Column(String(128))
    session_id = Column(BigInteger)
    created_by = Column(BigInteger)
    is_delete = Column(Integer, default=0)
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'))
    updated_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), server_onupdate=text('CURRENT_TIMESTAMP'))
