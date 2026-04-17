"""Embedding Server: persistent ONNX model via HTTP."""

from __future__ import annotations

import logging
import os
from pathlib import Path

import numpy as np
import onnxruntime as ort
import uvicorn
from fastapi import FastAPI
from pydantic import BaseModel
from transformers import AutoTokenizer

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

app = FastAPI(title="Knowledge Base Embedding Service")

# Global state
tokenizer = None
session = None


def resolve_model_path() -> str:
    """Resolve ONNX model path from cache."""
    # Try standard cache layout and hub layout
    possible_roots = [
        os.path.expanduser("~/.cache/huggingface/models--BAAI--bge-m3"),
        os.path.expanduser("~/.cache/huggingface/hub/models--BAAI--bge-m3"),
    ]
    
    for root in possible_roots:
        if os.path.exists(root):
            # HuggingFace stores files in snapshots/<hash>/
            # We need to find the snapshot dir
            try:
                # refs/main contains the hash
                ref_file = os.path.join(root, "refs", "main")
                if os.path.exists(ref_file):
                    with open(ref_file) as f:
                        snapshot_hash = f.read().strip()
                else:
                    # Fallback: find the snapshot directory
                    snapshots = os.listdir(os.path.join(root, "snapshots"))
                    snapshot_hash = snapshots[0]
                
                snap_path = os.path.join(root, "snapshots", snapshot_hash, "onnx")
                if os.path.exists(snap_path):
                    return snap_path
            except Exception:
                continue
    return ""


def load_model():
    global tokenizer, session
    model_dir = resolve_model_path()
    if not model_dir:
        raise RuntimeError("BGE-M3 ONNX model not found. Please run download first.")
    
    logger.info(f"Loading tokenizer from {model_dir}...")
    tokenizer = AutoTokenizer.from_pretrained(model_dir)
    
    logger.info(f"Loading ONNX model...")
    onnx_path = os.path.join(model_dir, "model.onnx")
    session = ort.InferenceSession(onnx_path, providers=["CPUExecutionProvider"])
    logger.info("Model loaded and ready.")


@app.on_event("startup")
async def startup():
    load_model()


class EncodeRequest(BaseModel):
    texts: list[str]


class EncodeResponse(BaseModel):
    vectors: list[list[float]]
    count: int


@app.post("/encode")
async def encode(req: EncodeRequest):
    if not req.texts:
        return EncodeResponse(vectors=[], count=0)

    inputs = tokenizer(
        req.texts,
        padding=True,
        truncation=True,
        max_length=512,
        return_tensors="np",
    )
    outputs = session.run(None, dict(inputs))
    # Mean pooling
    dense_embeddings = outputs[0].mean(axis=1)
    # L2 normalize
    norms = np.linalg.norm(dense_embeddings, axis=1, keepdims=True)
    normalized = (dense_embeddings / norms).tolist()

    return EncodeResponse(vectors=normalized, count=len(normalized))


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8765)
