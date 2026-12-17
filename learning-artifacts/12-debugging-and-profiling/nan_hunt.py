import torch

for step in range(1, 11):
    x = torch.tensor([1.0, 2.0, float(step - 7)])
    loss = (x / x).mean()
    print(f"step {step}: loss={loss.item():.4f}")

    if torch.isnan(loss):
        breakpoint()
