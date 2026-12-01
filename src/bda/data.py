"""Download, verify and load the raw UCI Online Retail dataset."""
from __future__ import annotations

import hashlib
import urllib.request
import zipfile
from pathlib import Path

import pandas as pd

from . import config


def sha256_of(path: Path, chunk: int = 1 << 20) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        while block := f.read(chunk):
            h.update(block)
    return h.hexdigest()


def download(url: str = config.DATA_URL, dest: Path = config.DATA_ZIP, expected_sha256: str | None = config.DATA_SHA256) -> Path:
    """Download the zip if missing and verify its sha256."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not dest.exists():
        urllib.request.urlretrieve(url, dest)  # noqa: S310 - fixed trusted URL
    digest = sha256_of(dest)
    if expected_sha256 is not None and digest != expected_sha256:
        raise ValueError(f"sha256 mismatch for {dest}: {digest} != {expected_sha256}")
    return dest


RAW_DTYPES: dict[str, type] = {"InvoiceNo": str, "StockCode": str}


def load_raw(zip_path: Path = config.DATA_ZIP, cache: Path | None = config.RAW_CACHE) -> pd.DataFrame:
    """Read the Excel file inside the zip (cached as a pickle)."""
    if cache is not None and cache.exists():
        return pd.read_pickle(cache)
    with zipfile.ZipFile(zip_path) as zf, zf.open(config.DATA_MEMBER) as fh:
        df = pd.read_excel(fh, dtype=RAW_DTYPES)
    df["InvoiceNo"] = df["InvoiceNo"].astype(str).str.strip()
    df["StockCode"] = df["StockCode"].astype(str).str.strip()
    if cache is not None:
        cache.parent.mkdir(parents=True, exist_ok=True)
        df.to_pickle(cache)
    return df


def main() -> None:
    config.ensure_dirs()
    path = download()
    df = load_raw()
    print(f"downloaded {path} sha256 ok; rows={len(df)}")


if __name__ == "__main__":
    main()
