import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text
from app.database import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    username = Column(String(80), unique=True, nullable=False)
    credits_balance = Column(Integer, nullable=False, default=10)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class VideoJob(Base):
    __tablename__ = "video_jobs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    prompt = Column(Text, nullable=False)
    status = Column(String(32), nullable=False, default="queued")  # queued, processing, completed, failed
    credits_cost = Column(Integer, nullable=False, default=1)
    credits_settled = Column(Integer, nullable=False, default=0)  # 0=reserved, 1=deducted, -1=refunded
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class CreditLedger(Base):
    __tablename__ = "credit_ledger"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False)
    job_id = Column(String(36), ForeignKey("video_jobs.id"), nullable=False)
    action = Column(String(32), nullable=False)  # reserve, deduct, refund
    amount = Column(Integer, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)
