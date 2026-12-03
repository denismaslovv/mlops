"""Track reproducible training runs and compare their held-out RMSE."""

import argparse
import hashlib
import os
import subprocess
import tempfile
from pathlib import Path

import mlflow
import mlflow.pytorch
import torch

from pipeline import dataset, save, train

EXPERIMENT = "chem-synthetic-regression"


def configure() -> None:
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db"))
    mlflow.set_experiment(EXPERIMENT)


def tracked_train(lr=0.02, epochs=40, width=16, seed=42, batch_size=32):
    configure()
    params = dict(lr=lr, epochs=epochs, width=width, seed=seed, batch_size=batch_size)
    digest = hashlib.sha256()
    for subset in dataset(seed=seed):
        for tensor in subset.tensors:
            digest.update(tensor.numpy().tobytes())
    git = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True, check=False)
    with mlflow.start_run() as run:
        mlflow.log_params(params)
        mlflow.set_tags({"git_commit": git.stdout.strip() or "unknown", "data_sha256": digest.hexdigest()})
        model, metrics = train(**params, callback=lambda step, values: mlflow.log_metrics(values, step=step))
        mlflow.log_metrics(metrics)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "model.pt"
            save(model, path)
            mlflow.log_artifact(str(path), artifact_path="checkpoint")
        mlflow.pytorch.log_model(model, name="pytorch-model", code_paths=["pipeline.py"], input_example=torch.zeros(1, 3).numpy())
        return run.info.run_id, metrics


def compare():
    configure()
    runs = mlflow.search_runs(experiment_names=[EXPERIMENT], filter_string="attributes.status = 'FINISHED'", order_by=["metrics.rmse ASC"])
    columns = ["run_id", "params.lr", "params.width", "params.epochs", "metrics.rmse", "metrics.mae"]
    if runs.empty:
        print("No completed runs")
    else:
        print(runs.reindex(columns=columns).to_string(index=False))
    return runs


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--lr", type=float, default=0.02)
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--width", type=int, default=16)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--batch-size", type=int, default=32)
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--sweep", action="store_true")
    args = parser.parse_args()
    if args.compare:
        compare()
    elif args.sweep:
        for lr, width in [(0.001, 8), (0.01, 8), (0.02, 16), (0.05, 32)]:
            print(tracked_train(lr=lr, width=width, epochs=args.epochs, seed=args.seed, batch_size=args.batch_size))
        compare()
    else:
        print(tracked_train(args.lr, args.epochs, args.width, args.seed, args.batch_size))


if __name__ == "__main__":
    main()
