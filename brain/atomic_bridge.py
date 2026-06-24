# brain/atomic_bridge.py
# The ONLY module in brain/ that imports from fpga_pilot_mcp.
# All brain/*.py must call atomic tools through this bridge.
# Iron rule: brain → atomic_bridge → fpga_pilot_mcp → Tcl Bridge

import sys
import os

# Ensure parent directory (fpga_pilot/) is on sys.path so that
# "from fpga_pilot_mcp import ..." works from any working directory.
_PARENT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

from fpga_pilot_mcp import (  # noqa: E402
    vivado_ping,
    vivado_version,
    vivado_state,
    vivado_list_sources,
    vivado_list_constraints,
    vivado_list_runs,
    vivado_add_source,
    vivado_add_constraint,
    vivado_set_top,
    vivado_launch_synth,
    vivado_launch_impl,
    vivado_get_run_status,
    vivado_reset_run,
    vivado_create_project,
    vivado_open_project,
    vivado_close_project,
    vivado_get_run_log,
    vivado_get_messages,
    vivado_report_utilization,
    vivado_report_timing_summary,
    vivado_add_sim_source,
    vivado_set_sim_top,
    vivado_launch_sim,
    vivado_restart_sim,
    vivado_run_sim,
    vivado_sim_is_running,
    vivado_get_sim_log,
    vivado_close_sim,
    vivado_list_ips,
    vivado_create_ip,
    vivado_set_ip_properties,
    vivado_generate_ip,
)

# Registry: func_name → callable
_ATOMIC_FUNCS = {
    "vivado_ping": vivado_ping,
    "vivado_version": vivado_version,
    "vivado_state": vivado_state,
    "vivado_list_sources": vivado_list_sources,
    "vivado_list_constraints": vivado_list_constraints,
    "vivado_list_runs": vivado_list_runs,
    "vivado_add_source": vivado_add_source,
    "vivado_add_constraint": vivado_add_constraint,
    "vivado_set_top": vivado_set_top,
    "vivado_launch_synth": vivado_launch_synth,
    "vivado_launch_impl": vivado_launch_impl,
    "vivado_get_run_status": vivado_get_run_status,
    "vivado_reset_run": vivado_reset_run,
    "vivado_create_project": vivado_create_project,
    "vivado_open_project": vivado_open_project,
    "vivado_close_project": vivado_close_project,
    "vivado_get_run_log": vivado_get_run_log,
    "vivado_get_messages": vivado_get_messages,
    "vivado_report_utilization": vivado_report_utilization,
    "vivado_report_timing_summary": vivado_report_timing_summary,
    "vivado_add_sim_source": vivado_add_sim_source,
    "vivado_set_sim_top": vivado_set_sim_top,
    "vivado_launch_sim": vivado_launch_sim,
    "vivado_restart_sim": vivado_restart_sim,
    "vivado_run_sim": vivado_run_sim,
    "vivado_sim_is_running": vivado_sim_is_running,
    "vivado_get_sim_log": vivado_get_sim_log,
    "vivado_close_sim": vivado_close_sim,
    "vivado_list_ips": vivado_list_ips,
    "vivado_create_ip": vivado_create_ip,
    "vivado_set_ip_properties": vivado_set_ip_properties,
    "vivado_generate_ip": vivado_generate_ip,
}


def call_atomic(func_name: str, *args, **kwargs) -> dict:
    """
    Unified call entry point for all atomic operations.

    Args:
        func_name: Name of the atomic function (e.g. "vivado_ping").
        *args, **kwargs: Passed directly to the atomic function.

    Returns:
        dict with at least {"ok": bool}. On error, {"ok": false, "error": str}.
    """
    func = _ATOMIC_FUNCS.get(func_name)

    if func is None:
        return {
            "ok": False,
            "error": f"Unknown atomic function: {func_name}",
        }

    try:
        return func(*args, **kwargs)
    except Exception as e:
        return {
            "ok": False,
            "error": f"Atomic call '{func_name}' raised: {e}",
        }


def list_atomic_funcs() -> list[str]:
    """Return the names of all registered atomic functions."""
    return sorted(_ATOMIC_FUNCS.keys())
