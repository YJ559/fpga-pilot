"""
Full-auto IP Factory test — launch Vivado, open project, test each IP type.
Zero manual steps required.
"""

import sys
import os
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from brain.launcher import launch_vivado
from brain.atomic_bridge import call_atomic
from brain.ip_factory import ip_factory


def banner(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


passed = 0
failed = 0

def check(r, label, show_props=True):
    global passed, failed
    ok = r.get("ok") if isinstance(r, dict) else False
    if ok: passed += 1
    else: failed += 1
    tag = "OK" if ok else "FAIL"
    print(f"\n  [{tag}] {label}")
    if not ok:
        print(f"  ERROR: {r.get('error', 'unknown')}")
        return False
    # Show details
    for key in ("module_name", "ip_type"):
        if key in r:
            print(f"  {key}: {r[key]}")
    if show_props:
        props = r.get("properties", {})
        if props:
            print(f"  configured properties ({len(props)}):")
            for k, v in props.items():
                print(f"    {k} = {v}")
    return True


# =====================================================================
# STEP 0: Auto-launch Vivado
# =====================================================================
banner("STEP 0: Auto-launch Vivado + Bridge")
r = launch_vivado(timeout=120)
print(f"  Vivado path: {r.get('vivado_path', 'N/A')}")
print(f"  PID: {r.get('pid', 0)}")
print(f"  Ready in: {r.get('ready_in_seconds', 0)}s")
print(f"  {r.get('details', r.get('error', ''))}")

if not r.get("ok"):
    print("\n  FATAL: Cannot start Vivado. Is it installed?")
    sys.exit(1)

# =====================================================================
# STEP 1: Open project
# =====================================================================
banner("STEP 1: Open touch_led project")
time.sleep(3)  # Let Vivado fully settle
r = call_atomic("vivado_open_project",
                "E:/FPGA_Project_auto/touch_led/prj/touch_led.xpr")
check(r, "open_project", show_props=False)

r = call_atomic("vivado_state")
s = r.get("result", {})
print(f"  Project: {s.get('project_name')} | open: {s.get('project_open')}")

# =====================================================================
# STEP 2: Create Clocking Wizard
# =====================================================================
banner("STEP 2: Create Clocking Wizard (50MHz → 100MHz + 25MHz)")
r = ip_factory.create_clk_wiz(
    50.0,
    {"clk_out1": 100.0, "clk_out2": 25.0},
    module_name="clk_wiz_0"
)
check(r, "clk_wiz (dual output)")

# =====================================================================
# STEP 3: Create BRAM
# =====================================================================
banner("STEP 3: Create Block Memory Generator (32-bit × 2048, Simple Dual Port)")
r = ip_factory.create_bram(
    data_width=32,
    depth=2048,
    memory_type="Simple_Dual_Port_RAM",
    write_mode="READ_FIRST",
    module_name="bram_dp_0"
)
check(r, "BRAM dual-port")

# =====================================================================
# STEP 4: Create ILA
# =====================================================================
banner("STEP 4: Create ILA Logic Analyzer (3 probes: 8+8+4 bits, depth=4096)")
r = ip_factory.create_ila(
    probe_count=3,
    probe_widths=[8, 8, 4],
    sample_depth=4096,
    module_name="ila_debug_0"
)
check(r, "ILA (3 probes, 4K depth)")

# =====================================================================
# STEP 5: Create FIFO
# =====================================================================
banner("STEP 5: Create FIFO Generator (async, 16-bit × 512)")
r = ip_factory.create_fifo(
    data_width=16,
    depth=512,
    fifo_type="Independent_Clocks",
    module_name="fifo_async_0"
)
check(r, "FIFO (async, 16×512)")

# =====================================================================
# STEP 6: Create AXI GPIO
# =====================================================================
banner("STEP 6: Create AXI GPIO (8-bit, dual channel, with interrupt)")
r = ip_factory.create_axi_gpio(
    gpio_width=8,
    dual_channel=True,
    intr=True,
    module_name="axi_gpio_0"
)
check(r, "AXI GPIO (8-bit, dual-channel, intr)")

# =====================================================================
# STEP 7: Verify all IPs
# =====================================================================
banner("STEP 7: List all IPs")
r = call_atomic("vivado_list_ips")
if check(r, "list_ips", show_props=False):
    ips = r.get("result", {}).get("ips", [])
    print(f"\n  Total IPs in project: {len(ips)}")
    for ip in ips:
        print(f"    - {ip.get('name'):20s} | {ip.get('vlnv')}")

# =====================================================================
# STEP 8: Batch creation
# =====================================================================
banner("STEP 8: Batch create 3 IPs via create_multi_ip")
specs = [
    {"type": "clk_wiz", "input_mhz": 100.0,
     "outputs": {"clk_out1": 50.0, "clk_out2": 200.0},
     "module_name": "clk_wiz_batch"},
    {"type": "bram", "data_width": 64, "depth": 4096,
     "memory_type": "True_Dual_Port_RAM",
     "module_name": "bram_batch"},
    {"type": "fifo", "data_width": 8, "depth": 256,
     "fifo_type": "Common_Clock",
     "module_name": "fifo_sync_batch"},
]
results = ip_factory.create_multi_ip(specs)
types = ["clk_wiz_batch", "bram_batch", "fifo_sync_batch"]
for i, r in enumerate(results):
    check(r, f"batch [{types[i]}]")

# =====================================================================
# STEP 9: Final IP list
# =====================================================================
banner("STEP 9: Final IP inventory")
r = call_atomic("vivado_list_ips")
if check(r, "final list_ips", show_props=False):
    ips = r.get("result", {}).get("ips", [])
    print(f"\n  Total IPs in project: {len(ips)} (expecting 8)")
    for ip in ips:
        print(f"    - {ip.get('name'):20s} | {ip.get('vlnv')}")

# =====================================================================
# Summary
# =====================================================================
banner("IP FACTORY TEST SUMMARY")
total = passed + failed
print(f"  Passed: {passed}/{total}")
print(f"  Failed: {failed}/{total}")
print(f"  IPs created: 5 single + 3 batch = 8 total")
if failed == 0:
    print("\n  ALL IP TESTS PASSED")
