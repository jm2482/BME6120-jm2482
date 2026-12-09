#!/usr/bin/env python3
"""Download the public Moore et al. cfRNA inputs outside this Git repository.

Run with: python3 download_moore_inputs.py
The default destination is a sibling directory named Moore_cfRNA_inputs.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import shutil
import sys
import tempfile
import urllib.request
from pathlib import Path


REPO_URL = "https://github.com/ohsu-cedar-comp-hub/2024_ngolab_cfRNA"
RAW_BASE = "https://raw.githubusercontent.com/ohsu-cedar-comp-hub/2024_ngolab_cfRNA/main/Analysis_Scripts"
FILES = {
    "pdac_genecount.csv.gz": f"{RAW_BASE}/pdac_genecount.csv.gz",
    "normalized_pdac_genecount.csv.gz": f"{RAW_BASE}/normalized_pdac_genecount.csv.gz",
    "pdac_meta.csv": f"{RAW_BASE}/pdac_meta.csv",
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def validate_csv(path: Path, compressed: bool) -> None:
    opener = gzip.open if compressed else open
    with opener(path, "rb") as stream:
        while stream.read(1024 * 1024):
            pass
    with opener(path, "rt", encoding="utf-8-sig", newline="") as stream:
        rows = csv.reader(stream)
        header = next(rows, None)
        first_row = next(rows, None)
    if not header or not first_row:
        raise ValueError(f"{path.name}: CSV has no header or data row")


def download(url: str, destination: Path) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as temp:
        temp_path = Path(temp.name)
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "Moore-reproducibility-assignment"})
        with urllib.request.urlopen(request, timeout=60) as response, temp_path.open("wb") as output:
            shutil.copyfileobj(response, output)
        validate_csv(temp_path, compressed=destination.name.endswith(".gz"))
        temp_path.replace(destination)
    finally:
        temp_path.unlink(missing_ok=True)


def main() -> int:
    repo_root = Path(__file__).resolve().parent
    default_destination = repo_root.parent / "Moore_cfRNA_inputs"
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dest", type=Path, default=default_destination,
                        help=f"output directory outside the Git repository (default: {default_destination})")
    args = parser.parse_args()
    destination = args.dest.expanduser().resolve()
    if destination == repo_root or repo_root in destination.parents:
        parser.error(f"destination must be outside the Git repository: {repo_root}")

    print(f"Source repository: {REPO_URL}")
    for filename, url in FILES.items():
        target = destination / filename
        download(url, target)
        print(f"Downloaded and validated: {target} (sha256 {sha256(target)})")
    print("No FASTQ, SRA, or EGA data are requested by this script.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception as error:
        print(f"Download/validation failed: {error}", file=sys.stderr)
        raise SystemExit(1)
