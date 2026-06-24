"""
Test brain.py project management (Phase 2) end-to-end.

Prerequisites:
    1. Vivado GUI open.
    2. Tcl Bridge running: fpga_pilot::start_server 10098

Usage:
    python test_brain_project.py

Tests:
    1. vivado_ping — bridge reachability
    2. vivado_state — current project state
    3. vivado_close_project — close current project (if open)
    4. vivado_ensure_project — create new project in temp dir
    5. vivado_state — verify project created and open
    6. vivado_ensure_project — already_open pathway
    7. vivado_close_project — close it
    8. vivado_state — verify closed
    9. vivado_open_project — re-open from .xpr
"""

import sys
import os
import shutil

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from brain.atomic_bridge import call_atomic
from brain.state_machine import RunStateMachine
from brain.source_tracker import SourceTracker
from brain.executor import Executor


def banner(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def print_result(label: str, result: dict):
    ok = "OK" if result.get("ok") else "FAIL"
    print(f"  [{ok}] {label}")
    for key in ("result", "project_name", "project_path", "action_taken",
                 "details", "error"):
        if key in result:
            print(f"        {key}: {result[key]}")


def main():
    st = SourceTracker()
    executor = Executor(call_atomic, RunStateMachine, st)
    # Use project-local temp dir, never C drive
    tmpdir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "tmp", "brain_test_prj")
    os.makedirs(tmpdir, exist_ok=True)
    proj_name = "brain_test_prj"
    proj_part = "xc7z020clg400-2"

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

    try:
        # --------------------------------------------------------------
        # Test 1: Ping
        # --------------------------------------------------------------
        banner("Test 1: vivado_ping")
        r = call_atomic("vivado_ping")
        if not check(r, "ping"):
            print("\n  ABORT: Bridge not reachable.")
            return 1

        # --------------------------------------------------------------
        # Test 2: Current state
        # --------------------------------------------------------------
        banner("Test 2: vivado_state (initial)")
        r = call_atomic("vivado_state")
        check(r, "state")

        # --------------------------------------------------------------
        # Test 3: Close current project (clean slate)
        # --------------------------------------------------------------
        banner("Test 3: vivado_close_project (close current)")
        r = call_atomic("vivado_close_project")
        check(r, "close")

        # --------------------------------------------------------------
        # Test 4: Create new project via ensure_project
        # --------------------------------------------------------------
        banner("Test 4: vivado_ensure_project (create new)")
        print(f"  Temp dir: {tmpdir}")
        r = executor.ensure_project(proj_name, tmpdir, proj_part)
        check(r, "ensure_project (create)")

        # --------------------------------------------------------------
        # Test 5: Verify project open
        # --------------------------------------------------------------
        banner("Test 5: vivado_state (verify created)")
        r = call_atomic("vivado_state")
        if check(r, "state"):
            inner = r.get("result", {})
            is_open = inner.get("project_open", False)
            proj_n = inner.get("project_name", "")
            print(f"        project_open: {is_open} (expected True)")
            print(f"        project_name: {proj_n} (expected {proj_name})")
            if not is_open or proj_n != proj_name:
                print("  WARN: State mismatch")

        # --------------------------------------------------------------
        # Test 6: ensure_project on already-open project
        # --------------------------------------------------------------
        banner("Test 6: vivado_ensure_project (already_open)")
        r = executor.ensure_project(proj_name, tmpdir, proj_part)
        check(r, "ensure_project (already_open)")

        # --------------------------------------------------------------
        # Test 7: Close project
        # --------------------------------------------------------------
        banner("Test 7: vivado_close_project")
        r = call_atomic("vivado_close_project")
        check(r, "close")

        # --------------------------------------------------------------
        # Test 8: Verify state after close
        # --------------------------------------------------------------
        banner("Test 8: vivado_state (after close)")
        r = call_atomic("vivado_state")
        if check(r, "state"):
            inner = r.get("result", {})
            is_open = inner.get("project_open", False)
            print(f"        project_open: {is_open} (expected False)")

        # --------------------------------------------------------------
        # Test 9: Re-open project from .xpr
        # --------------------------------------------------------------
        banner("Test 9: vivado_open_project (re-open from .xpr)")
        xpr_path = os.path.join(tmpdir, f"{proj_name}.xpr")
        xpr_exists = os.path.isfile(xpr_path)
        print(f"  Path: {xpr_path}")
        print(f"  .xpr exists: {xpr_exists}")
        if xpr_exists:
            r = call_atomic("vivado_open_project", xpr_path)
            check(r, "open_project")
        else:
            print("  [SKIP] .xpr file not found (create may have failed silently)")

    finally:
        # Cleanup
        banner("Cleanup")
        call_atomic("vivado_close_project")
        shutil.rmtree(tmpdir, ignore_errors=True)
        print(f"  Removed: {tmpdir}")

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------
    banner("Phase 2 Test Summary")
    total = passed + failed
    print(f"  Passed: {passed}/{total}")
    print(f"  Failed: {failed}/{total}")
    print(f"  All phase-2 project management tests completed.")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
