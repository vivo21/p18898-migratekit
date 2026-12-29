"""旧库连接管理：每个请求新建 Session（旧单体做法）。"""
from sqlalchemy.orm import scoped_session, sessionmaker

from config import LEGACY_DB
from models import make_engine

ENGINE = make_engine(LEGACY_DB)
SessionLocal = scoped_session(sessionmaker(bind=ENGINE, autoflush=False, expire_on_commit=False, future=True))


def get_session():
    return SessionLocal()


def close_session(*_args):
    SessionLocal.remove()
