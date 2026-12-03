"""Export PyTorch model to ONNX and verify numerical parity on held-out data."""

import argparse
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch

from pipeline import dataset, load, train


def export(model, out: Path, seed: int = 42):
    out.parent.mkdir(parents=True, exist_ok=True)
    model.eval()
    torch.onnx.export(model, torch.zeros(1, 3), str(out), input_names=["features"], output_names=["prediction"], dynamic_axes={"features": {0: "batch"}, "prediction": {0: "batch"}}, opset_version=17, dynamo=False)
    onnx.checker.check_model(str(out))
    x = dataset(seed=seed)[1].tensors[0]
    with torch.no_grad():
        expected = model(x).numpy()
    actual = ort.InferenceSession(str(out), providers=["CPUExecutionProvider"]).run(None, {"features": x.numpy()})[0]
    np.testing.assert_allclose(actual, expected, rtol=1e-4, atol=1e-5)
    error = float(np.max(np.abs(actual - expected)))
    print(f"ONNX: {out}; max absolute difference: {error:.8g}")
    return error


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--checkpoint", type=Path)
    p.add_argument("--out", type=Path, default=Path("artifacts/model.onnx"))
    p.add_argument("--lr", type=float, default=0.02)
    p.add_argument("--width", type=int, default=16)
    p.add_argument("--epochs", type=int, default=40)
    args = p.parse_args()
    model = load(args.checkpoint) if args.checkpoint else train(lr=args.lr, width=args.width, epochs=args.epochs)[0]
    export(model, args.out)


if __name__ == "__main__":
    main()
