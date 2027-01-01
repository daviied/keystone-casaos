"""Keystone side of the GPU worker for Maxwell GPUs (see gpu_worker.py).

``WorkerSession`` has the parts of ``onnxruntime.InferenceSession`` that Keystone
uses. Each error is raised to Keystone, which then uses the CPU and tries the GPU
again later.
"""

from __future__ import annotations

import json
import logging
import os
import select
import struct
import subprocess
import threading
import time
import weakref
from types import SimpleNamespace
from typing import Any

LOG = logging.getLogger("keystone.gpu_bridge")
# The first call loads the CUDA libraries, which can be slow on an old disk.
TIMEOUT_S = float(os.environ.get("KEYSTONE_GPU_WORKER_TIMEOUT", "120"))


def enabled() -> bool:
    return bool(os.environ.get("KEYSTONE_GPU_WORKER"))


class _Worker:
    def __init__(self) -> None:
        env = dict(os.environ)
        env["LD_LIBRARY_PATH"] = os.environ.get("KEYSTONE_GPU_WORKER_LIBS", "")
        for name in ("PYTHONPATH", "PYTHONHOME", "PGPASSWORD"):
            env.pop(name, None)
        self.process = subprocess.Popen(
            os.environ["KEYSTONE_GPU_WORKER"].split(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            env=env, bufsize=0,
        )
        self.pending_close: list[int] = []
        LOG.info("Started the GPU worker (pid %d)", self.process.pid)

    @property
    def alive(self) -> bool:
        return self.process.poll() is None

    def _read(self, size: int, deadline: float) -> bytearray:
        fd = self.process.stdout.fileno()
        data = bytearray(size)
        view = memoryview(data)
        done = 0
        while done < size:
            wait = deadline - time.monotonic()
            if wait <= 0 or not select.select([fd], [], [], wait)[0]:
                raise TimeoutError(f"the GPU worker did not answer in {TIMEOUT_S:.0f} s")
            count = os.readv(fd, [view[done:]])
            if not count:
                raise RuntimeError("the GPU worker stopped")
            done += count
        return data

    def _write(self, data: Any) -> None:
        view = memoryview(data).cast("B") if len(data) else b""
        while len(view):
            view = view[self.process.stdin.write(view):]

    def call(self, header: dict[str, Any], tensors: dict[str, Any]) -> tuple[dict[str, Any], list[Any]]:
        import numpy as np

        arrays = {name: np.ascontiguousarray(value) for name, value in tensors.items()}
        close, self.pending_close = self.pending_close, []
        header = {**header, "close": close, "tensors": [
            {"name": n, "dtype": a.dtype.str, "shape": list(np.shape(tensors[n])), "size": a.nbytes}
            for n, a in arrays.items()
        ]}
        raw = json.dumps(header).encode()
        try:
            self._write(struct.pack("<I", len(raw)) + raw)
            for array in arrays.values():
                self._write(array.tobytes())
            deadline = time.monotonic() + TIMEOUT_S
            size = struct.unpack("<I", self._read(4, deadline))[0]
            reply = json.loads(bytes(self._read(size, deadline)))
            outputs = [
                np.frombuffer(self._read(t["size"], deadline), dtype=t["dtype"]).reshape(t["shape"])
                for t in reply["tensors"]
            ]
        except BaseException:
            # The message stream is not usable after a partial read or write.
            self.process.kill()
            self.process.wait()
            raise
        if "error" in reply:
            raise RuntimeError(reply["error"])
        return reply, outputs


_LOCK = threading.Lock()  # One request at a time: all models share one small GPU.
_worker: _Worker | None = None


class WorkerSession:
    """An ONNX session that runs in the GPU worker."""

    def __init__(self, path: str, threads: int, providers: list[str], options: list[dict[str, str]]) -> None:
        global _worker
        with _LOCK:
            if _worker is None or not _worker.alive:
                _worker = _Worker()
            self._worker = _worker
            reply, _ = _worker.call(
                {"op": "load", "path": os.path.abspath(path), "threads": threads,
                 "providers": providers, "options": options}, {},
            )
        self._id = reply["session"]
        self._providers = reply["providers"]
        self._inputs = [SimpleNamespace(**node) for node in reply["inputs"]]
        self._outputs = [SimpleNamespace(**node) for node in reply["outputs"]]
        # The worker frees the model with the next request.
        self._finalizer = weakref.finalize(self, _close_later, self._worker, self._id)

    def run(self, output_names: list[str] | None, input_feed: dict[str, Any], run_options: Any = None) -> list[Any]:
        with _LOCK:
            if not self._worker.alive:
                raise RuntimeError("the GPU worker stopped")
            return self._worker.call(
                {"op": "run", "session": self._id, "outputs": list(output_names or [])}, input_feed
            )[1]

    def get_inputs(self) -> list[Any]:
        return self._inputs

    def get_outputs(self) -> list[Any]:
        return self._outputs

    def get_providers(self) -> list[str]:
        return self._providers

    def disable_fallback(self) -> None:
        """The worker already did this."""


def _close_later(worker: _Worker, session_id: int) -> None:
    worker.pending_close.append(session_id)
