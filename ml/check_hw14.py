"""Install, upgrade and roll back a local Helm release."""
import json

from ops_checks import (
    BASE, CTX, SEED, available, create_key, create_namespace, inspect, kube,
    prepare_images, record, rollout, run,
)

CHART = "helm/chem-serve"
RELEASE = "chem-demo"


def main():
    run("helm", "lint", CHART)
    run("helm", "lint", CHART, "-f", f"{CHART}/test-values.yaml")
    rendered = run("helm", "template", RELEASE, CHART, capture=True)
    assert "kind: Deployment" in rendered and "kind: PersistentVolumeClaim" in rendered
    prepare_images()
    ns = create_namespace("chem-hw14")

    def helm(*args, **kwargs):
        return run("helm", "--kube-context", CTX, "-n", ns, *args, **kwargs)

    images = ("--set-string", f"image={BASE}", "--set-string", f"seedImage={SEED}")
    try:
        create_key(ns, "chem-helm-key")
        helm("upgrade", "--install", RELEASE, CHART, *images, "--wait", "--timeout", "5m")
        rollout(ns, RELEASE)
        initial = inspect(ns, RELEASE)
        assert initial["version"] == "helm-v2" and initial["two_rows"] == 200
        assert available(ns, RELEASE) == 2

        helm("upgrade", RELEASE, CHART, "-f", f"{CHART}/test-values.yaml",
             *images, "--wait", "--timeout", "5m")
        rollout(ns, RELEASE)
        updated = inspect(ns, RELEASE)
        assert updated["version"] == "helm-test" and updated["two_rows"] == 422
        assert available(ns, RELEASE) == 1

        helm("rollback", RELEASE, "1", "--wait", "--timeout", "5m")
        rollout(ns, RELEASE)
        restored = inspect(ns, RELEASE)
        assert restored["version"] == "helm-v2" and restored["two_rows"] == 200
        assert available(ns, RELEASE) == 2
        assert initial["model_sha256"] == updated["model_sha256"] == restored["model_sha256"]
        history = json.loads(helm("history", RELEASE, "-o", "json", capture=True))
        record("hw14.json", {
            "lint": "passed", "initial": initial, "updated": updated, "rollback": restored,
            "replicas": [2, 1, 2], "history": history,
        })
    finally:
        kube("delete", "namespace", ns, "--wait=true", "--timeout=240s")


if __name__ == "__main__":
    main()
