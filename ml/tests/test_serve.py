import pytest

pytest.importorskip("onnx")
pytest.importorskip("onnxruntime")
pytest.importorskip("fastapi")
pytest.importorskip("httpx")

@pytest.mark.integration
def test_onnx_service(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    from export_model import export
    from pipeline import train
    from serve import app

    model, _ = train(epochs=3)
    path = tmp_path / "model.onnx"
    export(model, path)
    monkeypatch.setenv("MODEL_PATH", str(path))
    monkeypatch.setenv("MAX_BATCH", "1")
    monkeypatch.delenv("API_KEY_FILE", raising=False)
    monkeypatch.setenv("API_KEY", "test-key")
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        payload = {"features": [[0.1, 0.2, 0.3]]}
        assert client.post("/predict", json=payload).status_code == 401
        headers = {"X-API-Key": "test-key"}
        response = client.post("/predict", json=payload, headers=headers)
        assert response.status_code == 200
        assert len(response.json()["predictions"]) == 1
        assert client.post("/predict", json={"features": [[1, 2]]}, headers=headers).status_code == 422
        assert client.post("/predict", json={"features": [[1, 2, 3]] * 2}, headers=headers).status_code == 422
