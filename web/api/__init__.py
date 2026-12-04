"""Add repo root to sys.path so routes can import sheets_client, gmail_client, etc."""
import sys
from pathlib import Path

_repo_root = str(Path(__file__).parent.parent.parent)
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)
