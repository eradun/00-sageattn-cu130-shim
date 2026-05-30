# sageattn-cu130-shim

Tiny ComfyUI custom node that installs a bundled SageAttention 2.2.0 wheel
(cu13, cp311, Linux x86_64 with sm_80 + sm_89 kernels) into a local
site-packages directory at custom-node import time.

Targets ComfyDeploy machines on machine-builder v4 (torch 2.11.0+cu130,
Python 3.11, L40S Ada Lovelace).

## Why you need this

ComfyDeploy ships only `sdpa` (PyTorch built-in) on the default image. Sage
gives 1.5–2× on Wan 2.2 model loaders and similar diffusion samplers. The
official paths to install it are all gated:

- `prestart_command: "pip install sageattention"` → 403 on Free /
  Pay-as-you-go plans (Pro tier required).
- Custom-node `install_type: git-clone` clones the repo but does NOT run
  `pip install -e .` automatically.
- Workflow widget `attention_mode: "sageattn"` with sage missing → crashes
  the loader.

This shim works around all three by bundling the wheel and installing it
at runtime via `pip install --target`. No Pro plan, no network egress
required at install time.

## How it works

ComfyUI imports every custom node at startup. This module's `__init__.py`:

1. Tries `from sageattention import sageattn` — no-op if already importable.
2. Checks the local cache dir `./site_packages/` for a previous install.
3. Falls through to `pip install --target ./site_packages <bundled_wheel>`.
4. Adds `./site_packages` to `sys.path` and verifies the import.
5. If any step fails, logs the failure and returns — never blocks ComfyUI
   startup. kijai's loader falls back to sdpa (the current production state).

## Install on ComfyDeploy

Add this repo's URL to your ComfyDeploy machine's custom-nodes list (Save &
Build). For private-repo access, embed a GitHub PAT in the URL:

```
https://x-access-token:<github_pat_with_repo_read>@github.com/eradun/sageattn-cu130-shim
```

After the machine rebuilds, set `attention_mode: "sageattn"` on the relevant
WanVideoModelLoader nodes in your workflows.

## Wheel source

Wheel is from
[snw35/sageattention-wheel](https://github.com/snw35/sageattention-wheel)
release `cu12-2.2.0-cu13-2.2.0` (2026-01-30). Built by the maintainer on a
40-series Nvidia GPU (Ada Lovelace = sm_89). Contains:

- `_qattn_sm89.cpython-311-x86_64-linux-gnu.so` (24.9 MB) ← L40S target
- `_qattn_sm80.cpython-311-x86_64-linux-gnu.so` (17.9 MB) ← A100 bonus
- `_fused.cpython-311-x86_64-linux-gnu.so` (10.9 MB)

## Precedent

Same pattern as
[eradun/disable-xformers-shim](https://github.com/eradun/disable-xformers-shim) —
that proves arbitrary Python (including `subprocess` and pip operations)
executes from a ComfyDeploy custom-node `__init__.py` at runtime.

## License

Shim code: Apache 2.0. Bundled wheel: see SageAttention's Apache 2.0 license.
