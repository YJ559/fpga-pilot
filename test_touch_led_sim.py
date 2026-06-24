"""
Simulation-only test for touch_led project.
Project must exist (created in previous full-flow test).
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from brain.atomic_bridge import call_atomic
from brain.state_machine import RunStateMachine
from brain.source_tracker import SourceTracker
from brain.executor import Executor


def banner(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def check(r, label):
    ok = r.get("ok")
    tag = "OK" if ok else "FAIL"
    print(f"  [{tag}] {label}")
    for key in ("error", "details", "reason"):
        if key in r:
            print(f"        {key}: {r[key]}")
    if ok and "result" in r:
        inner = r["result"]
        if isinstance(inner, dict):
            for k, v in inner.items():
                s = str(v)
                if k == "log":
                    # Show last 500 chars of log
                    s = s[-500:] if len(s) > 500 else s
                elif len(s) > 200:
                    s = s[:200] + "..."
                print(f"        {k}: {s}")
    return ok


BASE = "E:/FPGA_Project_auto/touch_led"
PRJ_XPR = f"{BASE}/prj/touch_led.xpr"
TB_PATH = f"{BASE}/sim/tb_touch_led_water.v"

executor = Executor(call_atomic, RunStateMachine, SourceTracker())
passed = 0
failed = 0

# =====================================================================
# Step 1: Open project
# =====================================================================
banner("Step 1: Open touch_led project")
r = call_atomic("vivado_open_project", PRJ_XPR)
check(r, "open project")
r = call_atomic("vivado_state")
s = r.get("result", {})
print(f"  Project: {s.get('project_name')}, open={s.get('project_open')}")

# =====================================================================
# Step 2: Add sim source
# =====================================================================
banner("Step 2: Add simulation source")
r = call_atomic("vivado_add_sim_source", TB_PATH)
check(r, "add sim source")

# =====================================================================
# Step 3: Set sim top
# =====================================================================
banner("Step 3: Set simulation top")
r = call_atomic("vivado_set_sim_top", "tb_touch_led_water")
check(r, "set sim top")

# =====================================================================
# Step 4: Launch simulation
# =====================================================================
banner("Step 4: Launch simulation")
r = call_atomic("vivado_launch_sim")
check(r, "launch_sim")

# =====================================================================
# Step 5: Wait for sim to finish
# =====================================================================
banner("Step 5: Wait for simulation completion")
# Poll log file changes
log_changed = False
last_log = ""
for i in range(30):
    time.sleep(2)
    r = call_atomic("vivado_sim_is_running")
    is_running = r.get("ok") and r.get("result", {}).get("running", False)

    # Try reading log
    log_r = call_atomic("vivado_get_sim_log", tail=50)
    if log_r.get("ok"):
        current = log_r.get("result", {}).get("log", "")
        if current != last_log and current:
            log_changed = True
            last_log = current

    if not is_running:
        print(f"  Sim finished after {(i+1)*2}s")
        break
else:
    print("  Sim poll timeout (60s)")

# =====================================================================
# Step 6: Read simulation log
# =====================================================================
banner("Step 6: Read simulation log")
r = call_atomic("vivado_get_sim_log", tail=100)
if check(r, "get_sim_log"):
    log = r.get("result", {}).get("log", "")
    if "$finish" in log or "Simulation Finished" in log or "simulation finished" in log.lower():
        print("        [PASS] $finish detected — simulation completed normally")
    else:
        print("        [INFO] Checking log for pass/fail indicators...")
        # Show last lines
        for line in log.strip().splitlines()[-10:]:
            print(f"        | {line}")

# =====================================================================
# Step 7: Close simulation
# =====================================================================
banner("Step 7: Close simulation")
r = call_atomic("vivado_close_sim")
check(r, "close_sim")

# =====================================================================
# Summary
# =====================================================================
banner("Simulation Test Summary")
total = passed + failed
print(f"  Passed: {passed}/{total}")
print(f"  Failed: {failed}/{total}")
