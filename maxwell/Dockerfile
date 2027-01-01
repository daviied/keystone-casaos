# Keystone with a GPU worker for old NVIDIA GPUs (Maxwell, such as Quadro M1200).
# Changes to Keystone (Apache-2.0, https://github.com/seeARMS/keystone): gpu_bridge.py is
# added and ort_runtime.py is patched. Not made or supported by the Keystone project.
FROM ghcr.io/astral-sh/uv:0.9.18 AS uv

FROM ghcr.io/seearms/keystone-aio:0.1.15
COPY --from=uv /uv /usr/local/bin/uv
COPY requirements.txt clear_execstack.py gpu_worker.py gpu_bridge.py patch_keystone.py gpu_test.py check_libs.py /opt/gpu-worker/
# ONNX Runtime 1.14.1 has no package for Keystone's Python 3.12, so the worker has Python 3.10.
RUN export UV_PYTHON_INSTALL_DIR=/opt/python UV_NO_CACHE=1 \
    && uv venv --python 3.10 /opt/gpu-worker/venv \
    && uv pip install --python /opt/gpu-worker/venv/bin/python --only-binary :all: -r /opt/gpu-worker/requirements.txt \
    && python3 /opt/gpu-worker/clear_execstack.py /opt/gpu-worker/venv \
    && rm /usr/local/bin/uv \
    && package="$(python3 -c 'import keystone, pathlib; print(pathlib.Path(keystone.__file__).parent)')" \
    && cp /opt/gpu-worker/gpu_bridge.py "$package/" \
    && python3 /opt/gpu-worker/patch_keystone.py "$package/ort_runtime.py" \
    && printf '#!/bin/sh\nexec setpriv --reuid=keystone --regid=keystone --init-groups -- python3 /opt/gpu-worker/gpu_test.py\n' > /usr/local/bin/gpu-test \
    && chmod 755 /usr/local/bin/gpu-test \
    && python3 -c 'import keystone.ort_runtime'
ENV KEYSTONE_GPU_WORKER="/opt/gpu-worker/venv/bin/python /opt/gpu-worker/gpu_worker.py" \
    KEYSTONE_GPU_WORKER_LIBS=/opt/gpu-worker/venv/lib/python3.10/site-packages/nvidia/cudnn/lib:/opt/gpu-worker/venv/lib/python3.10/site-packages/nvidia/cublas/lib:/opt/gpu-worker/venv/lib/python3.10/site-packages/nvidia/cufft/lib:/opt/gpu-worker/venv/lib/python3.10/site-packages/nvidia/curand/lib:/opt/gpu-worker/venv/lib/python3.10/site-packages/nvidia/cuda_runtime/lib \
    NVIDIA_DRIVER_CAPABILITIES=compute,utility \
    NVIDIA_VISIBLE_DEVICES=all
# Stops the build if the GPU libraries do not load together. This needs no GPU.
RUN setpriv --reuid=keystone --regid=keystone --init-groups -- \
    env LD_LIBRARY_PATH="$KEYSTONE_GPU_WORKER_LIBS" /opt/gpu-worker/venv/bin/python /opt/gpu-worker/check_libs.py
