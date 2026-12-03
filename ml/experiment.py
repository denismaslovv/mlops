import json
from pathlib import Path

import yaml

from track import tracked_train


def main():
    params = yaml.safe_load(Path("params.yaml").read_text(encoding="utf-8"))
    run_id, metrics = tracked_train(**params)
    output = Path("artifacts")
    output.mkdir(exist_ok=True)
    (output / "metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (output / "run_id.txt").write_text(run_id, encoding="utf-8")
    print(run_id, metrics)


if __name__ == "__main__":
    main()
