"""Bootstrap the source path and optional project-local dependencies."""
from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = PROJECT_ROOT.parent
for p in (PROJECT_ROOT / "src", REPO_ROOT / ".deps", REPO_ROOT / ".pydeps"):
    if p.exists() and str(p) not in sys.path:
        sys.path.insert(0, str(p))
