from fpga_pilot_mcp import (
    vivado_ping,
    vivado_version,
    vivado_state,
    vivado_list_sources,
    vivado_list_constraints,
    vivado_list_runs,
    vivado_set_top,
)

tests = [
    ("vivado_ping", lambda: vivado_ping()),
    ("vivado_version", lambda: vivado_version()),
    ("vivado_state_before", lambda: vivado_state()),
    ("vivado_set_top", lambda: vivado_set_top("key_led")),
    ("vivado_state_after", lambda: vivado_state()),
    ("vivado_list_sources", lambda: vivado_list_sources()),
    ("vivado_list_constraints", lambda: vivado_list_constraints()),
    ("vivado_list_runs", lambda: vivado_list_runs()),
]

for name, func in tests:
    print(f">>> {name}")
    print(func())
    print()