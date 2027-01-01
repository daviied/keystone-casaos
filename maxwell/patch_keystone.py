"""Connects Keystone's ONNX session factory to the GPU worker. Stops the build if Keystone changed."""

import sys
from pathlib import Path

target = Path(sys.argv[1])
source = target.read_text()
EDITS = [
    (
        "        return tuple(ort.get_available_providers() or ())\n",
        "        found = tuple(ort.get_available_providers() or ())\n"
        "        return (*found, CUDA_EP) if gpu_bridge.enabled() else found\n",
    ),
    (
        "    available = list(ort.get_available_providers() or ())\n    requested_provider = CPU_EP\n",
        "    available = list(ort.get_available_providers() or ())\n"
        "    if gpu_bridge.enabled():\n        available.append(CUDA_EP)\n"
        "    requested_provider = CPU_EP\n",
    ),
    (
        "                session = _cached_session(\n"
        "                    ort, Path(model_path), n_threads, graph_cache_dir, allow_spinning=allow_spinning,\n"
        "                    providers=[ep, CPU_EP],\n"
        "                    provider_options=[options(), {}],\n"
        "                )\n",
        "                session = gpu_bridge.WorkerSession(\n"
        "                    path_str, n_threads, [ep, CPU_EP], [options(), {}]\n"
        "                ) if ep == CUDA_EP and gpu_bridge.enabled() else _cached_session(\n"
        "                    ort, Path(model_path), n_threads, graph_cache_dir, allow_spinning=allow_spinning,\n"
        "                    providers=[ep, CPU_EP],\n"
        "                    provider_options=[options(), {}],\n"
        "                )\n",
    ),
    ('CUDA_EP = "CUDAExecutionProvider"\n', 'CUDA_EP = "CUDAExecutionProvider"\n\nfrom . import gpu_bridge  # noqa: E402 - Maxwell GPU worker\n'),
]
for old, new in EDITS:
    if source.count(old) != 1:
        sys.exit(f"Keystone changed; update patch_keystone.py. Not found one time:\n{old}")
    source = source.replace(old, new)
target.write_text(source)
print(f"Patched {target}")
