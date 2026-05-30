"""
ComfyUI custom-node shim that exposes a bundled SageAttention 2.2.0 build
(cu13 / cp311 / sm_89 + sm_90 omitted, sm_80 omitted) without running pip.

WHY: Earlier version of this shim ran `pip install --target` at every cold
start, adding ~49s to container boot. That overhead negated any speedup
sage could deliver. This version commits the unpacked sage payload to the
repo so ComfyDeploy clones it once at machine BUILD time, and at runtime
we just `sys.path.insert()` to make it importable.

LOAD ORDER REQUIREMENT: this directory is named `00-sageattn-cu130-shim`
so it sorts BEFORE `ComfyUI-WanVideoWrapper` in ComfyUI's alphabetical
custom_node discovery. kijai's `attention.py` does `from sageattention
import sageattn` at module-load time and falls back to a stub if it
fails — so sage MUST be importable before kijai loads.

PAYLOAD: `sage_payload/sageattention/` (~17 MB, sm_89 only). Pruned from
the upstream wheel:
  - kept: `_qattn_sm89.so` (24.9 MB), `_fused.so` (10.9 MB), Triton
          kernels, Python source
  - dropped: `_qattn_sm80.so`, `_qattn_sm90.so` (other archs)
core.py wraps each arch import in try/except so this prune is safe on
L40S (sm_89). On other GPUs sage falls back to whatever arch is
importable, or raises at use time.

PRECEDENT: github.com/eradun/disable-xformers-shim — proves custom-node
__init__.py side effects work in ComfyDeploy runtime.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PAYLOAD = os.path.join(HERE, "sage_payload")


def _expose_sage():
    if PAYLOAD not in sys.path:
        sys.path.insert(0, PAYLOAD)
    # Verify the import works so a downstream `from sageattention import
    # sageattn` in kijai's attention.py finds it. If this raises, the
    # exception propagates and ComfyUI logs the import failure for this
    # custom_node — but kijai's try/except around sage import still
    # protects ComfyUI from crashing globally.
    import sageattention
    from sageattention import sageattn

    where = getattr(sageattention, "__file__", "<unknown>")
    print("[00-sageattn-cu130-shim] OK: sageattention exposed from " + where)


try:
    _expose_sage()
except Exception as e:
    # Don't crash ComfyUI on any failure — kijai's loader will fall back
    # to sdpa (current production behavior), workflows keep running.
    print("[00-sageattn-cu130-shim] FAIL (non-fatal): " + repr(e))


NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}
