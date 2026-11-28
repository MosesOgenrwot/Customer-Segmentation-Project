import os
import sys
import tempfile
from pathlib import Path

_tmp = tempfile.mkdtemp(prefix="seg_test_")
os.environ["STORAGE_DIR"] = _tmp
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["AUTO_SEED_SYNTHETIC"] = "false"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
