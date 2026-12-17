import torch
import torch.nn as nn

model = nn.Linear(784, 10).to("mps")  # move the model's knobs to the Mac GPU
images = torch.randn(4, 784).to("mps")  # created on the CPU (the default)

print("model on: ", next(model.parameters()).device)
print("images on:", images.device)
out = model(images)
print("out:", out.shape, out.device)
