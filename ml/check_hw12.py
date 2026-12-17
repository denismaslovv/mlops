"""Repeat HW11 configuration checks in a fresh namespace."""
import json

from ops_checks import (
    BASE, SEED, available, create_key, create_namespace, inspect, kube,
    prepare_images, record, rollout, wait_for_quota,
)


def main():
    prepare_images()
    ns = create_namespace("chem-hw12")
    try:
        create_key(ns, "serve-secret")
        manifest = kube("kustomize", "k8s/hw11", capture=True)
        manifest = manifest.replace("chem-mlops", ns)
        manifest = manifest.replace("chem-serve:base", BASE).replace("chem-serve:v2", SEED)
        kube("apply", "-f", "-", input_text=manifest)
        rollout(ns, "chem-serve")
        before = inspect(ns, "chem-serve")
        assert before["two_rows"] == 200

        kube("-n", ns, "patch", "configmap", "serve-config", "--type=merge",
             "-p", json.dumps({"data": {"MAX_BATCH": "1", "MODEL_VERSION": "hw12"}}))
        kube("-n", ns, "rollout", "restart", "deployment/chem-serve")
        rollout(ns, "chem-serve")
        after = inspect(ns, "chem-serve")
        assert after["two_rows"] == 422 and after["version"] == "hw12"

        pvc_before = json.loads(kube("-n", ns, "get", "pvc", "chem-model", "-o", "json", capture=True))
        kube("-n", ns, "delete", "pod", "-l", "app=chem-serve", "--timeout=180s")
        rollout(ns, "chem-serve")
        recreated = inspect(ns, "chem-serve")
        pvc_after = json.loads(kube("-n", ns, "get", "pvc", "chem-model", "-o", "json", capture=True))
        assert pvc_after["status"]["phase"] == "Bound"
        assert pvc_before["spec"]["volumeName"] == pvc_after["spec"]["volumeName"]
        assert before["model_sha256"] == after["model_sha256"] == recreated["model_sha256"]

        kube("-n", ns, "scale", "deployment/chem-serve", "--replicas=5")
        rejected = wait_for_quota(ns)
        kube("-n", ns, "scale", "deployment/chem-serve", "--replicas=4")
        rollout(ns, "chem-serve")
        assert available(ns, "chem-serve") == 4
        record("hw12.json", {
            "initial": before, "config_changed": after, "after_pod_recreation": recreated,
            "pvc_phase": pvc_after["status"]["phase"], "same_pv": True,
            "available_replicas": 4, "requested_replicas": 5, "quota_rejection": rejected,
        })
    finally:
        kube("delete", "namespace", ns, "--wait=true", "--timeout=240s")


if __name__ == "__main__":
    main()
