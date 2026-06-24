"""
Test brain.py smart_launch and smart_wait end-to-end.

Prerequisites:
    1. Vivado GUI open with project loaded.
    2. Tcl Bridge running: fpga_pilot::start_server 10098

Usage:
    python test_brain_smart_launch.py

Tests:
    1. vivado_ping — bridge reachability
    2. vivado_state — project status
    3. vivado_list_runs — list current runs
    4. vivado_smart_launch("synth_1") — smart launch synthesis
    5. vivado_smart_wait("synth_1") — wait for completion
    6. vivado_smart_launch("synth_1") — re-launch (should reset then launch)
"""

import sys
import os
import time

# Ensure the brain package is importable
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from brain.atomic_bridge import call_atomic
from brain.state_machine import RunStateMachine
from brain.source_tracker import SourceTracker
from brain.planner import Planner
from brain.executor import Executor


def banner(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def print_result(label: str, result: dict):
    ok = "OK" if result.get("ok") else "FAIL"
    print(f"  [{ok}] {label}")
    if not result.get("ok"):
        print(f"        Error: {result.get('error', result.get('details', str(result)))}")
    else:
        # Print key fields
        for key in ("result", "run_name", "action_taken", "previous_state",
                     "new_state", "final_state", "progress", "elapsed_seconds",
                     "details", "project_open", "project_name"):
            if key in result:
                print(f"        {key}: {result[key]}")


def main():
    st = SourceTracker()
    executor = Executor(call_atomic, RunStateMachine, st)

    # ------------------------------------------------------------------
    # Test 1: Ping
    # ------------------------------------------------------------------
    banner("Test 1: vivado_ping")
    r = call_atomic("vivado_ping")
    print_result("ping", r)
    if not r.get("ok"):
        print("\n  ABORT: Bridge not reachable. Is Vivado running with Tcl Bridge?")
        return 1

    # ------------------------------------------------------------------
    # Test 2: State
    # ------------------------------------------------------------------
    banner("Test 2: vivado_state")
    r = call_atomic("vivado_state")
    print_result("state", r)

    # ------------------------------------------------------------------
    # Test 3: List runs
    # ------------------------------------------------------------------
    banner("Test 3: vivado_list_runs")
    r = call_atomic("vivado_list_runs")
    print_result("list_runs", r)
    if r.get("ok"):
        runs = r.get("result", {}).get("runs", [])
        for run in runs:
            print(f"        {run['name']}: {run['status']} ({run['progress']})")

    # ------------------------------------------------------------------
    # Test 4: Smart launch synth_1
    # ------------------------------------------------------------------
    banner("Test 4: vivado_smart_launch('synth_1')")
    r = executor.smart_launch("synth_1")
    print_result("smart_launch", r)

    # ------------------------------------------------------------------
    # Test 5: Smart wait synth_1
    # ------------------------------------------------------------------
    banner("Test 5: vivado_smart_wait('synth_1')")
    r = executor.smart_wait("synth_1", timeout=600, interval=5)
    print_result("smart_wait", r)

    # ------------------------------------------------------------------
    # Test 6: Smart re-launch synth_1 (tests reset pathway)
    # ------------------------------------------------------------------
    banner("Test 6: vivado_smart_launch('synth_1') again (should reset+launch)")
    r = executor.smart_launch("synth_1")
    print_result("re-launch", r)

    # ------------------------------------------------------------------
    # Test 7: Wait again
    # ------------------------------------------------------------------
    banner("Test 7: vivado_smart_wait('synth_1') again")
    r = executor.smart_wait("synth_1", timeout=600, interval=5)
    print_result("re-wait", r)

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    banner("Test Summary")
    print("  All brain phase-1 tests completed.")
    print("  Check the [OK/FAIL] markers above for individual results.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
