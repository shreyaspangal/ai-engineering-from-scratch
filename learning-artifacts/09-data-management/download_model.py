from huggingface_hub import hf_hub_download, snapshot_download

# 1. One small file
config_path = hf_hub_download(
    repo_id="sentence-transformers/all-MiniLM-L6-v2",
    filename="config.json",
)
print(f"Config cached at: {config_path}")

# 2. Only the files PyTorch needs
model_dir = snapshot_download(
    "sentence-transformers/all-MiniLM-L6-v2",
    allow_patterns=["*.json", "*.txt", "model.safetensors"],
)
print(f"Model folder: {model_dir}")
