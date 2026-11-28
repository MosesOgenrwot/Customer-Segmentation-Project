"""Command line interface for operations.

    python -m app.cli bootstrap                 first-run setup (tables, users, synthetic data, model)
    python -m app.cli import --transactions t.csv [--customers c.csv] [--append] [--no-retrain]
    python -m app.cli retrain [--k-min 4 --k-max 8 --n-clusters 6 --algorithms kmeans gmm]
    python -m app.cli runs                      list model versions
    python -m app.cli activate RUN_ID           roll back or forward to a stored version
    python -m app.cli seed --customers 5000     replace data with fresh synthetic data
    python -m app.cli export-sample DIR         write synthetic CSV files you can use as a template
    python -m app.cli create-user NAME PASSWORD [--role viewer|admin]
"""
import argparse
import json
import logging
import sys
from pathlib import Path

from sqlalchemy import select

from . import bootstrap as boot
from . import ingest
from .db import SessionLocal, init_db
from .ml import trainer
from .models import ModelRun
from .synthetic import generate

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="app.cli", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("bootstrap")
    imp = sub.add_parser("import")
    imp.add_argument("--transactions", required=True)
    imp.add_argument("--customers")
    imp.add_argument("--append", action="store_true")
    imp.add_argument("--no-retrain", action="store_true")
    rt = sub.add_parser("retrain")
    rt.add_argument("--k-min", type=int)
    rt.add_argument("--k-max", type=int)
    rt.add_argument("--n-clusters", type=int)
    rt.add_argument("--algorithms", nargs="+", choices=["kmeans", "gmm"])
    rt.add_argument("--as-of")
    sub.add_parser("runs")
    act = sub.add_parser("activate")
    act.add_argument("run_id", type=int)
    seed = sub.add_parser("seed")
    seed.add_argument("--customers", type=int, default=5000)
    seed.add_argument("--seed", type=int, default=42)
    seed.add_argument("--no-retrain", action="store_true")
    ex = sub.add_parser("export-sample")
    ex.add_argument("directory")
    ex.add_argument("--customers", type=int, default=1000)
    cu = sub.add_parser("create-user")
    cu.add_argument("username")
    cu.add_argument("password")
    cu.add_argument("--role", default="viewer", choices=["viewer", "admin"])
    a = p.parse_args(argv)

    if a.cmd == "bootstrap":
        boot.bootstrap()
        print("Ready.")
        return 0
    init_db()
    if a.cmd == "import":
        with SessionLocal() as db:
            report = ingest.import_csv(db, a.customers, a.transactions, "append" if a.append else "replace")
        print(json.dumps(report, indent=2))
        if not a.no_retrain:
            print("Retraining run", trainer.run_training(trigger="cli-import"))
    elif a.cmd == "retrain":
        params = {k: v for k, v in dict(k_min=a.k_min, k_max=a.k_max, n_clusters=a.n_clusters,
                                        algorithms=a.algorithms, as_of_date=a.as_of).items() if v}
        print("Completed run", trainer.run_training(trigger="cli", params=params))
    elif a.cmd == "runs":
        with SessionLocal() as db:
            for r in db.execute(select(ModelRun).order_by(ModelRun.id.desc()).limit(30)).scalars():
                sil = f"{r.silhouette:.3f}" if r.silhouette is not None else "-"
                print(f"{r.id:>3}  {r.status:<9} {'ACTIVE' if r.is_active else '      '} {r.algorithm or '-':<7} "
                      f"k={r.n_clusters or '-'} silhouette={sil} customers={r.n_customers or '-'} trigger={r.trigger}")
    elif a.cmd == "activate":
        trainer.activate_run(a.run_id)
        print(f"Run {a.run_id} is now active.")
    elif a.cmd == "seed":
        print(json.dumps(boot.seed_synthetic(a.customers, a.seed), indent=2))
        if not a.no_retrain:
            print("Retraining run", trainer.run_training(trigger="cli-seed"))
    elif a.cmd == "export-sample":
        out = Path(a.directory)
        out.mkdir(parents=True, exist_ok=True)
        c, t, _ = generate(a.customers, 7)
        c.to_csv(out / "customers.csv", index=False)
        t.to_csv(out / "transactions.csv", index=False)
        print(f"Wrote {out / 'customers.csv'} and {out / 'transactions.csv'}")
    elif a.cmd == "create-user":
        boot.ensure_user(a.username, a.password, a.role)
        print("User ready.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
