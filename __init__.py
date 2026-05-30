"""
ComfyUI custom-node shim that exposes a bundled SageAttention 2.2.0 build
to make it importable before kijai's WanVideoWrapper captures the import
status. The HEAVY lifting (sys.path insertion + verification) happens in
`prestartup_script.py` — that file runs in ComfyUI's prestartup pass,
BEFORE any custom_node `__init__.py` (including kijai's).

This `__init__.py` is a no-op safety net: if prestartup_script ran fine,
sage is already on sys.path and this file just re-confirms. If prestartup
was skipped for any reason (older ComfyUI version that ignores
prestartup_script.py), the same logic runs here as a fallback.

PRECEDENT: github.com/eradun/disable-xformers-shim.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PAYLOAD = os.path.join(HERE, "sage_payload")


def _fallback_expose_sage():
    if PAYLOAD not in sys.path and os.path.isdir(PAYLOAD):
        sys.path.insert(0, PAYLOAD)
    import sageattention
    from sageattention import sageattn  # noqa: F401
    where = getattr(sageattention, "__file__", "<unknown>")
    print("[00-sageattn-cu130-shim] __init__ fallback OK: sageattention from " + where)


try:
    # Fast path: already importable (prestartup_script.py ran). No-op.
    import sageattention as _sa  # noqa: F401
    from sageattention import sageattn as _sn  # noqa: F401
except ImportError:
    try:
        _fallback_expose_sage()
    except Exception as e:
        print("[00-sageattn-cu130-shim] __init__ FAIL (non-fatal): " + repr(e))


NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}
