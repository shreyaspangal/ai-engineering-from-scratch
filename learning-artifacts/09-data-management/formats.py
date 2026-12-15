import os
from pathlib import Path

from datasets import load_dataset

dataset = load_dataset("stanfordnlp/imdb", split="train")

out_dir = Path(__file__).parent / "data"
os.makedirs(out_dir, exist_ok=True)

dataset.to_csv(f"{out_dir}/imdb_train.csv")
dataset.to_json(f"{out_dir}/imdb_train.json")
dataset.to_parquet(f"{out_dir}/imdb_train.parquet")

for name in ["imdb_train.csv", "imdb_train.json", "imdb_train.parquet"]:
    size_mb = os.path.getsize(f"{out_dir}/{name}") / 1_000_000
    print(f"{name:22} {size_mb:6.1f} MB")
