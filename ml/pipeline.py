"""Small synthetic chemistry regression example (not an empirical model)."""

import argparse
from collections.abc import Callable
from pathlib import Path

import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset


def dataset(n: int = 256, seed: int = 42) -> tuple[TensorDataset, TensorDataset]:
    if n < 10:
        raise ValueError("At least ten samples are required")
    g = torch.Generator().manual_seed(seed)
    x = torch.rand(n, 3, generator=g) * 2 - 1
    y = (2 * x[:, 0] - x[:, 1] + 0.5 * x[:, 2]).unsqueeze(1)
    y += 0.03 * torch.randn(n, 1, generator=g)
    cut = int(n * 0.8)
    return TensorDataset(x[:cut], y[:cut]), TensorDataset(x[cut:], y[cut:])


class Model(nn.Module):
    def __init__(self, width: int = 16) -> None:
        super().__init__()
        self.net = nn.Sequential(nn.Linear(3, width), nn.Tanh(), nn.Linear(width, 1))

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.net(x)


def train_epoch(model: Model, loader: DataLoader, optimizer: torch.optim.Optimizer) -> float:
    model.train()
    total = 0.0
    count = 0
    for x, y in loader:
        optimizer.zero_grad()
        loss = nn.functional.mse_loss(model(x), y)
        loss.backward()
        optimizer.step()
        total += loss.item() * len(x)
        count += len(x)
    return total / count


@torch.no_grad()
def evaluate(model: Model, data: TensorDataset) -> dict[str, float]:
    model.eval()
    x, y = data.tensors
    residual = model(x) - y
    mse = residual.square().mean().item()
    return {"mse": mse, "rmse": mse**0.5, "mae": residual.abs().mean().item()}


def train(
    lr: float = 0.02,
    epochs: int = 40,
    width: int = 16,
    seed: int = 42,
    batch_size: int = 32,
    callback: Callable[[int, dict[str, float]], None] | None = None,
) -> tuple[Model, dict[str, float]]:
    if min(lr, epochs, width, batch_size) <= 0:
        raise ValueError("Training settings must be positive")
    torch.manual_seed(seed)
    train_data, test_data = dataset(seed=seed)
    loader = DataLoader(
        train_data, batch_size=batch_size, shuffle=True,
        generator=torch.Generator().manual_seed(seed),
    )
    model = Model(width)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    for epoch in range(epochs):
        loss = train_epoch(model, loader, optimizer)
        if callback is not None:
            callback(epoch, {"train_loss": loss, **evaluate(model, test_data)})
    return model, evaluate(model, test_data)


def save(model: Model, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    torch.save({"width": model.net[0].out_features, "state": model.state_dict()}, path)


def load(path: Path) -> Model:
    checkpoint = torch.load(path, map_location="cpu", weights_only=True)
    model = Model(checkpoint["width"])
    model.load_state_dict(checkpoint["state"])
    return model.eval()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--lr", type=float, default=0.02)
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--width", type=int, default=16)
    parser.add_argument("--output", type=Path, default=Path("artifacts/model.pt"))
    args = parser.parse_args()
    model, metrics = train(lr=args.lr, epochs=args.epochs, width=args.width)
    save(model, args.output)
    print(metrics)


if __name__ == "__main__":
    main()
