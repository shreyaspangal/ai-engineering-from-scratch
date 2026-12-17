import torch
import torch.nn as nn


def load_batch():
    # builds 64 images one number at a time, in plain Python
    return torch.tensor([[float(i % 7) for i in range(784)] for _ in range(64)])


def train_step(model, batch):
    return model(batch).sum()


model = nn.Sequential(nn.Linear(784, 256), nn.ReLU(), nn.Linear(256, 10))
for step in range(50):
    batch = load_batch()
    train_step(model, batch)
print("done")
