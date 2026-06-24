"""
Test brain.py IP Factory (Phase 5.5) end-to-end.

Prerequisites:
    1. Vivado GUI open with touch_led project.
    2. Tcl Bridge running with Phase 5.5 commands.

Usage:
    python test_brain_ip_factory.py

Tests:
    1. create_clk_wiz (50MHz → 100MHz)
    2. create_bram (32-bit, 1024 deep)
    3. create_ila (3 probes: 8, 8, 4 bits)
    4. create_fifo (async, 16-bit, 512 deep)
    5. list_ips — verify all 4 IPs exist
    6. create_multi_ip (batch: clk_wiz + bram)
    7. list_ips — verify batch IPs
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from brain.atomic_bridge import call_atomic
from brain.ip_factory import ip_factory


def banner(title: str):
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


passed = 0
failed = 0

def check(r, label):
    global passed, failed
    ok = r.get("ok") if isinstance(r, dict) else False
    if ok: passed += 1
    else: failed += 1
    tag = "OK" if ok else "FAIL"
    print(f"  [{tag}] {label}")
    for key in ("error", "module_name", "ip_type", "details"):
        if key in r:
            print(f"        {key}: {r[key]}")
    if ok and isinstance(r, dict):
        props = r.get("properties", {})
        if props:
            print(f"        properties: {len(props)} keys")
            for k, v in list(props.items())[:3]:
                print(f"          {k}: {v}")
    return ok


# =====================================================================
banner("Test 1: create_clk_wiz (50MHz → 100MHz)")
r = ip_factory.create_clk_wiz(50.0, {"clk_out1": 100.0}, module_name="clk_wiz_test")
check(r, "clk_wiz")

banner("Test 2: create_bram (32-bit, 1024 deep)")
r = ip_factory.create_bram(32, 1024, module_name="bram_test")
check(r, "bram")

banner("Test 3: create_ila (3 probes)")
r = ip_factory.create_ila(probe_count=3, probe_widths=[8, 8, 4],
                           module_name="ila_test")
check(r, "ila")

banner("Test 4: create_fifo (async, 16-bit, 512 deep)")
r = ip_factory.create_fifo(16, 512, module_name="fifo_test")
check(r, "fifo")

banner("Test 5: list_ips (verify all 4)")
r = call_atomic("vivado_list_ips")
if check(r, "list_ips"):
    ips = r.get("result", {}).get("ips", [])
    for ip in ips:
        print(f"        {ip.get('name')}: {ip.get('vlnv')}")

banner("Test 6: create_multi_ip (batch)")
specs = [
    {"type": "clk_wiz", "input_mhz": 100, "outputs": {"clk_out1": 25},
     "module_name": "clk_wiz_batch"},
    {"type": "bram", "data_width": 64, "depth": 512,
     "module_name": "bram_batch"},
]
results = ip_factory.create_multi_ip(specs)
for i, r in enumerate(results):
    check(r, f"batch[{i}]")

banner("Test 7: list_ips (verify all)")
r = call_atomic("vivado_list_ips")
if check(r, "list_ips"):
    ips = r.get("result", {}).get("ips", [])
    for ip in ips:
        print(f"        {ip.get('name')}: {ip.get('vlnv')}")
    print(f"  Total IPs: {len(ips)} (expected 6)")

# =====================================================================
banner("Phase 5.5 Test Summary")
total = passed + failed
print(f"  Passed: {passed}/{total}")
print(f"  Failed: {failed}/{total}")
