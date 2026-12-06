"""Shared test paths."""
from pathlib import Path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
FIXTURES_DIR = Path(__file__).resolve().parent / "fixtures"
DICTIONARIES_DIR = FIXTURES_DIR / "dictionaries"
