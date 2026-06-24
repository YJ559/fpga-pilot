"""
Test brain.py log/report tools (Phase 3) end-to-end.

Prerequisites:
    1. Vivado GUI open with mcp_write_test project (synth_1 + impl_1 completed).
    2. Tcl Bridge running: fpga_pilot::start_server 10098

Usage:
    python test_brain_reports.py

Tests:
    1. vivado_ping — bridge reachability
    2. vivado_state — current project
    3. vivado_list_runs — list runs with statuses
    4. vivado_get_run_log — get synth_1 log (tail 50)
    5. vivado_get_messages — get warnings/errors
    6. vivado_report_utilization(impl_1) — utilization report
    7. vivado_report_timing_summary(impl_1) — timing summary
    8. vivado_get_project_summary — consolidated summary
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


def print_result(label: str, result: dict, max_len: int = 200):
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
        elif key in ("error", "details"):
            print(f"        {key}: {val}")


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
    # Test 3: List runs
    # ------------------------------------------------------------------
    banner("Test 3: vivado_list_runs")
    r = call_atomic("vivado_list_runs")
    check(r, "list_runs")

    # ------------------------------------------------------------------
    # Test 4: Get run log (synth_1, tail 50)
    # ------------------------------------------------------------------
    banner("Test 4: vivado_get_run_log (synth_1, tail=50)")
    r = call_atomic("vivado_get_run_log", "synth_1", tail=50)
    check(r, "get_run_log")

    # ------------------------------------------------------------------
    # Test 5: Get messages
    # ------------------------------------------------------------------
    banner("Test 5: vivado_get_messages")
    r = call_atomic("vivado_get_messages")
    if check(r, "get_messages"):
        inner = r.get("result", {})
        count = inner.get("count", 0)
        print(f"        message count: {count}")

    # ------------------------------------------------------------------
    # Test 6: Utilization report (synth_1 — known complete)
    # ------------------------------------------------------------------
    banner("Test 6: vivado_report_utilization (synth_1)")
    r = call_atomic("vivado_report_utilization", "synth_1")
    check(r, "report_utilization")

    # ------------------------------------------------------------------
    # Test 7: Timing summary (synth_1)
    # ------------------------------------------------------------------
    banner("Test 7: vivado_report_timing_summary (synth_1)")
    r = call_atomic("vivado_report_timing_summary", "synth_1")
    check(r, "report_timing")

    # ------------------------------------------------------------------
    # Test 8: Project summary
    # ------------------------------------------------------------------
    banner("Test 8: vivado_get_project_summary")
    r = executor.get_project_summary()
    check(r, "project_summary")
    if r.get("ok"):
        print(f"        project: {r.get('project', {}).get('project_name', 'N/A')}")
        print(f"        runs: {len(r.get('runs', []))}")
        print(f"        report keys: {list(r.get('reports', {}).keys())}")

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    banner("Phase 3 Test Summary")
    total = passed + failed
    print(f"  Passed: {passed}/{total}")
    print(f"  Failed: {failed}/{total}")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
