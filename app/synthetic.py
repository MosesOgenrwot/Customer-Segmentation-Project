"""Synthetic retail and e-commerce data generator.

The generator simulates seven latent behavioural groups so that the clustering pipeline has
realistic structure to find. The latent group is returned separately (never stored in the
database) so tests can measure how well the model recovers it. Replace this data with your
own by importing CSV files (see README, section "Using your own data").
"""
from __future__ import annotations

import numpy as np
import pandas as pd

REGIONS = ["Nairobi", "Mombasa", "Kisumu", "Nakuru", "Kampala", "Eldoret"]
REGION_WEIGHTS = [0.34, 0.16, 0.10, 0.10, 0.20, 0.10]
ACQUISITION = ["Organic Search", "Paid Social", "Referral", "Email Campaign", "Marketplace", "Walk-in"]
CATEGORIES = ["Grocery", "Home & Living", "Electronics", "Fashion", "Beauty & Care", "Sports & Outdoors"]
CATEGORY_PRICE = {"Grocery": 0.55, "Home & Living": 1.0, "Electronics": 2.1, "Fashion": 0.95,
                  "Beauty & Care": 0.7, "Sports & Outdoors": 1.2}
ORDER_CHANNELS = ["Web", "Mobile App", "Store"]
FIRST = ["Amina", "Brian", "Cynthia", "David", "Esther", "Felix", "Grace", "Hassan", "Irene", "James",
         "Kevin", "Lucy", "Moses", "Naomi", "Oscar", "Peter", "Queen", "Ruth", "Samuel", "Tabitha",
         "Umar", "Violet", "Wanjiru", "Xavier", "Yvonne", "Zawadi", "Daniel", "Faith", "Joseph", "Mercy",
         "Patrick", "Sharon", "Collins", "Doreen", "Ibrahim", "Judith", "Martin", "Nancy", "Robert", "Winnie"]
LAST = ["Otieno", "Kamau", "Mwangi", "Achieng", "Njoroge", "Wafula", "Nakato", "Okello", "Mutua", "Kiprop",
        "Atieno", "Odhiambo", "Wanjala", "Namukasa", "Ssebunya", "Chebet", "Karanja", "Mugisha", "Akinyi",
        "Kibet", "Nyambura", "Musyoka", "Auma", "Tumwine", "Waweru", "Omondi", "Kyalo", "Nalubega", "Rotich", "Mbugua"]

# name: share, recency (days since last order), tenure (days since signup), mean orders,
#       average order value, discount probability, discount depth, return rate
ARCHETYPES = {
    "champions":       dict(share=0.09, rec=(2, 35),    ten=(450, 1150), freq=26, aov=88,  dp=0.15, dd=0.08, ret=0.02),
    "loyal":           dict(share=0.18, rec=(4, 50),    ten=(380, 1100), freq=13, aov=50,  dp=0.20, dd=0.10, ret=0.03),
    "big_spenders":    dict(share=0.08, rec=(15, 130),  ten=(300, 1100), freq=5,  aov=270, dp=0.10, dd=0.08, ret=0.06),
    "newcomers":       dict(share=0.14, rec=(2, 45),    ten=(15, 160),   freq=3,  aov=56,  dp=0.25, dd=0.10, ret=0.04),
    "discount_seekers": dict(share=0.13, rec=(12, 110), ten=(250, 950),  freq=9,  aov=27,  dp=0.88, dd=0.32, ret=0.05),
    "at_risk":         dict(share=0.14, rec=(120, 320), ten=(500, 1150), freq=12, aov=60,  dp=0.20, dd=0.10, ret=0.03),
    "hibernating":     dict(share=0.24, rec=(260, 720), ten=(600, 1200), freq=2.2, aov=36, dp=0.30, dd=0.12, ret=0.05),
}


def generate(n_customers: int = 5000, seed: int = 42, reference_date: str | None = None):
    """Return (customers, transactions, truth) DataFrames."""
    rng = np.random.default_rng(seed)
    ref = pd.Timestamp(reference_date) if reference_date else pd.Timestamp.today().normalize()
    names = list(ARCHETYPES)
    shares = np.array([ARCHETYPES[n]["share"] for n in names])
    groups = rng.choice(len(names), size=n_customers, p=shares / shares.sum())

    cust_rows, tx_rows, truth_rows = [], [], []
    order_counter = 100000
    for i in range(n_customers):
        name = names[groups[i]]
        a = ARCHETYPES[name]
        cid = f"C{100001 + i}"
        tenure = int(rng.integers(a["ten"][0], a["ten"][1] + 1))
        recency = int(rng.integers(a["rec"][0], a["rec"][1] + 1))
        recency = min(recency, max(tenure - 1, 1))
        signup = ref - pd.Timedelta(days=tenure)
        last_order = ref - pd.Timedelta(days=recency)
        first_order = signup + pd.Timedelta(days=int(rng.integers(0, 20)))
        if first_order > last_order:
            first_order = last_order

        n_orders = 1 + int(rng.poisson(max(a["freq"] - 1, 0.2)))
        span = (last_order - first_order).days
        offsets = np.sort(rng.integers(0, span + 1, size=n_orders)) if span > 0 else np.zeros(n_orders, dtype=int)
        offsets[0], offsets[-1] = 0, span
        dates = [first_order + pd.Timedelta(days=int(o)) for o in offsets]

        fav = rng.choice(len(CATEGORIES), size=int(rng.integers(1, 4)), replace=False)
        probs = np.full(len(CATEGORIES), 0.04)
        probs[fav] += rng.dirichlet(np.ones(len(fav))) * 0.8
        probs /= probs.sum()
        cats = rng.choice(CATEGORIES, size=n_orders, p=probs)
        pref_channel = rng.choice(ORDER_CHANNELS, p=[0.45, 0.35, 0.20])
        customer_aov = a["aov"] * float(rng.lognormal(0, 0.18))

        for d, c in zip(dates, cats):
            amount = customer_aov * CATEGORY_PRICE[c] * float(rng.lognormal(0, 0.32))
            disc = float(np.clip(rng.normal(a["dd"], 0.05), 0.02, 0.6)) * 100 if rng.random() < a["dp"] else 0.0
            tx_rows.append((f"O{order_counter}", cid, d.date(), round(amount * (1 - disc / 100), 2), c,
                            pref_channel if rng.random() < 0.8 else rng.choice(ORDER_CHANNELS),
                            round(disc, 1), bool(rng.random() < a["ret"])))
            order_counter += 1

        age = int(np.clip(rng.normal(36 if name != "newcomers" else 29, 11), 18, 78))
        income_base = {"champions": 68000, "big_spenders": 82000, "loyal": 52000}.get(name, 40000)
        cust_rows.append((cid, f"{rng.choice(FIRST)} {rng.choice(LAST)}", signup.date(), age,
                          rng.choice(["Female", "Male", "Not specified"], p=[0.52, 0.45, 0.03]),
                          rng.choice(REGIONS, p=REGION_WEIGHTS), rng.choice(ACQUISITION),
                          round(float(rng.lognormal(np.log(income_base), 0.35)), -2),
                          bool(rng.random() < {"champions": 0.9, "loyal": 0.75}.get(name, 0.3))))
        truth_rows.append((cid, name))

    customers = pd.DataFrame(cust_rows, columns=["customer_id", "full_name", "signup_date", "age", "gender",
                                                 "region", "acquisition_channel", "annual_income", "loyalty_member"])
    transactions = pd.DataFrame(tx_rows, columns=["order_id", "customer_id", "order_date", "amount", "category",
                                                  "channel", "discount_pct", "is_returned"])
    truth = pd.DataFrame(truth_rows, columns=["customer_id", "latent_group"])
    return customers, transactions, truth
