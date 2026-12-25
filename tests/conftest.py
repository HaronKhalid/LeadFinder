import os
import sys
import tempfile
from pathlib import Path

# Point the app at a throwaway database before it is imported
_tmp = Path(tempfile.mkdtemp())
os.environ["DATABASE_URL"] = f"sqlite:///{(_tmp / 'test.db').as_posix()}"
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.config import settings  # noqa: E402

settings.EXPORTS_DIR = _tmp
