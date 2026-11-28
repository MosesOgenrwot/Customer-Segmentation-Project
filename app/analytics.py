"""Read-only analytics for the dashboard. Everything here is derived from the active model run;
no model internals (metrics, hyper-parameters, candidates) are ever returned from this module."""
from __future__ import annotations

import threading
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import engine
from .ml.naming import SEGMENT_ORDER
from .models import Customer, CustomerSegment, ModelRun, Segment, Transaction

_lock = threading.Lock()
_cache: dict = {"run_id": None, "snap": None}


class NoActiveModel(Exception):
    pass


@dataclass
class Snapshot:
    run_id: int
    reference_date: pd.Timestamp
    cust: pd.DataFrame
    tx: pd.DataFrame
    meta: dict
    order: list


def invalidate_cache() -> None:
    with _lock:
        _cache["run_id"] = None
        _cache["snap"] = None


def _ordered(names) -> list:
    known = [s for s in SEGMENT_ORDER if s in set(names)]
    return known + sorted(n for n in set(names) if n not in SEGMENT_ORDER)


def get_snapshot(db: Session) -> Snapshot:
    run = db.execute(select(ModelRun).where(ModelRun.is_active.is_(True))).scalar_one_or_none()
    if run is None:
        raise NoActiveModel()
    with _lock:
        if _cache["run_id"] == run.id and _cache["snap"] is not None:
            return _cache["snap"]
        cs = pd.read_sql_query(select(CustomerSegment).where(CustomerSegment.run_id == run.id), engine)
        cs["first_order_date"] = pd.to_datetime(cs["first_order_date"])
        cs["last_order_date"] = pd.to_datetime(cs["last_order_date"])
        cu = pd.read_sql_query(select(Customer), engine)
        cust = cs.merge(cu, on="customer_id", how="left").set_index("customer_id", drop=False)
        cust["loyalty_member"] = cust["loyalty_member"].fillna(False).astype(bool)
        for col in ("region", "acquisition_channel"):
            cust[col] = cust[col].fillna("Unknown")
        tx = pd.read_sql_query(select(Transaction.customer_id, Transaction.order_id, Transaction.order_date,
                                      Transaction.amount, Transaction.category, Transaction.channel,
                                      Transaction.discount_pct, Transaction.is_returned), engine)
        tx["order_date"] = pd.to_datetime(tx["order_date"])
        tx["is_returned"] = tx["is_returned"].astype(bool)
        tx["net"] = np.where(tx["is_returned"], 0.0, tx["amount"])
        tx["month"] = tx["order_date"].dt.to_period("M").dt.to_timestamp()
        tx["category"] = tx["category"].fillna("Unknown")
        tx["channel"] = tx["channel"].fillna("Unknown")
        tx = tx.merge(cust[["segment", "region", "acquisition_channel"]], left_on="customer_id",
                      right_index=True, how="inner")
        segs = db.execute(select(Segment).where(Segment.run_id == run.id)).scalars().all()
        meta = {s.name: dict(color=s.color, description=s.description, action=s.action) for s in segs}
        ref = pd.Timestamp(run.reference_date) if run.reference_date else tx["order_date"].max()
        snap = Snapshot(run.id, ref, cust, tx, meta, _ordered(meta))
        _cache.update(run_id=run.id, snap=snap)
        return snap


def _f(x, nd=2):
    if x is None or (isinstance(x, float) and np.isnan(x)):
        return None
    return round(float(x), nd)


def _i(x):
    return int(x) if x is not None and not pd.isna(x) else 0


def _filtered(snap: Snapshot, region=None, channel=None, segment=None):
    cust, tx = snap.cust, snap.tx
    if region:
        cust, tx = cust[cust["region"] == region], tx[tx["region"] == region]
    if channel:
        cust, tx = cust[cust["acquisition_channel"] == channel], tx[tx["acquisition_channel"] == channel]
    if segment:
        cust, tx = cust[cust["segment"] == segment], tx[tx["segment"] == segment]
    return cust, tx


def filter_options(snap: Snapshot) -> dict:
    return {
        "regions": sorted(snap.cust["region"].unique().tolist()),
        "channels": sorted(snap.cust["acquisition_channel"].unique().tolist()),
        "segments": [dict(name=n, color=snap.meta[n]["color"]) for n in snap.order],
        "as_of": snap.reference_date.strftime("%Y-%m-%d"),
    }


def _last_complete_month(ref: pd.Timestamp) -> pd.Timestamp:
    """Start of the most recent fully elapsed month, so partial months never distort trends."""
    last_day = ref - pd.Timedelta(days=1)
    if (last_day + pd.Timedelta(days=1)).day == 1:
        return last_day.to_period("M").to_timestamp()
    return (last_day.to_period("M") - 1).to_timestamp()


def _monthly(tx: pd.DataFrame, snap: Snapshot, months: int = 18):
    end = _last_complete_month(snap.reference_date)
    idx = pd.date_range(end=end, periods=months, freq="MS")
    pivot = tx.pivot_table(index="month", columns="segment", values="net", aggfunc="sum").reindex(idx).fillna(0.0)
    return idx, pivot


def overview(snap: Snapshot, region=None, channel=None) -> dict:
    cust, tx = _filtered(snap, region, channel)
    if cust.empty:
        return {"empty": True}
    ref = snap.reference_date
    total_rev = float(tx["net"].sum())
    last90 = float(tx.loc[tx["order_date"] >= ref - pd.Timedelta(days=90), "net"].sum())
    prev90 = float(tx.loc[(tx["order_date"] >= ref - pd.Timedelta(days=180)) &
                          (tx["order_date"] < ref - pd.Timedelta(days=90)), "net"].sum())
    kept = int((~tx["is_returned"]).sum())
    sorted_m = cust["monetary"].sort_values(ascending=False)
    top20 = float(sorted_m.head(max(1, int(len(sorted_m) * 0.2))).sum() / max(sorted_m.sum(), 1e-9))

    mix = []
    for name in snap.order:
        sub = cust[cust["segment"] == name]
        if sub.empty:
            continue
        mix.append(dict(segment=name, color=snap.meta[name]["color"], customers=len(sub),
                        customer_share=len(sub) / len(cust), revenue=float(sub["monetary"].sum()),
                        revenue_share=float(sub["monetary"].sum() / max(total_rev, 1e-9)),
                        avg_spend=float(sub["monetary"].mean()), avg_recency=float(sub["recency_days"].mean())))
    idx, pivot = _monthly(tx, snap)
    series = [dict(segment=n, color=snap.meta[n]["color"], values=[round(float(v), 2) for v in pivot[n].values])
              for n in snap.order if n in pivot.columns]

    insights = []
    lead = max(mix, key=lambda m: m["revenue_share"])
    insights.append(f"{lead['segment']} are {lead['customer_share']:.0%} of customers and generate "
                    f"{lead['revenue_share']:.0%} of revenue.")
    insights.append(f"The top 20% of customers account for {top20:.0%} of lifetime revenue.")
    lapsed = [m for m in mix if m["segment"] in ("At Risk", "Hibernating")]
    if lapsed:
        n = sum(m["customers"] for m in lapsed)
        rev = sum(m["revenue"] for m in lapsed)
        insights.append(f"{n:,} customers in At Risk and Hibernating hold {rev:,.0f} in historic revenue "
                        f"and are the main win-back opportunity.")
    if prev90 > 0:
        change = (last90 - prev90) / prev90
        word = "up" if change >= 0 else "down"
        insights.append(f"Revenue over the last 90 days is {word} {abs(change):.0%} on the previous 90 days.")

    return {
        "as_of": ref.strftime("%Y-%m-%d"),
        "kpis": {
            "customers": len(cust), "active_90d": int((cust["recency_days"] <= 90).sum()),
            "revenue": total_rev, "revenue_90d": last90,
            "revenue_90d_change": _f((last90 - prev90) / prev90, 4) if prev90 > 0 else None,
            "avg_order_value": total_rev / max(kept, 1), "revenue_per_customer": total_rev / len(cust),
            "repeat_rate": float((cust["frequency"] > 1).mean()),
        },
        "mix": mix,
        "monthly": {"months": [d.strftime("%Y-%m") for d in idx], "series": series},
        "insights": insights,
    }


def segments_overview(snap: Snapshot, region=None, channel=None) -> dict:
    cust, tx = _filtered(snap, region, channel)
    if cust.empty:
        return {"empty": True}
    total_rev = float(cust["monetary"].sum())
    rows = []
    for name in snap.order:
        sub = cust[cust["segment"] == name]
        if sub.empty:
            continue
        rows.append(dict(
            segment=name, color=snap.meta[name]["color"], description=snap.meta[name]["description"],
            action=snap.meta[name]["action"], customers=len(sub), customer_share=len(sub) / len(cust),
            revenue=float(sub["monetary"].sum()), revenue_share=float(sub["monetary"].sum() / max(total_rev, 1e-9)),
            avg_spend=float(sub["monetary"].mean()), avg_order_value=float(sub["avg_order_value"].mean()),
            avg_frequency=float(sub["frequency"].mean()), avg_recency=float(sub["recency_days"].mean()),
            discount_share=float(sub["discount_share"].mean()), return_rate=float(sub["return_rate"].mean()),
            avg_tenure=float(sub["tenure_days"].mean()), breadth=float(sub["category_diversity"].mean()),
        ))
    dims = [("Recency", "avg_recency", True), ("Frequency", "avg_frequency", False),
            ("Spend", "avg_spend", False), ("Order value", "avg_order_value", False),
            ("Breadth", "breadth", False), ("Tenure", "avg_tenure", False)]
    radar = {"axes": [d[0] for d in dims], "series": []}
    for r in rows:
        vals = []
        for _, key, invert in dims:
            col = np.array([x[key] for x in rows], dtype=float)
            lo, hi = col.min(), col.max()
            v = 0.5 if hi == lo else (r[key] - lo) / (hi - lo)
            vals.append(round(float((1 - v if invert else v) * 100), 1))
        radar["series"].append(dict(segment=r["segment"], color=r["color"], values=vals))
    return {"segments": rows, "radar": radar}


def segment_detail(snap: Snapshot, name: str, region=None, channel=None) -> dict:
    if name not in snap.meta:
        raise KeyError(name)
    cust, tx = _filtered(snap, region, channel, segment=name)
    if cust.empty:
        return {"empty": True, "segment": name, "color": snap.meta[name]["color"]}

    def dist(series, top=8):
        vc = series.value_counts(normalize=True).head(top)
        return [dict(label=str(k), share=float(v)) for k, v in vc.items()]

    bins = [0, 24, 34, 44, 54, 200]
    labels = ["Under 25", "25 to 34", "35 to 44", "45 to 54", "55 and over"]
    ages = pd.cut(cust["age"].dropna(), bins=bins, labels=labels)
    age = [dict(label=l, share=float(v)) for l, v in ages.value_counts(normalize=True).reindex(labels).fillna(0).items()]
    cat_rev = tx.groupby("category")["net"].sum().sort_values(ascending=False)
    cat = [dict(label=k, share=float(v / max(cat_rev.sum(), 1e-9))) for k, v in cat_rev.items()]
    idx, pivot = _monthly(tx.assign(segment=name), snap)
    top = cust.sort_values("monetary", ascending=False).head(8)
    return {
        "segment": name, "color": snap.meta[name]["color"], "description": snap.meta[name]["description"],
        "action": snap.meta[name]["action"], "customers": len(cust),
        "summary": dict(avg_spend=float(cust["monetary"].mean()), avg_frequency=float(cust["frequency"].mean()),
                        avg_recency=float(cust["recency_days"].mean()), avg_order_value=float(cust["avg_order_value"].mean()),
                        loyalty_share=float(cust["loyalty_member"].mean()),
                        avg_income=_f(cust["annual_income"].mean(), 0), avg_age=_f(cust["age"].mean(), 1)),
        "age": age, "regions": dist(cust["region"]), "acquisition": dist(cust["acquisition_channel"]),
        "categories": cat, "order_channels": dist(tx["channel"], 5),
        "monthly": {"months": [d.strftime("%Y-%m") for d in idx],
                    "values": [round(float(v), 2) for v in pivot.iloc[:, 0].values] if pivot.shape[1] else []},
        "top_customers": [dict(customer_id=r.customer_id, name=r.full_name, monetary=float(r.monetary),
                               frequency=int(r.frequency), recency_days=int(r.recency_days)) for r in top.itertuples()],
    }


SORTABLE = {"customer_id", "full_name", "segment", "region", "recency_days", "frequency", "monetary",
            "avg_order_value", "last_order_date"}


def customers_table(snap: Snapshot, search=None, segment=None, region=None, channel=None,
                    sort="monetary", order="desc", page=1, page_size=25, all_rows=False) -> dict:
    cust, _ = _filtered(snap, region, channel, segment)
    if search:
        q = search.strip().lower()
        cust = cust[cust["customer_id"].str.lower().str.contains(q, regex=False)
                    | cust["full_name"].fillna("").str.lower().str.contains(q, regex=False)]
    if sort not in SORTABLE:
        sort = "monetary"
    cust = cust.sort_values(sort, ascending=(order == "asc"), kind="stable")
    total = len(cust)
    if not all_rows:
        cust = cust.iloc[(page - 1) * page_size: page * page_size]
    rows = [dict(customer_id=r.customer_id, name=r.full_name, segment=r.segment, color=snap.meta[r.segment]["color"],
                 region=r.region, recency_days=int(r.recency_days), frequency=int(r.frequency),
                 monetary=round(float(r.monetary), 2), avg_order_value=round(float(r.avg_order_value), 2),
                 last_order_date=r.last_order_date.strftime("%Y-%m-%d"),
                 acquisition_channel=r.acquisition_channel) for r in cust.itertuples()]
    return {"total": total, "page": page, "page_size": page_size, "rows": rows}


def customer_detail(snap: Snapshot, customer_id: str) -> dict:
    if customer_id not in snap.cust.index:
        raise KeyError(customer_id)
    c = snap.cust.loc[customer_id]
    tx = snap.tx[snap.tx["customer_id"] == customer_id].sort_values("order_date", ascending=False)
    end = _last_complete_month(snap.reference_date)
    idx = pd.date_range(end=end, periods=12, freq="MS")
    monthly = tx.groupby("month")["net"].sum().reindex(idx).fillna(0.0)
    cats = tx.groupby("category")["net"].sum().sort_values(ascending=False)
    meta = snap.meta[c["segment"]]
    return {
        "customer_id": customer_id, "name": c["full_name"], "segment": c["segment"], "color": meta["color"],
        "description": meta["description"], "action": meta["action"],
        "profile": dict(region=c["region"], acquisition_channel=c["acquisition_channel"], age=_i(c["age"]) or None,
                        gender=c["gender"], loyalty_member=bool(c["loyalty_member"]),
                        signup_date=None if pd.isna(c["signup_date"]) else str(c["signup_date"])),
        "metrics": dict(recency_days=int(c["recency_days"]), frequency=int(c["frequency"]), monetary=float(c["monetary"]),
                        avg_order_value=float(c["avg_order_value"]), tenure_days=int(c["tenure_days"]),
                        discount_share=float(c["discount_share"]), return_rate=float(c["return_rate"]),
                        first_order=c["first_order_date"].strftime("%Y-%m-%d"),
                        last_order=c["last_order_date"].strftime("%Y-%m-%d")),
        "monthly": {"months": [d.strftime("%Y-%m") for d in idx], "values": [round(float(v), 2) for v in monthly.values]},
        "categories": [dict(label=k, value=float(v)) for k, v in cats.head(6).items()],
        "recent_orders": [dict(order_id=r.order_id, date=r.order_date.strftime("%Y-%m-%d"), category=r.category,
                               channel=r.channel, amount=round(float(r.amount), 2), discount_pct=round(float(r.discount_pct), 1),
                               returned=bool(r.is_returned)) for r in tx.head(10).itertuples()],
    }


def movement(snap: Snapshot, db: Session, region=None, channel=None) -> dict:
    prev = db.execute(select(ModelRun).where(ModelRun.status == "completed", ModelRun.id < snap.run_id)
                      .order_by(ModelRun.id.desc())).scalars().all()
    prev_run = None
    prev_df = None
    for run in prev:
        df = pd.read_sql_query(select(CustomerSegment.customer_id, CustomerSegment.segment)
                               .where(CustomerSegment.run_id == run.id), engine)
        if not df.empty:
            prev_run, prev_df = run, df.set_index("customer_id")["segment"]
            break
    if prev_run is None:
        return {"available": False}
    cust, _ = _filtered(snap, region, channel)
    cur = cust["segment"]
    joined = pd.DataFrame({"now": cur}).join(prev_df.rename("before"), how="left")
    joined["before"] = joined["before"].fillna("New to base")
    rows = _ordered(set(joined["before"]) - {"New to base"} | set(snap.order)) + ["New to base"]
    cols = [s for s in snap.order]
    matrix = pd.crosstab(joined["before"], joined["now"]).reindex(index=rows, columns=cols).fillna(0).astype(int)
    rank = {n: i for i, n in enumerate(snap.order)}
    moved = joined[joined["before"] != "New to base"]
    improved = int(sum(rank.get(b, 99) > rank.get(n, 99) for b, n in zip(moved["before"], moved["now"])))
    declined = int(sum(rank.get(b, 99) < rank.get(n, 99) for b, n in zip(moved["before"], moved["now"])))
    flows = []
    for n in snap.order:
        inflow = int(((joined["now"] == n) & (joined["before"] != n)).sum())
        outflow = int(((joined["before"] == n) & (joined["now"] != n)).sum())
        flows.append(dict(segment=n, color=snap.meta[n]["color"], inflow=inflow, outflow=outflow, net=inflow - outflow))
    return {
        "available": True, "previous_as_of": str(prev_run.reference_date), "current_as_of": snap.reference_date.strftime("%Y-%m-%d"),
        "rows": rows, "cols": cols, "matrix": matrix.values.tolist(),
        "colors": {n: snap.meta[n]["color"] for n in snap.order},
        "summary": dict(stayed=int((moved["before"] == moved["now"]).sum()), improved=improved, declined=declined,
                        new_customers=int((joined["before"] == "New to base").sum())),
        "flows": flows,
    }


def customer_map(snap: Snapshot, region=None, channel=None, limit=1800) -> dict:
    cust, _ = _filtered(snap, region, channel)
    if len(cust) > limit:
        cust = cust.sample(limit, random_state=7)
    out = []
    for n in snap.order:
        sub = cust[cust["segment"] == n]
        if len(sub):
            out.append(dict(segment=n, color=snap.meta[n]["color"],
                            points=[[round(float(x), 3), round(float(y), 3)] for x, y in zip(sub["map_x"], sub["map_y"])]))
    return {"groups": out}
