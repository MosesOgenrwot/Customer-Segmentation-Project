"""Operations endpoints: data import, retraining, model registry. Administrator access only.
The dashboard never calls these; they are used by the CLI, scripts and API clients."""
import threading
from typing import Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import analytics, bootstrap, ingest
from ..db import SessionLocal, get_db
from ..deps import admin_user
from ..ml import trainer
from ..models import Customer, ModelRun, Segment, Transaction

router = APIRouter(prefix="/admin", tags=["admin"], dependencies=[Depends(admin_user)])


class RetrainIn(BaseModel):
    algorithms: list[str] = Field(default_factory=lambda: ["kmeans", "gmm"])
    k_min: Optional[int] = Field(default=None, ge=2, le=20)
    k_max: Optional[int] = Field(default=None, ge=2, le=20)
    n_clusters: Optional[int] = Field(default=None, ge=2, le=20)
    as_of_date: Optional[str] = None
    seed: int = 42
    activate: bool = True


def _run_dict(r: ModelRun, detail: bool = False) -> dict:
    out = dict(id=r.id, status=r.status, trigger=r.trigger, algorithm=r.algorithm, n_clusters=r.n_clusters,
               n_customers=r.n_customers, silhouette=r.silhouette, davies_bouldin=r.davies_bouldin,
               calinski_harabasz=r.calinski_harabasz, stability=r.stability, is_active=r.is_active,
               reference_date=str(r.reference_date) if r.reference_date else None,
               created_at=r.created_at.isoformat(), finished_at=r.finished_at.isoformat() if r.finished_at else None,
               duration_seconds=r.duration_seconds, error=r.error)
    if detail:
        out.update(params=r.params, candidates=r.candidates)
    return out


@router.get("/status")
def status(db: Session = Depends(get_db)):
    active = db.execute(select(ModelRun).where(ModelRun.is_active.is_(True))).scalar_one_or_none()
    running = db.execute(select(ModelRun).where(ModelRun.status == "running")).scalars().first()
    return {
        "customers": db.execute(select(func.count()).select_from(Customer)).scalar(),
        "transactions": db.execute(select(func.count()).select_from(Transaction)).scalar(),
        "active_run": _run_dict(active) if active else None,
        "training_in_progress": running.id if running else None,
    }


@router.post("/retrain", status_code=202)
def retrain(body: RetrainIn, db: Session = Depends(get_db)):
    if db.execute(select(ModelRun).where(ModelRun.status == "running")).first():
        raise HTTPException(409, "A training run is already in progress.")
    params = body.model_dump(exclude_none=True)
    activate = params.pop("activate", True)

    def work():
        try:
            trainer.run_training(trigger="api", params=params, activate=activate)
        except Exception:
            pass
        finally:
            analytics.invalidate_cache()

    threading.Thread(target=work, daemon=True).start()
    return {"message": "Training started. Poll /api/v1/admin/status or /api/v1/admin/runs."}


@router.get("/runs")
def runs(db: Session = Depends(get_db)):
    rows = db.execute(select(ModelRun).order_by(ModelRun.id.desc()).limit(50)).scalars().all()
    return [_run_dict(r) for r in rows]


@router.get("/runs/{run_id}")
def run_detail(run_id: int, db: Session = Depends(get_db)):
    run = db.get(ModelRun, run_id)
    if not run:
        raise HTTPException(404, "Run not found.")
    segs = db.execute(select(Segment).where(Segment.run_id == run_id)).scalars().all()
    out = _run_dict(run, detail=True)
    out["segments"] = [dict(cluster_id=s.cluster_id, name=s.name, size=s.size, profile=s.profile) for s in segs]
    return out


@router.post("/runs/{run_id}/activate")
def activate(run_id: int):
    try:
        trainer.activate_run(run_id)
    except trainer.TrainingError as exc:
        raise HTTPException(400, str(exc))
    analytics.invalidate_cache()
    return {"message": f"Run {run_id} is now active."}


@router.post("/data/import")
def import_data(transactions: UploadFile = File(...), customers: Optional[UploadFile] = File(None),
                mode: str = Form("replace"), retrain: bool = Form(True), db: Session = Depends(get_db)):
    try:
        report = ingest.import_csv(db, customers.file if customers else None, transactions.file, mode)
    except ingest.IngestError as exc:
        raise HTTPException(422, str(exc))
    if retrain:
        threading.Thread(target=lambda: _safe_retrain("import"), daemon=True).start()
        report["retraining"] = "started"
    return report


@router.post("/data/synthetic")
def regenerate_synthetic(customers: int = Form(5000), seed: int = Form(42), retrain: bool = Form(True)):
    report = bootstrap.seed_synthetic(customers, seed)
    if retrain:
        threading.Thread(target=lambda: _safe_retrain("synthetic"), daemon=True).start()
        report["retraining"] = "started"
    return report


def _safe_retrain(trigger: str):
    try:
        trainer.run_training(trigger=trigger)
    except Exception:
        pass
    finally:
        analytics.invalidate_cache()
