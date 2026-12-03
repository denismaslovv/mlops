import json
import time
from pathlib import Path

import psutil
import yaml
from torch.profiler import ProfilerActivity, profile

from pipeline import train


def main():
    params = yaml.safe_load(Path("params.yaml").read_text(encoding="utf-8"))
    process = psutil.Process()
    rss = [process.memory_info().rss]
    started = time.perf_counter()
    with profile(activities=[ProfilerActivity.CPU], profile_memory=True, record_shapes=True) as prof:
        train(**params, callback=lambda *_: rss.append(process.memory_info().rss))
    metrics = {"profile_seconds": time.perf_counter() - started, "sampled_peak_rss_mb": max(rss) / 1024**2}
    output = Path("artifacts")
    output.mkdir(exist_ok=True)
    (output / "profile.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    (output / "profile.txt").write_text(prof.key_averages().table(sort_by="self_cpu_time_total", row_limit=15), encoding="utf-8")
    prof.export_chrome_trace(str(output / "trace.json"))
    print(metrics)


if __name__ == "__main__":
    main()
