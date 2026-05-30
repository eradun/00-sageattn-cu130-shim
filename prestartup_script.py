"""
ComfyUI runs `prestartup_script.py` in every custom_node directory BEFORE
any `__init__.py` import begins. That's the only reliable hook for making
sageattention importable in time for `ComfyUI-WanVideoWrapper/wanvideo/
modules/attention.py:7`, which does

    from sageattention import sageattn

at module-load time and falls back to a stub (`attention_func_error`) if
the import fails — permanently, for the lifetime of the container.

The alphabetical `00-` prefix on our directory is NOT enough on
ComfyDeploy: load order here follows `docker_command_steps`, not folder
sort. Our step is index 10, kijai is index 1. By the time our
`__init__.py` runs, kijai has already captured the stub.

prestartup_script.py runs in a separate earlier pass that DOES iterate
all custom_node dirs before any regular import. Both kijai's regular
import AND ours run later — but the sys.path modification we do here
persists, so when kijai's regular import later fires
`from sageattention import sageattn`, the import finds our bundled
payload.

PAYLOAD: `sage_payload/sageattention/` — extracted from
sageattention 2.2.0+cu13 cp311 sm_89 wheel (snw35/sageattention-wheel).
sm_80 + sm_90 kernels dropped; L40S is sm_89 only. sageattention's
`core.py` wraps each arch import in try/except, so the prune is safe.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PAYLOAD = os.path.join(HERE, "sage_payload")


def _expose_sage():
    if not os.path.isdir(PAYLOAD):
        print("[00-sageattn-cu130-shim] prestartup FAIL: payload dir missing at " + PAYLOAD)
        return
    if PAYLOAD not in sys.path:
        sys.path.insert(0, PAYLOAD)
    # Verify import here so any failure surfaces in the prestartup log
    # (instead of silently corrupting kijai's later import attempt).
    import sageattention
    from sageattention import sageattn  # noqa: F401
    where = getattr(sageattention, "__file__", "<unknown>")
    print("[00-sageattn-cu130-shim] prestartup OK: sageattention on sys.path, exposed from " + where)


try:
    _expose_sage()
except Exception as e:
    # Don't crash ComfyUI on prestartup failure. kijai's loader will fall
    # back to sdpa (the current production behavior). No regression.
    print("[00-sageattn-cu130-shim] prestartup FAIL (non-fatal): " + repr(e))
