"""Checks each downloaded Keystone model on the GPU and compares the result with the CPU.

Run it in the container: docker exec keystone gpu-test
"""

import logging
import os
import sys
import time
from pathlib import Path

import numpy as np

from keystone.config import AccelerationConfig
from keystone.ort_runtime import CUDA_EP, create_onnx_session

logging.basicConfig(level=logging.WARNING, format="%(message)s")
root = Path(os.environ.get("KEYSTONE_STATE_DIR", "/data/state")) / "models"
models = [p for p in sorted(root.rglob("*.onnx")) if p.parts[len(root.parts)] in {"yolox", "face", "lpr"}]
if not models:
    sys.exit(f"No models in {root}. Start Keystone first and wait for the downloads.")

failed = 0
for path in models:
    gpu, _ = create_onnx_session(
        path, label=path.stem, acceleration=AccelerationConfig(provider="cuda"), allow_cuda=True
    )
    cpu, _ = create_onnx_session(path, label=f"{path.stem} cpu", threads=max(1, (os.cpu_count() or 2) // 2))
    node = gpu.get_inputs()[0]
    shape = [d if isinstance(d, int) else (1 if i == 0 else 640) for i, d in enumerate(node.shape)]
    data = np.random.default_rng(1).random(shape) * 255
    data = data.astype(np.uint8 if "uint8" in node.type else np.float32)
    times, outputs = [], []
    for session in (gpu, cpu):
        session.run(None, {node.name: data})
        started = time.perf_counter()
        for _ in range(5):
            out = session.run(None, {node.name: data})
        times.append((time.perf_counter() - started) * 200)
        outputs.append(out)
    diff = max(float(np.abs(a - b).max() / (np.abs(b).max() + 1e-9)) for a, b in zip(*outputs))
    good = gpu.provider == CUDA_EP and diff < 0.02
    failed += not good
    print(f"{'OK  ' if good else 'FAIL'} {path.name:28} {gpu.provider:22} GPU {times[0]:6.0f} ms  "
          f"CPU {times[1]:6.0f} ms  difference {diff:.4f}", flush=True)
    if gpu.fallback_reason:
        print(f"     {gpu.fallback_reason}")
sys.exit(1 if failed else 0)
