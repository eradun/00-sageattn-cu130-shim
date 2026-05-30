# 00-sageattn-cu130-shim

ComfyUI custom node that exposes a bundled SageAttention 2.2.0 build
(cu13, cp311, sm_89 for NVIDIA L40S Ada Lovelace) without running pip at
runtime.

Targets ComfyDeploy machines on machine-builder v4 (torch 2.11.0+cu130,
Python 3.11, L40S). The `00-` prefix ensures alphabetical load priority
ahead of `ComfyUI-WanVideoWrapper`, whose `attention.py` does
`from sageattention import sageattn` at module-load time and captures the
result permanently — so sage MUST be importable BEFORE kijai loads.

## Why a static payload (not pip install)

The previous version of this shim ran `pip install --target` at every
container cold start. That added ~49s to boot, which negated any speedup
sage offered on short renders. This version commits the unpacked sage
payload to the repo so:

1. ComfyDeploy clones the repo at machine BUILD time (one cost, cached).
2. At runtime the shim just does `sys.path.insert(0, sage_payload)` and
   imports — no subprocess, no pip, no Triton-or-pip dependency at boot.
3. Cold start matches the sdpa baseline. Sage is "free to leave on" even
   on workloads where it doesn't speed anything up.

## Payload

`sage_payload/sageattention/` — extracted from
`sageattention-2.2.0+cu13-cp311-cp311-linux_x86_64.whl`
([snw35/sageattention-wheel](https://github.com/snw35/sageattention-wheel)
release `cu12-2.2.0-cu13-2.2.0`, 2026-01-30).

Pruned to L40S essentials:

| File | Size | Kept? |
|---|---|---|
| `_qattn_sm89.cpython-311-x86_64-linux-gnu.so` | 24.9 MB | ✅ L40S target |
| `_fused.cpython-311-x86_64-linux-gnu.so` | 10.9 MB | ✅ Required |
| `_qattn_sm80.cpython-311-x86_64-linux-gnu.so` | 17.9 MB | ❌ A100 (not used) |
| `_qattn_sm90.cpython-311-x86_64-linux-gnu.so` | — | ❌ H100 (not used) |
| Python source + Triton kernels | <100 KB | ✅ |

Total ~34 MB. `core.py` wraps each arch import in `try/except`, so
dropping non-L40S archs is safe — `SM80_ENABLED = False` on this build,
and sageattn() dispatch routes to the sm89 path on any L40S.

## How it works

1. ComfyUI walks `custom_nodes/` alphabetically. Directory
   `00-sageattn-cu130-shim` loads FIRST.
2. This module's `__init__.py` inserts `sage_payload/` at sys.path[0]
   and imports `sageattention` to verify.
3. Logs `[00-sageattn-cu130-shim] OK: sageattention exposed from <path>`.
4. When `ComfyUI-WanVideoWrapper` loads next, its
   `wanvideo/modules/attention.py` does `from sageattention import
   sageattn` — finds our bundled package and captures the real function.
5. Workflows with `attention_mode: "sageattn"` on `WanVideoModelLoader`
   use sage; others use whatever they specify.

If any step fails, the shim logs `[00-sageattn-cu130-shim] FAIL` and
returns — ComfyUI continues to boot, kijai falls through to sdpa, no
regression.

## Install on ComfyDeploy

Add this repo's URL to your ComfyDeploy machine's custom-nodes list. For
private-repo access, embed a GitHub token in the URL:

```
https://x-access-token:<github_token>@github.com/eradun/00-sageattn-cu130-shim
```

After the machine rebuilds, set `attention_mode: "sageattn"` on the
relevant `WanVideoModelLoader` nodes in your workflows.

## Precedent

Same pattern as
[eradun/disable-xformers-shim](https://github.com/eradun/disable-xformers-shim).

## License

Shim code: Apache 2.0. Bundled payload: see SageAttention's Apache 2.0
license in `sage_payload/sageattention-2.2.0+cu13.dist-info/licenses/`.
