"""Run from a client pod; record availability during rollout/rollback."""
import json
import time
import urllib.request

errors = 0
for _ in range(150):
    try:
        with urllib.request.urlopen("http://chem-serve/health", timeout=3) as response:
            print(json.loads(response.read()), flush=True)
    except OSError as exc:
        errors += 1
        print("ERROR", str(exc), flush=True)
    time.sleep(0.2)
print("errors:", errors, flush=True)
raise SystemExit(bool(errors))
