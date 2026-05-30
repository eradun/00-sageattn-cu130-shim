"""
ComfyUI custom-node shim that ensures sageattention 2.2.0 (cu13 / sm_89) is
importable in the ComfyDeploy runtime environment.

WHY: ComfyDeploy machine-builder v4 ships torch 2.11.0+cu130 with sdpa only.
SageAttention has no prebuilt wheel for this combo on PyPI, and ComfyDeploy's
`prestart_command` is gated to Pro plan. Custom-node `install_type: git-clone`
clones but doesn't run `pip install -e .`.

HOW: This shim's __init__.py runs at custom-node import time, after the
container has booted and before any workflow runs. It installs a BUNDLED
wheel (snw35/sageattention-wheel cu13 cp311, includes sm_89 kernels for
L40S Ada Lovelace) into a local site-packages directory and adds it to
sys.path. kijai's WanVideoWrapper loader then finds `sageattention` when
the workflow widget is set to `attention_mode: sageattn`.

NO USER-FACING NODES — this module exists purely for its install side
effect at import time.

PRECEDENT: github.com/eradun/disable-xformers-shim — same custom-node
pattern, proven to execute arbitrary Python in ComfyDeploy's runtime.

SIDE EFFECTS: None on other engines. sageattention import is opt-in via
the `attention_mode` widget. If install fails, kijai falls back to sdpa
(current state — no regression).
"""

import os
import sys
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
WHEEL_DIR = os.path.join(HERE, "wheel")
LOCAL_SITE_PACKAGES = os.path.join(HERE, "site_packages")


def _find_bundled_wheel():
    """Pick the cp{X}{Y} wheel matching the running Python.

    The repo bundles cp311 today. If ComfyDeploy bumps Python (e.g. cp312),
    add the matching wheel and this function will auto-select it. Falls
    back to the first .whl in the dir if no exact match (best-effort —
    install will fail loudly if ABI doesn't match, which is what we want).
    """
    py_tag = "cp{}{}".format(sys.version_info.major, sys.version_info.minor)
    candidates = sorted(
        f for f in os.listdir(WHEEL_DIR) if f.endswith(".whl")
    )
    exact = [f for f in candidates if py_tag in f]
    if exact:
        return os.path.join(WHEEL_DIR, exact[0])
    if candidates:
        print("[sageattn-cu130-shim] WARN: no wheel matches " + py_tag +
              "; falling back to " + candidates[0])
        return os.path.join(WHEEL_DIR, candidates[0])
    return None


def _ensure_sage():
    # 1. Already importable in base env? (would mean a future ComfyDeploy
    #    image bump shipped sage — make us a no-op without removing the
    #    shim. Cheap to leave installed.)
    try:
        import sageattention  # noqa: F401
        from sageattention import sageattn  # noqa: F401
        print("[sageattn-cu130-shim] OK: sageattention already in base env")
        return
    except ImportError:
        pass

    # 2. Previously installed to our local site-packages? Modal containers
    #    persist this dir within a single cold-start lifetime; subsequent
    #    runs in the same container reuse the install.
    if os.path.isdir(LOCAL_SITE_PACKAGES):
        if LOCAL_SITE_PACKAGES not in sys.path:
            sys.path.insert(0, LOCAL_SITE_PACKAGES)
        try:
            import sageattention  # noqa: F401
            from sageattention import sageattn  # noqa: F401
            print("[sageattn-cu130-shim] OK: loaded from cache " +
                  LOCAL_SITE_PACKAGES)
            return
        except ImportError:
            # Cache exists but is incomplete or wrong ABI — wipe and reinstall.
            print("[sageattn-cu130-shim] cache present but unimportable; "
                  "reinstalling")

    wheel = _find_bundled_wheel()
    if not wheel:
        print("[sageattn-cu130-shim] FAIL: no bundled wheel found in " +
              WHEEL_DIR)
        return

    # 3. Install bundled wheel into our local site-packages. --target avoids
    #    requiring write access to the global site-packages. --no-deps skips
    #    re-installing torch (the container's torch is already correct).
    print("[sageattn-cu130-shim] installing " + os.path.basename(wheel) +
          " -> " + LOCAL_SITE_PACKAGES)
    try:
        subprocess.check_call([
            sys.executable, "-m", "pip", "install",
            "--target", LOCAL_SITE_PACKAGES,
            "--no-deps",
            "--disable-pip-version-check",
            "--quiet",
            wheel,
        ])
    except subprocess.CalledProcessError as e:
        print("[sageattn-cu130-shim] FAIL: pip install returned " +
              str(e.returncode))
        return

    if LOCAL_SITE_PACKAGES not in sys.path:
        sys.path.insert(0, LOCAL_SITE_PACKAGES)

    try:
        import sageattention  # noqa: F401
        from sageattention import sageattn  # noqa: F401
        print("[sageattn-cu130-shim] OK: sageattention installed and "
              "importable")
    except ImportError as e:
        print("[sageattn-cu130-shim] FAIL: install succeeded but import "
              "failed: " + str(e))


try:
    _ensure_sage()
except Exception as e:
    # Never block ComfyUI startup on a sage failure — kijai loader will
    # fall through to sdpa, which is the current production state anyway.
    print("[sageattn-cu130-shim] FAIL (caught): " + str(e))


NODE_CLASS_MAPPINGS = {}
NODE_DISPLAY_NAME_MAPPINGS = {}
