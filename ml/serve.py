"""ONNX-only HTTP inference service."""

import hmac
import os
from contextlib import asynccontextmanager
from pathlib import Path

import numpy as np
import onnxruntime as ort
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel


@asynccontextmanager
async def lifespan(app: FastAPI):
    path = Path(os.getenv("MODEL_PATH", "/models/model.onnx"))
    app.state.session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
    yield


app = FastAPI(title="Chem regression demo", lifespan=lifespan)


class Request(BaseModel):
    features: list[list[float]]


def api_key():
    file = os.getenv("API_KEY_FILE")
    return Path(file).read_text(encoding="utf-8").strip() if file else os.getenv("API_KEY", "")


@app.get("/health")
def health():
    return {"status": "ok", "version": os.getenv("MODEL_VERSION", "local")}


@app.post("/predict")
def predict(payload: Request, x_api_key: str = Header(default="")):
    key = api_key()
    if key and not hmac.compare_digest(x_api_key.encode(), key.encode()):
        raise HTTPException(401, "Invalid API key")
    if not payload.features or len(payload.features) > int(os.getenv("MAX_BATCH", "256")):
        raise HTTPException(422, "Invalid batch size")
    if any(len(row) != 3 for row in payload.features):
        raise HTTPException(422, "Expected three features per row")
    x = np.asarray(payload.features, dtype=np.float32)
    if not np.isfinite(x).all():
        raise HTTPException(422, "Features must be finite")
    y = app.state.session.run(None, {"features": x})[0]
    return {"predictions": y.ravel().tolist()}
