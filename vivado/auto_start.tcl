# auto_start.tcl
# Automatically sourced by Vivado on launch.
# Loads the fpga-pilot bridge and starts the TCP server.
# Usage: vivado -mode gui -source E:/FPGA_Project_test/fpga_pilot/vivado/auto_start.tcl

set script_dir [file dirname [file normalize [info script]]]
source [file join $script_dir fpga_pilot_bridge.tcl]
fpga_pilot::start_server 10098
