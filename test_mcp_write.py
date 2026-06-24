from fpga_pilot_mcp import (
    vivado_ping,
    vivado_version,
    vivado_state,
    vivado_list_sources,
    vivado_list_constraints,
    vivado_list_runs,
    vivado_add_source,
    vivado_add_constraint,
    vivado_set_top,
)

rtl_file = "E:/FPGA_Project_auto/mcp_write_test/led.v"
xdc_file = "E:/FPGA_Project_auto/mcp_write_test/led.xdc"

print(">>> vivado_ping")
print(vivado_ping())
print()

print(">>> vivado_version")
print(vivado_version())
print()

print(">>> vivado_state before")
print(vivado_state())
print()

print(">>> vivado_list_sources before")
print(vivado_list_sources())
print()

print(">>> vivado_list_constraints before")
print(vivado_list_constraints())
print()

print(">>> vivado_add_source")
print(vivado_add_source(rtl_file))
print()

print(">>> vivado_add_constraint")
print(vivado_add_constraint(xdc_file))
print()

print(">>> vivado_set_top")
print(vivado_set_top("led"))
print()

print(">>> vivado_state after")
print(vivado_state())
print()

print(">>> vivado_list_sources after")
print(vivado_list_sources())
print()

print(">>> vivado_list_constraints after")
print(vivado_list_constraints())
print()

print(">>> vivado_list_runs")
print(vivado_list_runs())
print()