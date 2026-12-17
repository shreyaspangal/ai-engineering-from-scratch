import torch
import torch.nn as nn

model = nn.Sequential(nn.Linear(784, 256), nn.ReLU(), nn.Linear(256, 10))

images = torch.randn(4, 28, 28)  # 4 images, still 28x28 grids
images = images.reshape(4, 784)  # flatten each 28x28 grid into one row of 784
print("images:", images.shape)
out = model(images)
print("out:", out.shape)
