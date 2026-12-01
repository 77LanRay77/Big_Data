"""Project-wide paths and constants."""
from __future__ import annotations

from pathlib import Path

ROOT: Path = Path(__file__).resolve().parents[2]
DATA_RAW: Path = ROOT / "data" / "raw"
DATA_PROC: Path = ROOT / "data" / "processed"
RESULTS: Path = ROOT / "results"
FIGURES: Path = ROOT / "figures"
DOCS: Path = ROOT / "docs"

SEED: int = 42

DATA_URL: str = "https://archive.ics.uci.edu/static/public/352/online+retail.zip"
DATA_ZIP: Path = DATA_RAW / "online_retail.zip"
DATA_MEMBER: str = "Online Retail.xlsx"
# sha256 of the zip downloaded on 2026-12-02 (see docs/decisions.md D1)
DATA_SHA256: str = "f5385cbb54bbebf7196389109c6b0621faab0c304e3702548165e71c84aede8b"

RAW_CACHE: Path = DATA_PROC / "raw.pkl"
CLEAN_CACHE: Path = DATA_PROC / "clean.pkl"

# Stock codes that are not merchandise (postage, fees, adjustments, samples ...).
# Full justification in docs/decisions.md D3.
NON_PRODUCT_CODES: frozenset[str] = frozenset(
    {
        "POST",  # POSTAGE
        "DOT",  # DOTCOM POSTAGE
        "C2",  # CARRIAGE
        "M",  # Manual
        "m",  # Manual (lower-case variant)
        "D",  # Discount
        "S",  # SAMPLES
        "B",  # Adjust bad debt
        "BANK CHARGES",
        "AMAZONFEE",
        "CRUK",  # CRUK Commission
        "PADS",  # PADS TO MATCH ALL CUSHIONS (0.001 GBP placeholder)
    }
)
NON_PRODUCT_PREFIXES: tuple[str, ...] = ("gift_",)  # gift vouchers

FESTIVE_MONTHS: frozenset[int] = frozenset({9, 10, 11})


def ensure_dirs() -> None:
    for p in (DATA_RAW, DATA_PROC, RESULTS, FIGURES, DOCS):
        p.mkdir(parents=True, exist_ok=True)
