import os
import tempfile
from pathlib import Path

from redis import Redis
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

DATABASE_URL = os.environ.get(
    "DATABASE_URL", f"sqlite:///{Path(tempfile.gettempdir()) / 'yangfan-recheck-workbench.db'}"
)
REDIS_URL = os.environ.get("REDIS_URL", "redis://127.0.0.1:6379/0")
JWT_SECRET = os.environ.get("JWT_SECRET", "local-recheck-dev-secret-0123456789abcdef")
JWT_ISSUER = os.environ.get("JWT_ISSUER", "yangfan-42-spool-phase")
ARTIFACTS = Path(os.getenv("ARTIFACTS_DIR", str(Path(tempfile.gettempdir()) / "yangfan-recheck-artifacts")))
ARTIFACTS.mkdir(parents=True, exist_ok=True)
SEED_DEMO = os.getenv("SEED_DEMO", "false").lower() == "true"

if DATABASE_URL.startswith("sqlite"):
    # 本地/复验环境使用 SQLite：允许跨线程取用连接，并开启 WAL 与忙等，
    # 让 API 进程与计算 worker 进程并发写库时不至于立即 database is locked。
    engine = create_engine(
        DATABASE_URL,
        pool_pre_ping=True,
        connect_args={"check_same_thread": False, "timeout": 30},
    )

    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=30000")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.close()
else:
    engine = create_engine(DATABASE_URL, pool_pre_ping=True, pool_recycle=240)

Session = sessionmaker(engine, expire_on_commit=False)
redis = Redis.from_url(REDIS_URL, socket_timeout=3, socket_connect_timeout=3)
