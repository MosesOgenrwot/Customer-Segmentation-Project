"""Loading business data from CSV files (or DataFrames) into the database.

Column names are matched case-insensitively against a list of common aliases, so most
exports from point-of-sale, ERP and e-commerce systems load without renaming columns.
"""
from __future__ import annotations

import re
from typing import Iterable

import numpy as np
import pandas as pd
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from .db import engine
from .models import Customer, Transaction

CUSTOMER_ALIASES = {
    "customer_id": ["customer_id", "customerid", "customer", "cust_id", "client_id", "customer_number", "id"],
    "full_name": ["full_name", "name", "customer_name"],
    "signup_date": ["signup_date", "join_date", "registration_date", "dt_customer", "created_at", "first_seen"],
    "age": ["age"],
    "gender": ["gender", "sex"],
    "region": ["region", "city", "location", "county", "area", "state"],
    "acquisition_channel": ["acquisition_channel", "source", "lead_source", "channel_acquired"],
    "annual_income": ["annual_income", "income", "yearly_income"],
    "loyalty_member": ["loyalty_member", "is_member", "member", "loyalty"],
}
TRANSACTION_ALIASES = {
    "order_id": ["order_id", "invoice_no", "invoice", "transaction_id", "order_number"],
    "customer_id": ["customer_id", "customerid", "customer", "cust_id", "client_id", "customer_number"],
    "order_date": ["order_date", "date", "invoice_date", "transaction_date", "purchase_date", "orderdate"],
    "amount": ["amount", "total", "revenue", "sales", "order_value", "total_price", "net_amount"],
    "category": ["category", "product_category", "department", "product_line"],
    "channel": ["channel", "order_channel", "sales_channel"],
    "discount_pct": ["discount_pct", "discount", "discount_percent", "discount_percentage"],
    "is_returned": ["is_returned", "returned", "refunded", "is_refunded"],
}
TRUTHY = {"1", "true", "t", "yes", "y", "returned", "refunded", "member"}


class IngestError(ValueError):
    pass


def _norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(name).strip().lower()).strip("_")


def _rename(df: pd.DataFrame, aliases: dict[str, list[str]]) -> pd.DataFrame:
    lookup = {_norm(c): c for c in df.columns}
    mapping = {}
    for target, options in aliases.items():
        for opt in options:
            if opt in lookup and lookup[opt] not in mapping:
                mapping[lookup[opt]] = target
                break
    return df.rename(columns=mapping)


def _as_bool(series: pd.Series) -> pd.Series:
    if series.dtype == bool:
        return series
    return series.astype(str).str.strip().str.lower().isin(TRUTHY)


def normalise_customers(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = _rename(df, CUSTOMER_ALIASES)
    if "customer_id" not in df.columns:
        raise IngestError("The customers file needs a customer_id column.")
    report = {"rows_in": int(len(df))}
    df["customer_id"] = df["customer_id"].astype(str).str.strip()
    df = df[df["customer_id"].ne("") & df["customer_id"].ne("nan")]
    df = df.drop_duplicates("customer_id", keep="last")
    if "signup_date" in df:
        df["signup_date"] = pd.to_datetime(df["signup_date"], errors="coerce").dt.date
    for col in ("age", "annual_income"):
        if col in df:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    if "age" in df:
        df["age"] = df["age"].where(df["age"].between(10, 110)).round().astype("Int64")
    if "loyalty_member" in df:
        df["loyalty_member"] = _as_bool(df["loyalty_member"])
    keep = [c for c in CUSTOMER_ALIASES if c in df.columns]
    out = df[keep].copy()
    report["rows_accepted"] = int(len(out))
    return out, report


def normalise_transactions(df: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    df = _rename(df, TRANSACTION_ALIASES)
    missing = [c for c in ("customer_id", "order_date", "amount") if c not in df.columns]
    if missing:
        raise IngestError("The transactions file is missing required column(s): " + ", ".join(missing) + ".")
    report = {"rows_in": int(len(df))}
    df["customer_id"] = df["customer_id"].astype(str).str.strip()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce").dt.date
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    bad = df["customer_id"].isin(["", "nan"]) | df["order_date"].isna() | df["amount"].isna() | (df["amount"] < 0)
    report["rows_rejected"] = int(bad.sum())
    df = df[~bad].copy()
    if "discount_pct" in df:
        disc = pd.to_numeric(df["discount_pct"], errors="coerce").fillna(0.0)
        if len(disc) and disc.max() <= 1.0 and disc.mean() > 0:
            disc = disc * 100  # supplied as a fraction
        df["discount_pct"] = disc.clip(0, 100)
    else:
        df["discount_pct"] = 0.0
    df["is_returned"] = _as_bool(df["is_returned"]) if "is_returned" in df else False
    for col in ("order_id", "category", "channel"):
        if col not in df:
            df[col] = None
    keep = list(TRANSACTION_ALIASES)
    out = df[keep].copy()
    report["rows_accepted"] = int(len(out))
    return out, report


def _bulk_insert(table: str, df: pd.DataFrame, chunksize: int = 1000) -> None:
    if table == "customers" and "loyalty_member" not in df.columns:
        df = df.assign(loyalty_member=False)
    if len(df):
        df.to_sql(table, engine, if_exists="append", index=False, chunksize=chunksize, method="multi")


def _stub_customers(customers: pd.DataFrame | None, tx: pd.DataFrame, existing_ids: Iterable[str]) -> pd.DataFrame:
    known = set(existing_ids)
    if customers is not None:
        known |= set(customers["customer_id"])
    missing = sorted(set(tx["customer_id"]) - known)
    return pd.DataFrame({"customer_id": missing})


def load_dataframes(db: Session, customers: pd.DataFrame | None, transactions: pd.DataFrame,
                    mode: str = "replace") -> dict:
    """Store already-normalised data. mode is 'replace' (wipe and load) or 'append' (upsert)."""
    if mode not in {"replace", "append"}:
        raise IngestError("mode must be 'replace' or 'append'.")
    if mode == "replace":
        db.execute(delete(Transaction))
        db.execute(delete(Customer))
        existing: list[str] = []
    else:
        existing = list(db.execute(select(Customer.customer_id)).scalars())
        if customers is not None:
            db.execute(delete(Customer).where(Customer.customer_id.in_(list(customers["customer_id"]))))
    db.commit()

    stubs = _stub_customers(customers, transactions, existing)
    if customers is not None:
        _bulk_insert("customers", customers)
    _bulk_insert("customers", stubs)
    _bulk_insert("transactions", transactions)
    return {
        "customers_loaded": int(len(customers)) if customers is not None else 0,
        "customers_created_from_transactions": int(len(stubs)),
        "transactions_loaded": int(len(transactions)),
        "mode": mode,
    }


def import_csv(db: Session, customers_file, transactions_file, mode: str = "replace") -> dict:
    """customers_file may be None. Files can be paths or file-like objects."""
    reports: dict = {}
    cust_df = None
    if customers_file is not None:
        cust_df, reports["customers"] = normalise_customers(pd.read_csv(customers_file))
    tx_df, reports["transactions"] = normalise_transactions(pd.read_csv(transactions_file))
    if tx_df.empty:
        raise IngestError("No valid transactions were found. Check the date and amount columns.")
    reports["load"] = load_dataframes(db, cust_df, tx_df, mode)
    return reports
