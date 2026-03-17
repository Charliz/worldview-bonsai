#!/usr/bin/env python3
from __future__ import annotations

import pathlib
import sys

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
GATEWAY_SERVICE = REPO_ROOT / "gateway_service"
if str(GATEWAY_SERVICE) not in sys.path:
    sys.path.insert(0, str(GATEWAY_SERVICE))

from app.worldview.scripts.rebuild_indexes import main


if __name__ == "__main__":
    main()
