"""Run the full agent process. Uses the Anthropic API and costs money.

Usage: python scripts/generate_deck.py [run_id]
"""

import json
import os
import sys
from datetime import datetime
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from deck.agent import generate, make_model  # noqa: E402

if __name__ == "__main__":
    load_dotenv(ROOT / ".env", override=True)
    if not os.getenv("ANTHROPIC_API_KEY"):
        sys.exit("ANTHROPIC_API_KEY is missing; see .env.example")
    name = os.getenv("DECK_MODEL") or "claude-opus-5-5"
    run_id = sys.argv[1] if len(sys.argv) > 1 else datetime.now().strftime("run_%Y%m%d_%H%M%S")
    report = generate(ROOT / "workspace", run_id, make_model(name), name)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    sys.exit(0 if report["status"] == "ok" else 1)
