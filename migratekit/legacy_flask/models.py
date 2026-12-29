"""旧 Flask + SQLAlchemy 1.4 单体模型（表名与旧库一致）。

旧库故意保留「历史包袱」：金额与时间是文本、软删用 0/1、没有外键约束与唯一索引。
"""
from sqlalchemy import Column, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import declarative_base, relationship, sessionmaker

Base = declarative_base()


class Customer(Base):
    __tablename__ = "customers"
    id = Column(Integer, primary_key=True)
    code = Column(String(32), nullable=False)
    name = Column(String(120), nullable=False)
    email = Column(String(190), nullable=False)
    role = Column(String(20), nullable=False)
    tier = Column(String(20), nullable=False)
    credit_text = Column(Text, nullable=False)
    created_text = Column(Text, nullable=False)
    is_deleted = Column(Integer, nullable=False, default=0)
    password_hash = Column(Text, nullable=False)

    tickets = relationship("Ticket", back_populates="customer", lazy="select")


class Ticket(Base):
    __tablename__ = "tickets"
    id = Column(Integer, primary_key=True)
    ticket_no = Column(String(32), nullable=False)
    customer_id = Column(Integer, ForeignKey("customers.id"), nullable=False)
    subject = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    status = Column(String(20), nullable=False)
    priority = Column(String(20), nullable=False)
    amount_text = Column(Text, nullable=False)
    created_text = Column(Text, nullable=False)
    updated_text = Column(Text, nullable=False)
    is_deleted = Column(Integer, nullable=False, default=0)

    customer = relationship("Customer", back_populates="tickets", lazy="select")
    comments = relationship("Comment", back_populates="ticket", lazy="select")


class Comment(Base):
    __tablename__ = "comments"
    id = Column(Integer, primary_key=True)
    ticket_id = Column(Integer, ForeignKey("tickets.id"), nullable=False)
    author_id = Column(Integer, nullable=False)
    body = Column(Text, nullable=False)
    is_internal = Column(Integer, nullable=False, default=0)
    created_text = Column(Text, nullable=False)
    is_deleted = Column(Integer, nullable=False, default=0)

    ticket = relationship("Ticket", back_populates="comments", lazy="select")
    author = relationship(
        "Customer",
        primaryjoin="foreign(Comment.author_id) == Customer.id",
        foreign_keys=[author_id],
        lazy="select",
        viewonly=True,
    )


class AuthToken(Base):
    __tablename__ = "auth_tokens"
    jti = Column(String(64), primary_key=True)
    customer_id = Column(Integer, nullable=False)
    kind = Column(String(10), nullable=False)
    issued_text = Column(Text, nullable=False)
    expires_text = Column(Text, nullable=False)
    revoked_text = Column(Text, nullable=True)


def make_engine(db_path):
    return create_engine(
        "sqlite:///" + str(db_path).replace("\\", "/"),
        future=True,
        connect_args={"check_same_thread": False},
    )


def make_session(engine):
    return sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)()
