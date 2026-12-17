"""Local Kubernetes smoke checks; use only a disposable namespace."""
import json
import os
import subprocess
import tempfile
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLUSTER = "chem-mlops"
CTX = "kind-" + CLUSTER
BASE = "chem-hw-check:base"
SEED = "chem-hw-check:seed"


def run(*args, capture=False, input_text=None, timeout=900):
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    proc = subprocess.run(
        list(args), cwd=ROOT, env=env, check=False, text=True,
        encoding="utf-8", errors="replace", input=input_text,
        stdout=subprocess.PIPE if capture else None, timeout=timeout,
    )
    if proc.returncode:
        if capture and proc.stdout:
            print(proc.stdout[-8000:])
        raise subprocess.CalledProcessError(proc.returncode, list(args))
    return proc.stdout.strip() if capture else ""


def kube(*args, **kwargs):
    return run("kubectl", "--context", CTX, *args, **kwargs)


def prepare_images():
    # Validate target first. Never operate on the currently selected context.
    kube("get", "nodes")
    run("docker", "build", "-f", "docker/Dockerfile.serve", "-t", BASE, ".")
    with tempfile.TemporaryDirectory() as tmp:
        directory = Path(tmp)
        run("uv", "run", "--locked", "python", "export_model.py",
            "--out", str(directory / "model.onnx"))
        (directory / "Dockerfile").write_text(
            f"FROM {BASE}\nCOPY model.onnx /models/model.onnx\n", encoding="utf-8"
        )
        run("docker", "build", "-t", SEED, str(directory))
    run("kind", "load", "docker-image", BASE, SEED, "--name", CLUSTER)


def create_namespace(prefix):
    ns = f"{prefix}-{uuid.uuid4().hex[:8]}"
    kube("create", "namespace", ns)
    return ns


def create_key(ns, name):
    # Pass the Secret via stdin (not command line), and do not log it.
    secret = {
        "apiVersion": "v1", "kind": "Secret",
        "metadata": {"name": name, "namespace": ns},
        "stringData": {"api-key": uuid.uuid4().hex},
    }
    kube("create", "-f", "-", input_text=json.dumps(secret))


def rollout(ns, deploy):
    kube("-n", ns, "rollout", "status", f"deployment/{deploy}", "--timeout=240s")


def inspect(ns, deploy):
    # HTTP from inside the container avoids port-forward races on Windows.
    code = """
import hashlib, json, urllib.request, urllib.error
from pathlib import Path
key = Path('/run/secrets/api-key').read_text().strip()
def request(path, data=None, auth=False):
    headers = {'Content-Type': 'application/json'}
    if auth:
        headers['X-API-Key'] = key
    req = urllib.request.Request('http://127.0.0.1:8000' + path,
        data=None if data is None else json.dumps(data).encode(), headers=headers)
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            return resp.status, json.load(resp)
    except urllib.error.HTTPError as err:
        return err.code, json.load(err)
health, health_body = request('/health')
no_key, _ = request('/predict', {'features': [[0,0,0]]})
with_key, pred = request('/predict', {'features': [[0,0,0]]}, True)
batch, _ = request('/predict', {'features': [[0,0,0],[1,1,1]]}, True)
print(json.dumps({'health': health, 'version': health_body['version'],
    'without_key': no_key, 'with_key': with_key, 'two_rows': batch,
    'predictions': pred['predictions'],
    'model_sha256': hashlib.sha256(Path('/models/model.onnx').read_bytes()).hexdigest()}))
"""
    output = kube("-n", ns, "exec", f"deployment/{deploy}", "-c", "serve",
                  "--", "python", "-c", code, capture=True)
    result = json.loads(output)
    assert result["health"] == 200 and result["without_key"] == 401
    assert result["with_key"] == 200 and len(result["predictions"]) == 1
    return result


def available(ns, deploy):
    obj = json.loads(kube("-n", ns, "get", "deployment", deploy, "-o", "json", capture=True))
    return obj["status"].get("availableReplicas", 0)


def wait_for_quota(ns, timeout=90):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        obj = json.loads(kube("-n", ns, "get", "events", "--field-selector",
                              "reason=FailedCreate", "-o", "json", capture=True))
        for item in obj["items"]:
            if "exceeded quota" in item.get("message", ""):
                return item["message"]
        time.sleep(3)
    raise RuntimeError("No quota rejection found")


def record(filename, data):
    path = ROOT / "results" / filename
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Saved {path}")
