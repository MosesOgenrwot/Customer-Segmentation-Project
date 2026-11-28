import io
import time

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.metrics import adjusted_rand_score

from app import bootstrap, ingest
from app.db import SessionLocal, engine, init_db
from app.main import app
from app.ml.trainer import run_training
from app.synthetic import generate


@pytest.fixture(scope="module")
def client():
    init_db()
    bootstrap.ensure_user("admin", "pw-admin-1", "admin")
    bootstrap.ensure_user("analyst", "pw-viewer-1", "viewer")
    customers, transactions, truth = generate(2500, seed=3, reference_date="2026-10-01")
    c, _ = ingest.normalise_customers(customers)
    t, _ = ingest.normalise_transactions(transactions)
    with SessionLocal() as db:
        ingest.load_dataframes(db, c, t, "replace")
    run_training(trigger="test")
    with TestClient(app) as tc:
        tc.truth = truth
        yield tc


def login(client, user, pw):
    r = client.post("/api/v1/auth/login", json={"username": user, "password": pw})
    assert r.status_code == 200
    return {"Authorization": "Bearer " + r.json()["token"]}


def test_model_recovers_latent_groups(client):
    cs = pd.read_sql_query("select customer_id, segment from customer_segments", engine)
    merged = cs.merge(client.truth, on="customer_id")
    assert adjusted_rand_score(merged["latent_group"], merged["segment"]) > 0.7
    assert cs["segment"].nunique() >= 5


def test_dashboard_requires_login_and_works(client):
    assert client.get("/api/v1/dashboard/overview").status_code == 401
    h = login(client, "analyst", "pw-viewer-1")
    data = client.get("/api/v1/dashboard/overview", headers=h).json()
    assert data["kpis"]["customers"] == 2500
    assert abs(sum(m["revenue_share"] for m in data["mix"]) - 1) < 1e-6
    assert client.get("/api/v1/dashboard/customers?search=C1000", headers=h).json()["total"] > 0


def test_dashboard_never_exposes_model_internals(client):
    h = login(client, "analyst", "pw-viewer-1")
    blob = ""
    for path in ["config", "overview", "segments", "movement", "map", "customers?page_size=5"]:
        blob += client.get("/api/v1/dashboard/" + path, headers=h).text.lower()
    for word in ["silhouette", "davies", "calinski", "stability", "hyper", "artifact", "n_clusters"]:
        assert word not in blob


def test_admin_routes_blocked_for_viewers(client):
    h = login(client, "analyst", "pw-viewer-1")
    assert client.get("/api/v1/admin/status", headers=h).status_code == 403
    assert client.post("/api/v1/admin/retrain", headers=h, json={}).status_code == 403


def test_retrain_creates_new_version_and_can_roll_back(client):
    h = login(client, "admin", "pw-admin-1")
    before = client.get("/api/v1/admin/runs", headers=h).json()
    assert client.post("/api/v1/admin/retrain", headers=h, json={"n_clusters": 5}).status_code == 202
    for _ in range(90):
        time.sleep(1)
        runs = client.get("/api/v1/admin/runs", headers=h).json()
        if len(runs) > len(before) and runs[0]["status"] != "running":
            break
    assert runs[0]["status"] == "completed" and runs[0]["n_clusters"] == 5 and runs[0]["is_active"]
    old = before[0]["id"]
    assert client.post(f"/api/v1/admin/runs/{old}/activate", headers=h).status_code == 200
    assert client.get("/api/v1/admin/status", headers=h).json()["active_run"]["id"] == old


def test_csv_import_replaces_data(client):
    h = login(client, "admin", "pw-admin-1")
    customers = pd.DataFrame({"Customer ID": [f"X{i}" for i in range(400)]})
    rows = []
    for i in range(400):
        for j in range(1 + i % 6):
            rows.append({"Invoice": f"I{i}-{j}", "CustomerID": f"X{i}", "Date": f"2026-0{1 + j}-1{i % 9}",
                         "Total": 20 + (i % 50) * 3 + j, "Department": "Grocery"})
    tx = pd.DataFrame(rows)
    files = {"customers": ("c.csv", customers.to_csv(index=False), "text/csv"),
             "transactions": ("t.csv", tx.to_csv(index=False), "text/csv")}
    r = client.post("/api/v1/admin/data/import", headers=h, files=files, data={"mode": "replace", "retrain": "false"})
    assert r.status_code == 200, r.text
    assert r.json()["load"]["customers_loaded"] == 400
    assert client.get("/api/v1/admin/status", headers=h).json()["customers"] == 400
    bad = client.post("/api/v1/admin/data/import", headers=h, data={"mode": "replace", "retrain": "false"},
                      files={"transactions": ("t.csv", "foo,bar\n1,2\n", "text/csv")})
    assert bad.status_code == 422
