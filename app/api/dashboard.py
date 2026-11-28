"""Business-facing endpoints. These return insight only: no training controls, model metrics,
hyper-parameters or data-management features are exposed here."""
import csv
import io
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from .. import analytics
from ..config import settings
from ..db import get_db
from ..deps import current_user
from ..ml.predict import load_artifact, predict_segment
from ..models import ModelRun

router = APIRouter(prefix="/dashboard", tags=["dashboard"], dependencies=[Depends(current_user)])


def snapshot(db: Session = Depends(get_db)) -> analytics.Snapshot:
    try:
        return analytics.get_snapshot(db)
    except analytics.NoActiveModel:
        raise HTTPException(503, "Segments are not available yet. Customer data is still being prepared.")


@router.get("/config")
def config(snap: analytics.Snapshot = Depends(snapshot)):
    return {"app_name": settings.APP_NAME, "currency": settings.CURRENCY, **analytics.filter_options(snap)}


@router.get("/overview")
def overview(region: Optional[str] = None, channel: Optional[str] = None, snap=Depends(snapshot)):
    return analytics.overview(snap, region, channel)


@router.get("/segments")
def segments(region: Optional[str] = None, channel: Optional[str] = None, snap=Depends(snapshot)):
    return analytics.segments_overview(snap, region, channel)


@router.get("/segments/{name}")
def segment_detail(name: str, region: Optional[str] = None, channel: Optional[str] = None, snap=Depends(snapshot)):
    try:
        return analytics.segment_detail(snap, name, region, channel)
    except KeyError:
        raise HTTPException(404, "That segment does not exist.")


@router.get("/map")
def customer_map(region: Optional[str] = None, channel: Optional[str] = None, snap=Depends(snapshot)):
    return analytics.customer_map(snap, region, channel)


@router.get("/movement")
def movement(region: Optional[str] = None, channel: Optional[str] = None,
             snap=Depends(snapshot), db: Session = Depends(get_db)):
    return analytics.movement(snap, db, region, channel)


@router.get("/customers")
def customers(search: Optional[str] = None, segment: Optional[str] = None, region: Optional[str] = None,
              channel: Optional[str] = None, sort: str = "monetary", order: str = Query("desc", pattern="^(asc|desc)$"),
              page: int = Query(1, ge=1), page_size: int = Query(25, ge=5, le=100), snap=Depends(snapshot)):
    return analytics.customers_table(snap, search, segment, region, channel, sort, order, page, page_size)


@router.get("/customers/export")
def export_customers(search: Optional[str] = None, segment: Optional[str] = None, region: Optional[str] = None,
                     channel: Optional[str] = None, sort: str = "monetary",
                     order: str = Query("desc", pattern="^(asc|desc)$"), snap=Depends(snapshot)):
    data = analytics.customers_table(snap, search, segment, region, channel, sort, order, all_rows=True)
    buf = io.StringIO()
    cols = ["customer_id", "name", "segment", "region", "acquisition_channel", "recency_days", "frequency",
            "monetary", "avg_order_value", "last_order_date"]
    writer = csv.DictWriter(buf, fieldnames=cols, extrasaction="ignore")
    writer.writeheader()
    writer.writerows(data["rows"])
    buf.seek(0)
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": 'attachment; filename="customer_segments.csv"'})


@router.get("/customers/{customer_id}")
def customer(customer_id: str, snap=Depends(snapshot)):
    try:
        return analytics.customer_detail(snap, customer_id)
    except KeyError:
        raise HTTPException(404, "That customer was not found.")


class LookupIn(BaseModel):
    recency_days: float = Field(ge=0, le=5000)
    frequency: float = Field(ge=1, le=5000)
    monetary: float = Field(ge=0, le=100_000_000)
    tenure_days: Optional[float] = Field(default=None, ge=0, le=20000)
    discount_share: Optional[float] = Field(default=None, ge=0, le=1)


@router.post("/lookup")
def lookup(body: LookupIn, db: Session = Depends(get_db), snap=Depends(snapshot)):
    run = db.get(ModelRun, snap.run_id)
    if not run or not run.artifact_path:
        raise HTTPException(503, "Segment lookup is not available for this version.")
    values = body.model_dump()
    values["avg_order_value"] = None
    result = predict_segment(load_artifact(run.artifact_path), values)
    return {k: result[k] for k in ("segment", "color", "description", "action")}
