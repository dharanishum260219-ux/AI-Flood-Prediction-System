"""Compatibility entry point for training the maintained dataset XGBoost models.

The canonical pipeline validates the source labels and trains both targets
with chronological splits. It never invents labels from measurements.
"""
from backend.train_model import train_models


def train():
    return train_models()


if __name__ == "__main__":
    train()
