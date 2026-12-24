"""Point tau2 at a data root that contains its language packs.

tau2 reads TAU2_DATA_DIR at import time. The EX Bench repo data directory is
not a tau2 data root unless the English pack is present. Call this before any
tau2 import.
"""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VENDORED_DATA = ROOT / "data"


def pack_path(data_root: Path) -> Path:
    return data_root / "tau2" / "multilingual" / "en" / "pack.yaml"


def ensure_tau2_data_dir() -> Path:
    """Set TAU2_DATA_DIR when it is unset or missing the English pack.

    Call this before importing tau2. The runner and pytest conftest do that.
    """
    current = os.environ.get("TAU2_DATA_DIR")
    if current and pack_path(Path(current)).is_file():
        return Path(current)
    if pack_path(VENDORED_DATA).is_file():
        os.environ["TAU2_DATA_DIR"] = str(VENDORED_DATA)
        return VENDORED_DATA
    if current:
        return Path(current)
    raise FileNotFoundError(
        "tau2 English language pack not found. Set TAU2_DATA_DIR to a tau2 data "
        "directory that contains tau2/multilingual/en/pack.yaml."
    )
