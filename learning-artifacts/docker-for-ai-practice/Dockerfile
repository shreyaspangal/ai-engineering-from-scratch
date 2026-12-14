FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1

RUN apt-get update && apt-get install -y --no-install-recommends git curl \
    && rm -rf /var/lib/apt/lists/*
RUN pip install torch==2.6.0 torchvision==0.21.0 torchaudio==2.6.0 \
    --index-url https://download.pytorch.org/whl/cpu
RUN pip install numpy pandas scikit-learn matplotlib jupyter \
    transformers datasets accelerate safetensors
RUN pip install flask

WORKDIR /workspace
VOLUME ["/workspace", "/models"]
EXPOSE 8888 5000
CMD ["python"]