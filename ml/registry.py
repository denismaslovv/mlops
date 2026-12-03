"""Register an exported candidate and promote it when its RMSE improves."""

import argparse
from pathlib import Path
import tempfile

import mlflow
import mlflow.onnx
import onnx
import numpy as np
from mlflow import MlflowClient
from mlflow.exceptions import MlflowException

from export_model import export
from pipeline import load
from track import EXPERIMENT, configure

NAME = "chem-synthetic-regressor"


def register(run_id=None):
    configure()
    client = MlflowClient()
    if run_id is None:
        runs = mlflow.search_runs(experiment_names=[EXPERIMENT], filter_string="attributes.status = 'FINISHED'", order_by=["metrics.rmse ASC"], max_results=1)
        if runs.empty:
            raise RuntimeError("Run track.py first")
        run_id = runs.iloc[0]["run_id"]
    run = client.get_run(run_id)
    rmse = run.data.metrics["rmse"]
    with tempfile.TemporaryDirectory() as directory:
        checkpoint = mlflow.artifacts.download_artifacts(run_id=run_id, artifact_path="checkpoint/model.pt", dst_path=directory)
        path = Path("artifacts/model.onnx")
        parity = export(load(Path(checkpoint)), path, int(run.data.params["seed"]))
        with mlflow.start_run(run_id=run_id):
            mlflow.log_metric("onnx_max_abs_error", parity)
            mlflow.log_artifact(str(path), artifact_path="onnx")
            info = mlflow.onnx.log_model(onnx.load(str(path)), name="onnx-model", input_example=np.zeros((1, 3), dtype=np.float32), save_as_external_data=False)
            version = mlflow.register_model(info.model_uri, NAME)
    client.set_model_version_tag(NAME, version.version, "rmse", str(rmse))
    client.set_model_version_tag(NAME, version.version, "source_run", run_id)
    try:
        current = client.get_model_version_by_alias(NAME, "champion")
        best_rmse = float(current.tags["rmse"])
    except MlflowException:
        best_rmse = float("inf")
    if rmse <= best_rmse:
        client.set_registered_model_alias(NAME, "champion", version.version)
    print("registered", version.version, "champion", client.get_model_version_by_alias(NAME, "champion").version)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--run-id")
    register(p.parse_args().run_id)


if __name__ == "__main__":
    main()
