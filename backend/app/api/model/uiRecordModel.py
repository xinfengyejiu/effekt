# encoding: UTF-8
from sqlalchemy import BigInteger, Column, Integer, String, TIMESTAMP, Text, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.declarative import declarative_base

from common.sqlSession import to_dict

Base = declarative_base()
Base.to_dict = to_dict


class UiRecordSession(Base):
    __tablename__ = 'ui_record_session'
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, nullable=False)
    case_id = Column(BigInteger, nullable=False)
    base_url = Column(String(1024), nullable=False)
    status = Column(String(32), nullable=False, default='open')
    model = Column(String(128))
    prompt = Column(Text)
    ws_token = Column(String(64))
    meta = Column(JSONB, server_default=text("'{}'::jsonb"))
    created_by = Column(BigInteger)
    is_delete = Column(Integer, default=0)
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'))
    updated_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), server_onupdate=text('CURRENT_TIMESTAMP'))


class UiRecordStep(Base):
    __tablename__ = 'ui_record_step'
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(BigInteger, nullable=False)
    seq = Column(Integer, nullable=False, default=0)
    action = Column(String(64), nullable=False)
    selectors = Column(JSONB, server_default=text("'[]'::jsonb"))
    input_value = Column(Text)
    assert_expr = Column(Text)
    screenshot_b64 = Column(Text)
    source = Column(String(32), nullable=False, default='record')
    raw_event = Column(JSONB, server_default=text("'{}'::jsonb"))
    is_delete = Column(Integer, default=0)
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'))
    updated_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), server_onupdate=text('CURRENT_TIMESTAMP'))


class UiAutoAsset(Base):
    __tablename__ = 'ui_auto_asset'
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    project_id = Column(BigInteger, nullable=False)
    case_id = Column(BigInteger, nullable=False)
    engine = Column(String(32), nullable=False, default='playwright')
    steps_json = Column(JSONB, server_default=text("'[]'::jsonb"))
    script_path = Column(String(1024))
    version = Column(Integer, nullable=False, default=1)
    status = Column(String(32), nullable=False, default='active')
    model = Column(String(128))
    session_id = Column(BigInteger)
    created_by = Column(BigInteger)
    is_delete = Column(Integer, default=0)
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'))
    updated_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), server_onupdate=text('CURRENT_TIMESTAMP'))
