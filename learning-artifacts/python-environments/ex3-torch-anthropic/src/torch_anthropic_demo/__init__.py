"""Imports both dependencies to prove the environment resolves them."""
import anthropic
import torch


def versions() -> dict[str, str]:
    return {"torch": torch.__version__, "anthropic": anthropic.__version__}
