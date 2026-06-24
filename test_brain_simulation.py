"""
Test brain.py simulation tools (Phase 4) end-to-end.

Prerequisites:
    1. Vivado GUI open with mcp_write_test project.
    2. Tcl Bridge running: fpga_pilot::start_server 10098
    3. An RTL file with a simulation-compatible top module.

Usage:
    python test_brain_simulation.py

Tests:
    1. vivado_ping — bridge reachability
    2. vivado_state — current project
    3. vivado_add_sim_source — add LED RTL to sim_1
    4. vivado_set_sim_top — set led as sim top
    5. vivado_launch_sim — launch xsim
    6. vivado_restart_sim — restart sim
    7. vivado_run_sim(100) — run 100ns
    8. vivado_sim_is_running — check running state
    9. vivado_get_sim_log — read transcript
    10. vivado_close_sim — close simulation
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from brain.atomic_bridge import call_atomic
from brain.state_machine import RunStateMachine
from brain.source_tracker import SourceTracker
from brain.executor import Executor


def banner(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def print_result(label: str, result: dict, max_len: int = 300):
    ok = "OK" if result.get("ok") else "FAIL"
    print(f"  [{ok}] {label}")
    for key, val in result.items():
        if key == "result":
            if isinstance(val, dict):
                for k, v in val.items():
                    s = str(v)
                    if len(s) > max_len:
                        s = s[:max_len] + f"... ({len(v)} chars)"
                    print(f"        {k}: {s}")
            else:
                s = str(val)
                if len(s) > max_len:
                    s = s[:max_len] + f"... ({len(val)} chars)"
                print(f"        result: {s}")
        elif key in ("error", "details", "reason", "log"):
            s = str(val)
            if len(s) > max_len:
                s = s[:max_len] + f"... ({len(val)} chars)"
            print(f"        {key}: {s}")


def main():
    st = SourceTracker()
    executor = Executor(call_atomic, RunStateMachine, st)

    passed = 0
    failed = 0

    def check(r, label):
        nonlocal passed, failed
        print_result(label, r)
        if r.get("ok"):
            passed += 1
        else:
            failed += 1
        return r.get("ok")

    # ------------------------------------------------------------------
    # Test 1: Ping
    # ------------------------------------------------------------------
    banner("Test 1: vivado_ping")
    r = call_atomic("vivado_ping")
    if not check(r, "ping"):
        print("\n  ABORT: Bridge not reachable.")
        return 1

    # ------------------------------------------------------------------
    # Test 2: State
    # ------------------------------------------------------------------
    banner("Test 2: vivado_state")
    r = call_atomic("vivado_state")
    check(r, "state")

    # ------------------------------------------------------------------
    # Test 3: Add sim source
    # ------------------------------------------------------------------
    banner("Test 3: vivado_add_sim_source")
    rtl_path = "E:/FPGA_Project_auto/mcp_write_test/led.v"
    r = call_atomic("vivado_add_sim_source", rtl_path)
    check(r, "add_sim_source")

    # ------------------------------------------------------------------
    # Test 4: Set sim top
    # ------------------------------------------------------------------
    banner("Test 4: vivado_set_sim_top")
    r = call_atomic("vivado_set_sim_top", "led")
    check(r, "set_sim_top")

    # ------------------------------------------------------------------
    # Test 5: Launch sim
    # ------------------------------------------------------------------
    banner("Test 5: vivado_launch_sim")
    r = call_atomic("vivado_launch_sim")
    check(r, "launch_sim")

    # ------------------------------------------------------------------
    # Test 6: Restart sim
    # ------------------------------------------------------------------
    banner("Test 6: vivado_restart_sim")
    r = call_atomic("vivado_restart_sim")
    check(r, "restart_sim")

    # ------------------------------------------------------------------
    # Test 7: Run sim (100ns)
    # ------------------------------------------------------------------
    banner("Test 7: vivado_run_sim (100ns)")
    r = call_atomic("vivado_run_sim", time_ns=100)
    check(r, "run_sim")

    # ------------------------------------------------------------------
    # Test 8: Check if running
    # ------------------------------------------------------------------
    banner("Test 8: vivado_sim_is_running")
    r = call_atomic("vivado_sim_is_running")
    if check(r, "sim_is_running"):
        inner = r.get("result", {})
        running = inner.get("running", None)
        print(f"        running: {running}")

    # ------------------------------------------------------------------
    # Test 9: Get sim log
    # ------------------------------------------------------------------
    banner("Test 9: vivado_get_sim_log (tail=30)")
    r = call_atomic("vivado_get_sim_log", tail=30)
    check(r, "get_sim_log")

    # ------------------------------------------------------------------
    # Test 10: Close sim
    # ------------------------------------------------------------------
    banner("Test 10: vivado_close_sim")
    r = call_atomic("vivado_close_sim")
    check(r, "close_sim")

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    banner("Phase 4 Test Summary")
    total = passed + failed
    print(f"  Passed: {passed}/{total}")
    print(f"  Failed: {failed}/{total}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
