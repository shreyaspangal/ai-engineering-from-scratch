"""Exercise 3: tiny Flask API that reports the container's torch setup."""
import torch
from flask import Flask, jsonify

app = Flask(__name__)


@app.get("/")
def info():
    return jsonify(torch=torch.__version__, cuda=torch.cuda.is_available(),
                   matmul=torch.ones(2, 2).matmul(torch.ones(2, 2)).tolist())


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)  # 0.0.0.0, not localhost, or -p can't reach it
