"""Turn anonymous clusters into named business segments.

Each cluster is scored against a library of segment archetypes using its mean standardised
feature values. A Hungarian assignment then gives every cluster a unique, best-fitting name.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import linear_sum_assignment

# Display order, best to worst commercial position. Also used to judge upgrades or downgrades.
SEGMENT_ORDER = ["Champions", "Loyal Customers", "Big Spenders", "Promising Newcomers",
                 "Occasional Buyers", "Discount Seekers", "At Risk", "Hibernating"]

SEGMENTS = {
    "Champions": dict(
        color="#0E7C66",
        description="Buy often, buy recently and spend the most. The core of the revenue base.",
        action="Reward with early access and loyalty perks. Ask for reviews and referrals. Avoid discounting.",
        w=dict(r=1.0, f=1.2, m=1.2, a=0.2)),
    "Loyal Customers": dict(
        color="#2E6FB7",
        description="Regular, reliable buyers with moderate basket sizes.",
        action="Cross-sell adjacent categories and invite into the loyalty tier to grow basket size.",
        w=dict(r=0.8, f=1.3, m=0.2, a=-0.3)),
    "Big Spenders": dict(
        color="#6B46C1",
        description="Infrequent but very large baskets. High value per order.",
        action="Offer premium ranges, bundles and concierge service. Prompt a second purchase sooner.",
        w=dict(a=1.6, m=0.8, f=-0.6, r=0.2)),
    "Promising Newcomers": dict(
        color="#A9700A",
        description="Recently acquired customers with early purchases and room to grow.",
        action="Run a welcome journey, set up a second-order incentive and collect preferences.",
        w=dict(n=1.4, r=0.5, m=-0.3)),
    "Occasional Buyers": dict(
        color="#3F7F99",
        description="Average on most measures. Purchase now and then without a strong pattern.",
        action="Use seasonal campaigns and reminders to lift purchase frequency.",
        w=dict(neutral=1.0)),
    "Discount Seekers": dict(
        color="#C4531F",
        description="Mostly buy on promotion with smaller baskets. Sensitive to price.",
        action="Limit blanket discounts. Use bundles, thresholds and targeted promotions to protect margin.",
        w=dict(d=1.8, f=0.3, a=-0.5)),
    "At Risk": dict(
        color="#B8344D",
        description="Previously active and valuable, now overdue. Revenue is leaving quietly.",
        action="Launch a win-back campaign now with a personal message and a time-limited offer.",
        w=dict(r=-0.9, f=0.9, m=0.7, t=0.3)),
    "Hibernating": dict(
        color="#5F6E84",
        description="Few purchases, long gone. Low recent engagement and low lifetime value.",
        action="Keep contact cost low. Try one low-cost reactivation message, then suppress.",
        w=dict(r=-1.2, f=-1.0, m=-0.8)),
}
EXTRA_COLORS = ["#8A5A44", "#3E7D5A", "#9A4F96", "#5B6B3A"]


def _score(label: str, z: dict) -> float:
    w = SEGMENTS[label]["w"]
    if "neutral" in w:
        return -0.5 * (abs(z["r"]) + abs(z["f"]) + abs(z["m"])) + 0.6
    return sum(weight * z[key] for key, weight in w.items())


def name_clusters(cluster_z: pd.DataFrame) -> dict[int, dict]:
    """cluster_z: index = cluster id, columns = standardised feature means (CLUSTER_FEATURES)."""
    z = {}
    for cid, row in cluster_z.iterrows():
        z[cid] = dict(
            r=-float(row["recency_days"]), f=float(row["frequency"]), m=float(row["monetary"]),
            a=float(row["avg_order_value"]), d=float(row["discount_share"]), t=float(row["tenure_days"]),
            n=-float(row["tenure_days"]),
        )
    cids = list(cluster_z.index)
    labels = list(SEGMENTS)
    score = np.array([[_score(lbl, z[c]) for lbl in labels] for c in cids])
    rows, cols = linear_sum_assignment(-score)
    out: dict[int, dict] = {}
    for r, c in zip(rows, cols):
        lbl = labels[c]
        out[cids[r]] = dict(name=lbl, color=SEGMENTS[lbl]["color"],
                            description=SEGMENTS[lbl]["description"], action=SEGMENTS[lbl]["action"])
    extra = 0
    for cid in cids:
        if cid not in out:
            out[cid] = dict(name=f"Segment {int(cid) + 1}", color=EXTRA_COLORS[extra % len(EXTRA_COLORS)],
                            description="Additional behavioural group.", action="Review the profile before targeting.")
            extra += 1
    return out
