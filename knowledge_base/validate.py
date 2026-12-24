"""Run the shared RAG checks with the repository's Python environment."""

import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rag/src"))
    from td_rag.cli import main

    sys.argv.insert(1, "validate-kb")
    raise SystemExit(main())
