"""Score a single hypothetical or new customer with the active model."""
from __future__ import annotations

import functools

import joblib
import numpy as np
import pandas as pd


@functools.lru_cache(maxsize=4)
def load_artifact(path: str) -> dict:
    return joblib.load(path)


def predict_segment(artifact: dict, values: dict) -> dict:
    feats = artifact["features"]
    row = dict(artifact["feature_medians"])
    row.update({k: float(v) for k, v in values.items() if v is not None and k in feats})
    if values.get("monetary") is not None and values.get("frequency") and values.get("avg_order_value") is None:
        row["avg_order_value"] = float(values["monetary"]) / max(float(values["frequency"]), 1.0)
    z = artifact["pipeline"].transform(pd.DataFrame([row])[feats].values) * artifact["weights"]
    centres = artifact["centres"]
    cluster_ids = list(range(centres.shape[0]))
    dist = np.linalg.norm(z[0] - centres, axis=1)
    order = np.argsort(dist)
    best = cluster_ids[int(order[0])]
    margin = float(np.clip(1 - dist[order[0]] / max(dist[order[1]], 1e-9), 0, 1))
    meta = artifact["cluster_names"][best]
    runner = artifact["cluster_names"][cluster_ids[int(order[1])]]["name"]
    return dict(segment=meta["name"], color=meta["color"], description=meta["description"],
                action=meta["action"], closest_alternative=runner, fit=round(margin, 3))
