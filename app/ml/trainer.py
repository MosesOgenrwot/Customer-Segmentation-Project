"""Model selection, training, persistence and activation.

Approach
--------
1. Build RFM and behavioural features per customer from the transaction history.
2. Log transform skewed measures, winsorise outliers, standardise.
3. Fit KMeans and Gaussian Mixture candidates for every k in [K_MIN, K_MAX].
4. Score each candidate on silhouette, Davies-Bouldin, Calinski-Harabasz and seed stability
   (adjusted Rand index across re-fits). Reject candidates with tiny clusters or low stability.
5. Pick the best remaining candidate, name its clusters, project customers to 2-D, and store
   everything (versioned) in the database plus a joblib artifact for scoring new customers.
"""
from __future__ import annotations

import logging
import threading
import time
import traceback
from datetime import date

import joblib
import numpy as np
import pandas as pd
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score, calinski_harabasz_score, davies_bouldin_score, silhouette_score
from sklearn.cluster import KMeans
from sklearn.mixture import GaussianMixture
from sqlalchemy import delete, select, update

from ..config import settings
from ..db import SessionLocal, engine
from ..models import CustomerSegment, ModelRun, Segment, Transaction, utcnow
from .features import CLUSTER_FEATURES, FEATURE_WEIGHTS, build_features
from .naming import name_clusters
from .preprocess import build_preprocessor

log = logging.getLogger("segmentation.trainer")
_train_lock = threading.Lock()
MIN_CLUSTER_SHARE = 0.03
MIN_STABILITY = 0.75
SCORE_TOLERANCE = 0.04


class TrainingError(RuntimeError):
    pass


def _fit(algorithm: str, k: int, Z: np.ndarray, seed: int):
    if algorithm == "kmeans":
        return KMeans(n_clusters=k, init="k-means++", n_init=10, max_iter=500, random_state=seed).fit(Z)
    if algorithm == "gmm":
        return GaussianMixture(n_components=k, covariance_type="full", n_init=2, reg_covar=1e-4,
                               random_state=seed).fit(Z)
    raise TrainingError(f"Unknown algorithm '{algorithm}'.")


def _labels(model, Z):
    return model.labels_ if hasattr(model, "labels_") else model.predict(Z)


def _evaluate(algorithm: str, k: int, Z: np.ndarray, seed: int):
    model = _fit(algorithm, k, Z, seed)
    labels = _labels(model, Z)
    sizes = np.bincount(labels, minlength=k) / len(labels)
    if len(np.unique(labels)) < k:
        return None
    sil = silhouette_score(Z, labels, sample_size=min(4000, len(Z)), random_state=seed)
    ari = [adjusted_rand_score(labels, _labels(m, Z)) for m in
           (_fit(algorithm, k, Z, seed + 101 * (i + 1)) for i in range(3))]
    record = dict(algorithm=algorithm, k=k, silhouette=float(sil),
                  davies_bouldin=float(davies_bouldin_score(Z, labels)),
                  calinski_harabasz=float(calinski_harabasz_score(Z, labels)),
                  stability=float(np.mean(ari)), min_share=float(sizes.min()))
    return record, model


def _choose(candidates: list[dict]) -> dict:
    valid = [c for c in candidates if c["min_share"] >= MIN_CLUSTER_SHARE and c["stability"] >= MIN_STABILITY]
    pool = valid or [c for c in candidates if c["min_share"] >= MIN_CLUSTER_SHARE] or candidates
    top = max(c["silhouette"] + 0.1 * c["stability"] for c in pool)
    # Within a small tolerance of the best score, prefer the richer segmentation (more segments),
    # because marketing teams can act on finer groups when separation quality is comparable.
    near = [c for c in pool if c["silhouette"] + 0.1 * c["stability"] >= top - SCORE_TOLERANCE]
    return max(near, key=lambda c: (c["k"], c["silhouette"]))


def _load_transactions(as_of: date | None) -> pd.DataFrame:
    stmt = select(Transaction.customer_id, Transaction.order_date, Transaction.amount,
                  Transaction.category, Transaction.discount_pct, Transaction.is_returned)
    if as_of:
        stmt = stmt.where(Transaction.order_date < as_of)
    tx = pd.read_sql_query(stmt, engine)
    tx["order_date"] = pd.to_datetime(tx["order_date"])
    return tx


def run_training(trigger: str = "manual", params: dict | None = None, activate: bool = True) -> int:
    """Train a new model version. Returns the run id. Raises TrainingError on failure."""
    params = dict(params or {})
    if not _train_lock.acquire(blocking=False):
        raise TrainingError("A training run is already in progress.")
    run_id = None
    started = time.time()
    try:
        with SessionLocal() as db:
            run = ModelRun(status="running", trigger=trigger, created_at=utcnow(), params=params)
            db.add(run)
            db.commit()
            run_id = run.id
        _execute(run_id, params, activate, started)
        return run_id
    except Exception as exc:
        log.error("Training failed: %s", traceback.format_exc())
        if run_id is not None:
            with SessionLocal() as db:
                run = db.get(ModelRun, run_id)
                run.status, run.error = "failed", str(exc)[:2000]
                run.finished_at = utcnow()
                run.duration_seconds = time.time() - started
                db.commit()
        raise TrainingError(str(exc)) from exc
    finally:
        _train_lock.release()


def _execute(run_id: int, params: dict, activate: bool, started: float) -> None:
    as_of = date.fromisoformat(params["as_of_date"]) if params.get("as_of_date") else None
    tx = _load_transactions(as_of)
    if tx.empty:
        raise TrainingError("There are no transactions to learn from. Import data first.")
    reference = pd.Timestamp(as_of) if as_of else tx["order_date"].max() + pd.Timedelta(days=1)

    feats = build_features(tx, reference)
    k_min = int(params.get("k_min", settings.K_MIN))
    k_max = int(params.get("k_max", settings.K_MAX))
    if params.get("n_clusters"):
        k_min = k_max = int(params["n_clusters"])
    if len(feats) < max(100, 15 * k_max):
        raise TrainingError(f"Only {len(feats)} customers have purchases; at least {max(100, 15 * k_max)} are "
                            f"needed to learn {k_max} segments.")
    algorithms = params.get("algorithms") or ["kmeans", "gmm"]
    seed = int(params.get("seed", 42))

    X = feats[CLUSTER_FEATURES].astype(float)
    pre = build_preprocessor(CLUSTER_FEATURES)
    Z = pre.fit_transform(X.values)              # standardised, used to describe and name clusters
    weights = np.array([FEATURE_WEIGHTS[f] for f in CLUSTER_FEATURES])
    Zw = Z * weights                             # weighted space used to cluster

    candidates, models = [], {}
    for algo in algorithms:
        for k in range(k_min, k_max + 1):
            result = _evaluate(algo, k, Zw, seed)
            if result:
                record, model = result
                candidates.append(record)
                models[(algo, k)] = model
    if not candidates:
        raise TrainingError("No valid clustering could be produced from this data.")
    best = _choose(candidates)
    model = models[(best["algorithm"], best["k"])]
    labels = _labels(model, Zw)
    k = best["k"]

    cluster_z = pd.DataFrame(Z).groupby(labels).mean()
    cluster_z.columns = CLUSTER_FEATURES
    naming = name_clusters(cluster_z)

    centres = pd.DataFrame(Zw).groupby(labels).mean().values
    dist = np.linalg.norm(Zw[:, None, :] - centres[None, :, :], axis=2)
    order = np.sort(dist, axis=1)
    confidence = np.clip(1 - order[:, 0] / np.maximum(order[:, 1], 1e-9), 0, 1)
    coords = PCA(n_components=2, random_state=0).fit_transform(Zw)

    frame = feats.reset_index().rename(columns={"index": "customer_id"})
    if "customer_id" not in frame:
        frame = frame.rename(columns={frame.columns[0]: "customer_id"})
    frame["run_id"] = run_id
    frame["cluster_id"] = labels.astype(int)
    frame["segment"] = [naming[int(c)]["name"] for c in labels]
    frame["confidence"] = np.round(confidence, 4)
    frame["map_x"] = np.round(coords[:, 0], 4)
    frame["map_y"] = np.round(coords[:, 1], 4)
    for col in ("first_order_date", "last_order_date"):
        frame[col] = pd.to_datetime(frame[col]).dt.date
    for col in ("recency_days", "frequency", "tenure_days", "category_diversity"):
        frame[col] = frame[col].astype(int)
    frame["monetary"] = frame["monetary"].round(2)
    frame["avg_order_value"] = frame["avg_order_value"].round(2)
    frame["discount_share"] = frame["discount_share"].round(4)
    frame["return_rate"] = frame["return_rate"].round(4)
    cols = [c.name for c in CustomerSegment.__table__.columns]
    frame = frame[cols]

    artifact = settings.MODEL_DIR / f"run_{run_id}.joblib"
    joblib.dump({
        "pipeline": pre, "weights": weights, "model": model, "features": CLUSTER_FEATURES, "centres": centres,
        "cluster_names": {int(c): v for c, v in naming.items()},
        "feature_medians": X.median().to_dict(), "reference_date": str(reference.date()),
        "algorithm": best["algorithm"], "run_id": run_id,
    }, artifact)

    with SessionLocal() as db:
        db.execute(delete(CustomerSegment).where(CustomerSegment.run_id == run_id))
        db.execute(delete(Segment).where(Segment.run_id == run_id))
        db.commit()
    frame.to_sql("customer_segments", engine, if_exists="append", index=False, chunksize=1000, method="multi")

    sizes = pd.Series(labels).value_counts()
    with SessionLocal() as db:
        for cid, meta in naming.items():
            db.add(Segment(run_id=run_id, cluster_id=int(cid), name=meta["name"], description=meta["description"],
                           action=meta["action"], color=meta["color"], size=int(sizes.get(cid, 0)),
                           profile={f: round(float(v), 3) for f, v in cluster_z.loc[cid].items()}))
        run = db.get(ModelRun, run_id)
        run.status = "completed"
        run.algorithm, run.n_clusters, run.n_customers = best["algorithm"], k, int(len(frame))
        run.silhouette, run.davies_bouldin = best["silhouette"], best["davies_bouldin"]
        run.calinski_harabasz, run.stability = best["calinski_harabasz"], best["stability"]
        run.reference_date, run.as_of_date = reference.date(), as_of
        run.artifact_path = str(artifact)
        run.candidates = candidates
        run.finished_at = utcnow()
        run.duration_seconds = time.time() - started
        if activate:
            db.execute(update(ModelRun).values(is_active=False))
            run.is_active = True
        db.commit()
    _prune(settings.KEEP_RUNS)
    log.info("Run %s complete: %s k=%s silhouette=%.3f", run_id, best["algorithm"], k, best["silhouette"])


def _prune(keep: int) -> None:
    """Keep customer-level assignments for the newest `keep` completed runs (plus the active one)."""
    with SessionLocal() as db:
        runs = db.execute(select(ModelRun).where(ModelRun.status == "completed")
                          .order_by(ModelRun.id.desc())).scalars().all()
        for old in runs[keep:]:
            if old.is_active:
                continue
            db.execute(delete(CustomerSegment).where(CustomerSegment.run_id == old.id))
            if old.artifact_path:
                try:
                    (settings.MODEL_DIR / old.artifact_path.split("/")[-1]).unlink(missing_ok=True)
                except OSError:
                    pass
                old.artifact_path = None
        db.commit()


def activate_run(run_id: int) -> None:
    with SessionLocal() as db:
        run = db.get(ModelRun, run_id)
        if run is None or run.status != "completed":
            raise TrainingError("Only a completed run can be activated.")
        has_rows = db.execute(select(CustomerSegment.customer_id).where(CustomerSegment.run_id == run_id).limit(1)).first()
        if not has_rows:
            raise TrainingError("This run's customer assignments were pruned and it cannot be activated.")
        db.execute(update(ModelRun).values(is_active=False))
        run.is_active = True
        db.commit()
