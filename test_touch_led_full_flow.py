"""
Full-flow test: create touch_led project, synthesize, implement, simulate.

Tests all 4 phases of brain functionality in a real project flow.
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


def check(r, label):
    ok = r.get("ok")
    tag = "OK" if ok else "FAIL"
    print(f"  [{tag}] {label}")
    for key in ("error", "details", "reason", "action_taken", "final_state",
                 "elapsed_seconds", "project_name"):
        if key in r:
            v = r[key]
            print(f"        {key}: {v}")
    if ok and "result" in r:
        inner = r["result"]
        if isinstance(inner, dict):
            for k, v in inner.items():
                s = str(v)
                if len(s) > 120:
                    s = s[:120] + "..."
                print(f"        {k}: {s}")
    return ok


# Paths
BASE = "E:/FPGA_Project_auto/touch_led"
RTL = [
    f"{BASE}/rtl/touch_led_water.v",
    f"{BASE}/rtl/touch_detector.v",
    f"{BASE}/rtl/water_light_ctrl.v",
]
XDC = f"{BASE}/xdc/touch_led.xdc"
PRJ = f"{BASE}/prj"
TOP = "touch_led_water"
PART = "xc7z020clg400-2"

st = SourceTracker()
executor = Executor(call_atomic, RunStateMachine, st)
failed = 0

# =====================================================================
# Step 1: Create project
# =====================================================================
banner("Step 1: Create Vivado project")
r = executor.ensure_project("touch_led", PRJ, PART)
if not check(r, "create project"):
    print("  Trying close + retry...")
    call_atomic("vivado_close_project")
    r = executor.ensure_project("touch_led", PRJ, PART)
    check(r, "create project (retry)")

# =====================================================================
# Step 2: Add RTL sources
# =====================================================================
banner("Step 2: Add RTL sources")
for src in RTL:
    r = call_atomic("vivado_add_source", src)
    check(r, f"add {os.path.basename(src)}")

# =====================================================================
# Step 3: Add XDC constraint
# =====================================================================
banner("Step 3: Add constraint")
r = call_atomic("vivado_add_constraint", XDC)
check(r, "add XDC")

# =====================================================================
# Step 4: Set top module
# =====================================================================
banner("Step 4: Set top module")
r = call_atomic("vivado_set_top", TOP)
check(r, f"set_top {TOP}")

# =====================================================================
# Step 5: Smart launch synthesis
# =====================================================================
banner("Step 5: Synthesize")
r = executor.smart_launch("synth_1")
check(r, "smart_launch synth_1")

# =====================================================================
# Step 6: Wait for synthesis
# =====================================================================
banner("Step 6: Wait for synthesis")
r = executor.smart_wait("synth_1", timeout=600, interval=5)
synth_ok = check(r, "smart_wait synth_1")

if not synth_ok:
    # Get log to diagnose
    log_r = call_atomic("vivado_get_run_log", "synth_1", tail=80)
    if log_r.get("ok"):
        print("  SYNTH LOG (tail):")
        print(f"  {log_r.get('result', {}).get('log', '')[-500:]}")

# =====================================================================
# Step 7: Launch implementation
# =====================================================================
banner("Step 7: Implement")
r = executor.smart_launch("impl_1")
check(r, "smart_launch impl_1")

# =====================================================================
# Step 8: Wait for implementation
# =====================================================================
banner("Step 8: Wait for implementation")
r = executor.smart_wait("impl_1", timeout=600, interval=5)
impl_ok = check(r, "smart_wait impl_1")

# =====================================================================
# Step 9: Project summary
# =====================================================================
banner("Step 9: Project summary")
r = executor.get_project_summary()
if check(r, "project_summary"):
    runs = r.get("runs", [])
    for run in runs:
        print(f"        run: {run['name']} -> {run['status']} ({run['progress']})")
    reports = r.get("reports", {})
    for k, v in reports.items():
        print(f"        report {k}: {v[:100]}..." if len(str(v)) > 100 else f"        report {k}: {v}")
    msgs = r.get("messages", {})
    if msgs.get("count", 0) > 0:
        print(f"        messages: {msgs.get('count')} warnings/errors")

# =====================================================================
# Step 10: Simulation
# =====================================================================
banner("Step 10: Simulation")
# Add sim source
tb_path = f"{BASE}/sim/tb_touch_led_water.v"
r = call_atomic("vivado_add_sim_source", tb_path)
check(r, "add sim source")

# Set sim top
r = call_atomic("vivado_set_sim_top", "tb_touch_led_water")
check(r, "set sim top")

# Launch sim
r = call_atomic("vivado_launch_sim")
check(r, "launch_sim")

# Restart
r = call_atomic("vivado_restart_sim")
check(r, "restart_sim")

# Run sim (all)
r = call_atomic("vivado_run_sim")
check(r, "run_sim")

# Wait for sim to finish (poll is_running)
import time
for i in range(60):
    r = call_atomic("vivado_sim_is_running")
    if r.get("ok") and not r.get("result", {}).get("running", True):
        print(f"  Sim finished after {i*2}s")
        break
    time.sleep(2)
else:
    print("  Sim timeout (120s)")

# Get sim log
r = call_atomic("vivado_get_sim_log", tail=80)
if check(r, "get_sim_log"):
    log = r.get("result", {}).get("log", "")
    # Check for $finish / pass indicators
    if "$finish" in log:
        print("        $finish found -> simulation completed")
    print(f"        Log tail: {log[-400:]}")

# Close sim
call_atomic("vivado_close_sim")

# =====================================================================
# Final: List all
# =====================================================================
banner("Final State")
r = call_atomic("vivado_list_sources")
if r.get("ok"):
    srcs = r.get("result", {}).get("sources", [])
    print(f"  Sources ({len(srcs)}):")
    for s in srcs:
        print(f"    {s}")

r = call_atomic("vivado_list_runs")
if r.get("ok"):
    runs = r.get("result", {}).get("runs", [])
    print(f"  Runs ({len(runs)}):")
    for run in runs:
        print(f"    {run['name']}: {run['status']} ({run['progress']})")

print(f"\n{'='*60}")
print("  touch_led full-flow test completed")
print(f"{'='*60}")
