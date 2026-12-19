"""Initialize and seed the SQLite database for incident SR-2026-091."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

_SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(_SRC_DIR) not in sys.path:
    sys.path.insert(0, str(_SRC_DIR))

from apexsri.config.settings import get_settings
from apexsri.graph.store import GraphStore


def initialize_database(*, db_path: str | Path | None = None, reset: bool = False) -> Path:
    """Create schema, seed SR-2026-091 graph data, and return resolved DB path."""
    settings = get_settings()
    target_db = Path(db_path) if db_path is not None else settings.resolved_sri_db_path
    store = GraphStore(db_path=target_db, seed_path=settings.seed_file_path)
    store.ensure_seeded(reset=reset)
    return target_db


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize ApexMotion SRI SQLite database.")
    parser.add_argument("--reset", action="store_true", help="Re-seed graph tables cleanly.")
    args = parser.parse_args()
    db_file = initialize_database(reset=args.reset)
    print(f"Database initialized and seeded at: {db_file.name}")


if __name__ == "__main__":
    main()
