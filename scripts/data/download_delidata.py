"""Download the original DeliData files, then merge them into one Parquet file.

Source: gkaradzhov/DeliData on Hugging Face (CC BY 4.0, Karadzhov et al., 2023).
Outputs:
    data/delidata/raw/                original files (500 TSVs, one per dialogue, plus README). Never edit;
                                      rebuild the Parquet from here if it gets corrupted.
    data/delidata/interim/delidata.parquet
                                      all TSVs merged; all rows and columns unchanged (no filtering or cleaning).

Usage (from repo root):
    conda activate if-collab
    python scripts/data/download_delidata.py
"""

from pathlib import Path

from datasets import load_dataset
from huggingface_hub import snapshot_download

REPO_ID = "gkaradzhov/DeliData"
REPO_ROOT = Path(__file__).resolve().parents[2]
DATASET_DIR = REPO_ROOT / "data" / "delidata"
RAW_DIR = DATASET_DIR / "raw"
PARQUET_PATH = DATASET_DIR / "interim" / "delidata.parquet"


def main() -> None:
    snapshot_download(REPO_ID, repo_type="dataset", local_dir=RAW_DIR, allow_patterns=["*.tsv", "README.md"])
    n_tsv = len(list(RAW_DIR.glob("*.tsv")))
    print(f"Downloaded {n_tsv} TSV files -> {RAW_DIR.relative_to(REPO_ROOT)}")

    # Build from the local copy with the same loader HF uses, so column types match the hub version.
    df = load_dataset(str(RAW_DIR))["train"].to_pandas()
    PARQUET_PATH.parent.mkdir(parents=True, exist_ok=True)
    df.to_parquet(PARQUET_PATH, index=False)
    print(f"Saved {len(df):,} rows, {df['group_id'].nunique()} dialogues -> {PARQUET_PATH.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    main()
