from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import JSON, false, Boolean, Date, DateTime, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    role: Mapped[str] = mapped_column(String(16), default="viewer")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class Customer(Base):
    __tablename__ = "customers"

    customer_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    full_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    signup_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    age: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    region: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    acquisition_channel: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    annual_income: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    loyalty_member: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    customer_id: Mapped[str] = mapped_column(String(64), index=True)
    order_date: Mapped[date] = mapped_column(Date, index=True)
    amount: Mapped[float] = mapped_column(Float)
    category: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    channel: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    discount_pct: Mapped[float] = mapped_column(Float, default=0.0, server_default="0")
    is_returned: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())


class ModelRun(Base):
    """One training run. Metrics, parameters and the candidate comparison live here and
    are only exposed through the admin API, never through the dashboard API."""

    __tablename__ = "model_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    finished_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    status: Mapped[str] = mapped_column(String(16), default="running")
    trigger: Mapped[str] = mapped_column(String(32), default="manual")
    algorithm: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    n_clusters: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    n_customers: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    silhouette: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    davies_bouldin: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    calinski_harabasz: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    stability: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    reference_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    as_of_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    artifact_path: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    params: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)
    candidates: Mapped[Optional[list]] = mapped_column(JSON, nullable=True)
    error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    duration_seconds: Mapped[Optional[float]] = mapped_column(Float, nullable=True)


class Segment(Base):
    __tablename__ = "segments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    run_id: Mapped[int] = mapped_column(Integer, index=True)
    cluster_id: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(64))
    description: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    color: Mapped[str] = mapped_column(String(16))
    size: Mapped[int] = mapped_column(Integer)
    profile: Mapped[Optional[dict]] = mapped_column(JSON, nullable=True)


class CustomerSegment(Base):
    __tablename__ = "customer_segments"

    run_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    customer_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    cluster_id: Mapped[int] = mapped_column(Integer)
    segment: Mapped[str] = mapped_column(String(64))
    recency_days: Mapped[int] = mapped_column(Integer)
    frequency: Mapped[int] = mapped_column(Integer)
    monetary: Mapped[float] = mapped_column(Float)
    avg_order_value: Mapped[float] = mapped_column(Float)
    tenure_days: Mapped[int] = mapped_column(Integer)
    category_diversity: Mapped[int] = mapped_column(Integer)
    discount_share: Mapped[float] = mapped_column(Float)
    return_rate: Mapped[float] = mapped_column(Float)
    first_order_date: Mapped[date] = mapped_column(Date)
    last_order_date: Mapped[date] = mapped_column(Date)
    confidence: Mapped[float] = mapped_column(Float)
    map_x: Mapped[float] = mapped_column(Float)
    map_y: Mapped[float] = mapped_column(Float)

    __table_args__ = (Index("ix_cs_run_segment", "run_id", "segment"),)
