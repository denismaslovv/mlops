import os

import mlflow
import mlflow.pyfunc
import numpy as np


def main():
    mlflow.set_tracking_uri(os.environ.get("MLFLOW_TRACKING_URI", "sqlite:///mlflow.db"))
    model = mlflow.pyfunc.load_model("models:/chem-synthetic-regressor@champion")
    print(model.predict(np.array([[0.1, 0.2, 0.3], [0.0, 0.0, 0.0]], dtype=np.float32)))


if __name__ == "__main__":
    main()
