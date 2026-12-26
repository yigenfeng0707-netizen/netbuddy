import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# 先重定向数据库路径，再导入业务模块，避免污染教学数据
import app.config as cfg  # noqa: E402

cfg.DB_PATH = Path(__file__).resolve().parents[1] / "tests" / "test_netbuddy.db"
if cfg.DB_PATH.exists():
    cfg.DB_PATH.unlink()

from app.data_ingest import ingest_standard_results, seed_metadata  # noqa: E402
from app.db import init_db  # noqa: E402

init_db()
seed_metadata()
ingest_standard_results()
