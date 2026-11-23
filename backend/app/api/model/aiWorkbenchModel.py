# encoding: UTF-8
from sqlalchemy import BigInteger, Column, Integer, String, TIMESTAMP, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.declarative import declarative_base

from common.sqlSession import to_dict

Base = declarative_base()
Base.to_dict = to_dict


class AiWorkbenchSession(Base):
    __tablename__ = 'ai_workbench_session'
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    user_id = Column(BigInteger, nullable=False)
    title = Column(String(256), nullable=False, default='新对话')
    chat_model = Column(String(128))
    image_model = Column(String(128))
    is_delete = Column(Integer, nullable=False, default=0)
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'))
    updated_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), server_onupdate=text('CURRENT_TIMESTAMP'))


class AiWorkbenchMessage(Base):
    __tablename__ = 'ai_workbench_message'
    id = Column(BigInteger, primary_key=True, autoincrement=True)
    session_id = Column(BigInteger, nullable=False)
    role = Column(String(32), nullable=False)
    content_type = Column(String(32), nullable=False, default='text')
    content = Column(JSONB, nullable=False, server_default=text("'{}'::jsonb"))
    model = Column(String(128))
    tool_name = Column(String(64))
    tool_trace = Column(JSONB, nullable=False, server_default=text("'[]'::jsonb"))
    is_delete = Column(Integer, nullable=False, default=0)
    created_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'))
    updated_time = Column(TIMESTAMP, server_default=text('CURRENT_TIMESTAMP'), server_onupdate=text('CURRENT_TIMESTAMP'))
