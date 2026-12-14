# Mac (Apple Silicon) variant of phases/00-setup-and-tooling/07-docker-for-ai/code/Dockerfile.
# Native linux/arm64, CPU-only: Docker on macOS cannot reach the Apple GPU (MPS),
# so CUDA images only add size and x86 emulation. Same Python + torch version.
ARG BASE=python:3.12-slim
FROM ${BASE}

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends git curl \
    && rm -rf /var/lib/apt/lists/*

# CPU wheels: the cu124 wheels exist only for x86_64.
RUN pip install torch==2.6.0 torchvision==0.21.0 torchaudio==2.6.0 \
    --index-url https://download.pytorch.org/whl/cpu

RUN pip install numpy pandas scikit-learn matplotlib jupyter \
    transformers datasets accelerate safetensors

# Exercise 3
RUN pip install flask

WORKDIR /workspace
VOLUME ["/workspace", "/models"]
EXPOSE 8888 5000
CMD ["python"]
