# brain/launcher.py
# Vivado auto-launch — starts Vivado + Bridge without user intervention.
# Searches for Vivado installation, launches it with bridge script,
# and polls until the TCP bridge is reachable.

import os
import subprocess
import time
import sys

# ------------------------------------------------------------------
# Vivado path detection
# ------------------------------------------------------------------

def _find_vivado() -> str | None:
    """
    Search for the Vivado batch launcher.
    Checks: PATH, common install dirs, XILINX_VIVADO env var.
    Returns the full path to vivado.bat, or None.
    """
    # 1. Check PATH
    import shutil
    found = shutil.which("vivado")
    if found:
        return found

    # 2. Check XILINX_VIVADO env
    env_path = os.environ.get("XILINX_VIVADO", "")
    if env_path:
        bat = os.path.join(env_path, "bin", "vivado.bat")
        if os.path.isfile(bat):
            return bat

    # 3. Common install roots
    for drive in ("F:", "C:", "D:", "E:"):
        root = f"{drive}\\Xilinx\\Vivado"
        if os.path.isdir(root):
            # Find the latest version directory
            versions = sorted(
                [d for d in os.listdir(root) if os.path.isdir(os.path.join(root, d))],
                reverse=True,
            )
            for ver in versions:
                bat = os.path.join(root, ver, "bin", "vivado.bat")
                if os.path.isfile(bat):
                    return bat

    return None


VIVADO_BAT = _find_vivado()


# ------------------------------------------------------------------
# Launch
# ------------------------------------------------------------------

def launch_vivado(script_tcl: str = None, timeout: int = 120) -> dict:
    """
    Launch Vivado in GUI mode with the auto-start Tcl script,
    then poll until the bridge is reachable.

    Args:
        script_tcl: Path to the Tcl script Vivado should source on startup.
                    Defaults to vivado/auto_start.tcl.
        timeout: Maximum seconds to wait for bridge to become ready.

    Returns:
        {"ok": bool, "vivado_path": str, "pid": int, "ready_in_seconds": float,
         "error": str}
    """
    if not VIVADO_BAT:
        return {
            "ok": False,
            "error": (
                "Vivado not found. Searched PATH, XILINX_VIVADO env, "
                "and common directories (F:/C:/D:/E:/Xilinx/Vivado/...)."
            ),
        }

    # Default script
    if script_tcl is None:
        script_tcl = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "vivado", "auto_start.tcl",
        )

    if not os.path.isfile(script_tcl):
        return {"ok": False, "error": f"Auto-start script not found: {script_tcl}"}

    # Check if bridge is already alive
    from brain.atomic_bridge import call_atomic
    try:
        r = call_atomic("vivado_ping")
        if r.get("ok"):
            return {
                "ok": True,
                "vivado_path": VIVADO_BAT,
                "pid": 0,
                "ready_in_seconds": 0.0,
                "details": "Bridge already reachable — Vivado appears to be running",
            }
    except Exception:
        pass

    # Launch Vivado
    try:
        proc = subprocess.Popen(
            [VIVADO_BAT, "-mode", "gui", "-source", script_tcl],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
            if sys.platform == "win32" else 0,
        )
    except Exception as e:
        return {"ok": False, "error": f"Failed to launch Vivado: {e}"}

    # Poll until bridge responds
    start = time.monotonic()
    last_error = ""
    while (time.monotonic() - start) < timeout:
        try:
            r = call_atomic("vivado_ping")
            if r.get("ok"):
                elapsed = time.monotonic() - start
                return {
                    "ok": True,
                    "vivado_path": VIVADO_BAT,
                    "pid": proc.pid,
                    "ready_in_seconds": round(elapsed, 1),
                    "details": f"Vivado launched and bridge ready in {elapsed:.1f}s",
                }
        except Exception as e:
            last_error = str(e)
        time.sleep(3)

    return {
        "ok": False,
        "error": (
            f"Vivado launched (pid={proc.pid}) but bridge did not respond "
            f"within {timeout}s. Last error: {last_error}"
        ),
    }


def is_vivado_installed() -> bool:
    """Return True if Vivado was found on this system."""
    return VIVADO_BAT is not None
