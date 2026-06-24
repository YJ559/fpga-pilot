# brain.py
# fpga-pilot MCP Server — single registration entry point (production mode).
#
# Iron rules:
#   - brain.py NEVER imports fpga_pilot_mcp directly.
#   - All atomic calls go through brain.atomic_bridge.call_atomic.
#   - This is the ONLY MCP server registered in settings.local.json.
#
# Debug mode (manual, temporary):
#   python fpga_pilot_mcp.py    # direct atomic tools, bypasses brain

from typing import Any

from mcp.server.fastmcp import FastMCP

# brain/ imports only — never fpga_pilot_mcp directly
from brain.atomic_bridge import call_atomic
from brain.state_machine import RunStateMachine
from brain.source_tracker import SourceTracker
from brain.planner import Planner
from brain.executor import Executor
from brain.launcher import launch_vivado, is_vivado_installed
from brain.ip_factory import ip_factory
from brain.config import DEFAULT_RUN_TIMEOUT, DEFAULT_POLL_INTERVAL

# ------------------------------------------------------------------
# Singleton instances — persist across calls within this server process
# ------------------------------------------------------------------
_source_tracker = SourceTracker()
_planner = Planner(call_atomic, RunStateMachine, _source_tracker)
_executor = Executor(call_atomic, RunStateMachine, _source_tracker, _planner)

# ------------------------------------------------------------------
# MCP Server — the only one registered in production
# ------------------------------------------------------------------
mcp = FastMCP("fpga-pilot")


# ==================================================================
# Vivado lifecycle
# ==================================================================

@mcp.tool()
def vivado_auto_launch(timeout: int = 120) -> dict[str, Any]:
    """
    Automatically launch Vivado GUI, load the fpga-pilot Tcl bridge,
    and start the TCP server on port 10098.

    If Vivado is already running with the bridge, returns immediately.

    Args:
        timeout: Maximum seconds to wait for Vivado to start (default: 120).

    Returns:
        {"ok": bool, "ready_in_seconds": float, "details": str}
    """
    return launch_vivado(timeout=timeout)


# ==================================================================
# IP core factory
# ==================================================================

@mcp.tool()
def vivado_create_clk_wiz(input_mhz: float,
                          outputs: dict[str, float] = None,
                          module_name: str = "clk_wiz_0") -> dict[str, Any]:
    """
    Create a Clocking Wizard IP (MMCM/PLL) with auto-configuration.

    Args:
        input_mhz: Input clock frequency in MHz (e.g. 50.0).
        outputs: Dict of output names → frequencies in MHz.
                 e.g. {"clk_out1": 100.0, "clk_out2": 25.0}
                 Default: single 100MHz output.
        module_name: Custom IP instance name.
    """
    return ip_factory.create_clk_wiz(input_mhz, outputs, module_name)


@mcp.tool()
def vivado_create_bram(data_width: int = 32,
                       depth: int = 1024,
                       module_name: str = "bram_0",
                       memory_type: str = "Single_Port_RAM",
                       write_mode: str = "READ_FIRST") -> dict[str, Any]:
    """
    Create a Block Memory Generator (BRAM) IP.

    Args:
        data_width: Data width in bits (default: 32).
        depth: Memory depth (default: 1024).
        module_name: Custom IP instance name.
        memory_type: "Single_Port_RAM" | "Simple_Dual_Port_RAM" |
                     "True_Dual_Port_RAM" | "Single_Port_ROM" | "Dual_Port_ROM"
        write_mode: "READ_FIRST" | "WRITE_FIRST" | "NO_CHANGE"
    """
    return ip_factory.create_bram(data_width, depth, module_name,
                                  memory_type, write_mode)


@mcp.tool()
def vivado_create_ila(probe_count: int = 1,
                      probe_widths: list[int] = None,
                      sample_depth: int = 1024,
                      module_name: str = "ila_0") -> dict[str, Any]:
    """
    Create an ILA (Integrated Logic Analyzer) debug core for
    capturing internal signals on hardware.

    Args:
        probe_count: Number of probe ports (default: 1).
        probe_widths: List of bits per probe (default: [32]).
        sample_depth: Sample buffer size (default: 1024).
        module_name: Custom IP instance name.
    """
    return ip_factory.create_ila(probe_count, probe_widths,
                                 sample_depth, module_name)


@mcp.tool()
def vivado_create_fifo(data_width: int = 32,
                       depth: int = 1024,
                       module_name: str = "fifo_0",
                       fifo_type: str = "Independent_Clocks") -> dict[str, Any]:
    """
    Create a FIFO Generator IP.

    Args:
        data_width: Data width in bits (default: 32).
        depth: FIFO depth (default: 1024).
        module_name: Custom IP instance name.
        fifo_type: "Independent_Clocks" (async) | "Common_Clock" (sync).
    """
    return ip_factory.create_fifo(data_width, depth, module_name, fifo_type)


@mcp.tool()
def vivado_create_axi_gpio(gpio_width: int = 4,
                           module_name: str = "axi_gpio_0",
                           dual_channel: bool = False,
                           intr: bool = False) -> dict[str, Any]:
    """
    Create an AXI GPIO IP for Zynq PS-PL communication.

    Args:
        gpio_width: GPIO bus width (default: 4).
        module_name: Custom IP instance name.
        dual_channel: Enable GPIO2 channel.
        intr: Enable interrupt output.
    """
    return ip_factory.create_axi_gpio(gpio_width, module_name,
                                      dual_channel, intr)


@mcp.tool()
def vivado_create_multi_ip(specs: list[dict]) -> list[dict]:
    """
    Batch-create multiple IP cores from a specification list.

    Args:
        specs: List of IP specs, each with a "type" key:
            [{"type": "clk_wiz", "input_mhz": 50, "outputs": {"clk_out1": 100}},
             {"type": "bram", "data_width": 32, "depth": 2048},
             {"type": "ila", "probe_count": 3, "probe_widths": [8, 8, 4]}]

    Returns:
        List of creation results.
    """
    return ip_factory.create_multi_ip(specs)


# ==================================================================
# Read-only pass-through tools (safe escape hatch)
# These directly mirror atomic tools for emergency access.
# ==================================================================

@mcp.tool()
def vivado_ping() -> dict[str, Any]:
    """
    Check whether the persistent Vivado Tcl Bridge is reachable.
    Escape hatch — always available.
    """
    return call_atomic("vivado_ping")


@mcp.tool()
def vivado_state() -> dict[str, Any]:
    """
    Return the current Vivado project state (open/name/path/top).
    Escape hatch — always available.
    """
    return call_atomic("vivado_state")


@mcp.tool()
def vivado_list_sources() -> dict[str, Any]:
    """
    List source files in the current Vivado project (sources_1).
    """
    return call_atomic("vivado_list_sources")


@mcp.tool()
def vivado_list_constraints() -> dict[str, Any]:
    """
    List constraint files in the current Vivado project (constrs_1).
    """
    return call_atomic("vivado_list_constraints")


@mcp.tool()
def vivado_list_runs() -> dict[str, Any]:
    """
    List all synthesis and implementation runs with their status and progress.
    """
    return call_atomic("vivado_list_runs")


# ==================================================================
# Project management
# ==================================================================

@mcp.tool()
def vivado_ensure_project(name: str, path: str, part: str) -> dict[str, Any]:
    """
    Ensure a Vivado project exists and is open.

    If the project is already open, returns its current state.
    If it exists on disk but is not open, attempts to open it.
    If it does not exist, creates a new project.

    Args:
        name: Project name (e.g. "led_test").
        path: Project directory path (e.g. "E:/test/demo").
        part: FPGA part name (e.g. "xc7z020clg400-2").
    """
    return _executor.ensure_project(name, path, part)


# ==================================================================
# Smart run operations (state-machine aware)
# ==================================================================

@mcp.tool()
def vivado_smart_launch(run_name: str) -> dict[str, Any]:
    """
    Smart-launch a Vivado run (synthesis or implementation) with state-machine
    awareness.

    Automatically:
      1. Queries the current run status.
      2. If UNKNOWN, reports and refuses (query status first).
      3. If NOT_STARTED, launches directly.
      4. If COMPLETE/ERROR/ABORTED/OUTDATED/STALE, resets first, then launches.
      5. If QUEUED/RUNNING/BLOCKED, refuses with explanation.

    Args:
        run_name: Run name (e.g. "synth_1", "impl_1").
    """
    return _executor.smart_launch(run_name)


@mcp.tool()
def vivado_smart_wait(run_name: str,
                      timeout: int = DEFAULT_RUN_TIMEOUT,
                      interval: int = DEFAULT_POLL_INTERVAL) -> dict[str, Any]:
    """
    Wait for a Vivado run to complete by polling its status.

    Args:
        run_name: Run name (e.g. "synth_1", "impl_1").
        timeout: Maximum seconds to wait (default: 300).
        interval: Seconds between status polls (default: 5).
    """
    return _executor.smart_wait(run_name, timeout=timeout, interval=interval)


# ==================================================================
# Log and report tools
# ==================================================================

@mcp.tool()
def vivado_get_run_log(run_name: str, tail: int = None) -> dict[str, Any]:
    """
    Get the log file contents for a synthesis/implementation run.

    Args:
        run_name: Run name (e.g. "synth_1", "impl_1").
        tail: If set, return only the last N lines of the log.
    """
    return call_atomic("vivado_get_run_log", run_name, tail=tail)


@mcp.tool()
def vivado_get_messages(severity: str = None) -> dict[str, Any]:
    """
    Get Vivado messages (warnings, errors, critical warnings).

    Args:
        severity: Optional filter (e.g. "ERROR", "WARNING").
                  If None, returns all WARNING/ERROR/CRITICAL_WARNING messages.
    """
    return call_atomic("vivado_get_messages", severity=severity)


@mcp.tool()
def vivado_get_project_summary() -> dict[str, Any]:
    """
    Aggregate project state, run statuses, warnings/errors, and reports
    into a single comprehensive summary.

    Includes utilization and timing reports for completed runs,
    and error log tails for failed runs.
    """
    return _executor.get_project_summary()


# ==================================================================
# Simulation tools
# ==================================================================

@mcp.tool()
def vivado_run_simulation_full(top: str, sources: list[str],
                               time_ns: int = None,
                               timeout: int = 300,
                               idle_timeout: int = 30) -> dict[str, Any]:
    """
    Run a complete simulation flow: add sources, set top, launch,
    run, and poll until completion.

    Three termination conditions (checked in priority order):
      1. sim_is_running() == false — kernel exited
      2. Transcript output goes idle for > idle_timeout seconds
      3. Total elapsed > timeout seconds

    Args:
        top: Top module name.
        sources: List of source file paths for simulation.
        time_ns: Simulation time in nanoseconds (None = run until $finish).
        timeout: Maximum total seconds to wait (default: 300).
        idle_timeout: Seconds of no output before declaring done (default: 30).
    """
    return _executor.run_simulation_full(
        top, sources, time_ns=time_ns,
        timeout=timeout, idle_timeout=idle_timeout
    )


# ==================================================================
# Entry point
# ==================================================================

if __name__ == "__main__":
    mcp.run()
