"""Customer-level feature engineering (RFM plus behavioural signals)."""
from __future__ import annotations

import numpy as np
import pandas as pd

# Behavioural features used for clustering. Demographics are deliberately excluded so that
# segments describe what customers do; demographics are used afterwards to profile them.
CLUSTER_FEATURES = [
    "recency_days", "frequency", "monetary", "avg_order_value",
    "discount_share", "return_rate", "category_diversity", "tenure_days",
]
LOG_FEATURES = ["recency_days", "frequency", "monetary", "avg_order_value", "tenure_days"]

# Domain weights applied after standardisation. Frequency, spend and breadth are strongly
# correlated, so without weighting they drown out recency, which is the earliest signal of a
# customer drifting away. Recency is emphasised; noisy or redundant signals are damped.
FEATURE_WEIGHTS = {
    "recency_days": 1.8, "frequency": 1.0, "monetary": 0.8, "avg_order_value": 1.0,
    "discount_share": 1.0, "return_rate": 0.3, "category_diversity": 0.4, "tenure_days": 0.6,
}


def build_features(tx: pd.DataFrame, reference_date: pd.Timestamp) -> pd.DataFrame:
    """tx needs: customer_id, order_date, amount, category, discount_pct, is_returned."""
    tx = tx.copy()
    tx["order_date"] = pd.to_datetime(tx["order_date"])
    tx["is_returned"] = tx["is_returned"].fillna(False).astype(bool)
    tx["category"] = tx["category"].fillna("Unknown")
    tx["net"] = np.where(tx["is_returned"], 0.0, tx["amount"].astype(float))
    tx["kept"] = (~tx["is_returned"]).astype(int)
    tx["returned"] = tx["is_returned"].astype(float)
    tx["disc"] = tx["discount_pct"].fillna(0).clip(0, 100) / 100.0

    g = tx.groupby("customer_id")
    out = pd.DataFrame({
        "first_order_date": g["order_date"].min(),
        "last_order_date": g["order_date"].max(),
        "frequency": g.size(),
        "monetary": g["net"].sum(),
        "kept_orders": g["kept"].sum(),
        "discount_share": g["disc"].mean(),
        "return_rate": g["returned"].mean(),
        "category_diversity": g["category"].nunique(),
    })
    out["avg_order_value"] = out["monetary"] / out["kept_orders"].clip(lower=1)
    out["recency_days"] = (reference_date - out["last_order_date"]).dt.days.clip(lower=0)
    out["tenure_days"] = (reference_date - out["first_order_date"]).dt.days.clip(lower=0)
    return out.drop(columns=["kept_orders"])
