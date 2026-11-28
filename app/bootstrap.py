"""First-run setup shared by the CLI, the container entrypoint and the tests."""
from __future__ import annotations

import logging
import time

import pandas as pd
from sqlalchemy import func, select, text

from . import ingest
from .config import settings
from .db import SessionLocal, engine, init_db
from .ml.trainer import run_training
from .models import ModelRun, Transaction, User
from .security import hash_password
from .synthetic import generate

log = logging.getLogger("segmentation.bootstrap")


def wait_for_database(timeout: int = 60) -> None:
    deadline = time.time() + timeout
    while True:
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            return
        except Exception:
            if time.time() > deadline:
                raise
            time.sleep(2)


def ensure_user(username: str, password: str, role: str) -> None:
    with SessionLocal() as db:
        user = db.execute(select(User).where(User.username == username)).scalar_one_or_none()
        if user is None:
            db.add(User(username=username, password_hash=hash_password(password), role=role))
            db.commit()


def seed_synthetic(n_customers: int | None = None, seed: int | None = None) -> dict:
    customers, transactions, _ = generate(n_customers or settings.SYNTHETIC_CUSTOMERS,
                                          seed or settings.SYNTHETIC_SEED)
    cust, _ = ingest.normalise_customers(customers)
    tx, _ = ingest.normalise_transactions(transactions)
    with SessionLocal() as db:
        return ingest.load_dataframes(db, cust, tx, mode="replace")


def bootstrap() -> None:
    wait_for_database()
    init_db()
    ensure_user(settings.ADMIN_USERNAME, settings.ADMIN_PASSWORD, "admin")
    ensure_user(settings.VIEWER_USERNAME, settings.VIEWER_PASSWORD, "viewer")

    with SessionLocal() as db:
        has_data = db.execute(select(func.count()).select_from(Transaction)).scalar() > 0
        has_model = db.execute(select(ModelRun).where(ModelRun.is_active.is_(True))).first() is not None
    if not has_data and settings.AUTO_SEED_SYNTHETIC:
        log.info("No business data found. Generating synthetic data (%s customers).", settings.SYNTHETIC_CUSTOMERS)
        seed_synthetic()
        has_data = True
        # Train a historical snapshot first so the dashboard can show segment movement immediately.
        with SessionLocal() as db:
            last = db.execute(select(func.max(Transaction.order_date))).scalar()
        snapshot_date = (pd.Timestamp(last) - pd.Timedelta(days=60)).date().isoformat()
        run_training(trigger="bootstrap-snapshot", params={"as_of_date": snapshot_date, "n_clusters": 7}, activate=False)
    if has_data and not has_model:
        run_training(trigger="bootstrap")
