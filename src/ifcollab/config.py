"""Run settings: paths and model parameters. Domain knowledge (behaviors, rules) lives in skills/."""

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
GOLD_DIR = DATA_DIR / "gold"  # human-labeled runs, e.g. gold/1110_dev
DEMO_DIR = DATA_DIR / "demo"
SESSIONS_DIR = DATA_DIR / "sessions"
FEEDBACK_DIR = DATA_DIR / "feedback"
CODEBOOK_CHANGES_DIR = FEEDBACK_DIR / "codebook_changes"  # old-version snapshots + one record per applied change
WEB_DIR = REPO_ROOT / "web" / "dist"  # built frontend: npm --prefix web install && npm --prefix web run build
SKILL_DIR = REPO_ROOT / "skills" / "collab-behav-assessment"
CODEBOOK = SKILL_DIR / "codebook.md"
BEHAVIORS_FILE = SKILL_DIR / "behaviors.json"
FEW_SHOT_FILE = SKILL_DIR / "few_shot.jsonl"

# qwen3.8:27b runs out of Metal memory with the codebook prompt on a 24 GB machine.
MODEL = os.environ.get("IF_MODEL", "gpt-oss:20b")
THINK = os.environ.get("IF_THINK", "low")
# temperature: Ollama model defaults can be 1. num_ctx: must fit the codebook (about 6.5K tokens).
OPTIONS = {"temperature": 0, "seed": 42, "num_ctx": 16384}

# Set only when the app is shared through a public tunnel; every request then needs it. Never commit it.
PASSCODE = os.environ.get("IF_PASSCODE")

MAX_REPAIRS = 2  # extra labeling attempts after the first one fails validation
MAX_TURNS = 40  # agent loop limit


def annotator_name(model: str) -> str:
    return model.replace(":", "-")
