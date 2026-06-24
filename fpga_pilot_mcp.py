import json
import socket
from typing import Any

from mcp.server.fastmcp import FastMCP

BRIDGE_HOST = "127.0.0.1"
BRIDGE_PORT = 10098
BRIDGE_TIMEOUT_SECONDS = 60

mcp = FastMCP("fpga-pilot")


def send_bridge_command(command: str) -> dict[str, Any]:
    """
    Send a single-line command to the Vivado Tcl Bridge and parse JSON response.
    """
    try:
        with socket.create_connection(
            (BRIDGE_HOST, BRIDGE_PORT),
            timeout=BRIDGE_TIMEOUT_SECONDS,
        ) as s:
            s.sendall((command.strip() + "\n").encode("utf-8"))
            data = s.recv(65536)

        text = data.decode("utf-8", errors="replace").strip()

        if not text:
            return {
                "ok": False,
                "error": "Empty response from Vivado Tcl Bridge",
            }

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return {
                "ok": False,
                "error": "Bridge returned non-JSON response",
                "raw": text,
            }

    except ConnectionRefusedError:
        return {
            "ok": False,
            "error": (
                "Cannot connect to Vivado Tcl Bridge on 127.0.0.1:10098. "
                "Make sure Vivado is open and fpga_pilot::start_server 10098 has been executed."
            ),
        }
    except TimeoutError:
        return {
            "ok": False,
            "error": "Connection to Vivado Tcl Bridge timed out",
        }
    except OSError as e:
        return {
            "ok": False,
            "error": f"Socket error while connecting to Vivado Tcl Bridge: {e}",
        }


@mcp.tool()
def vivado_ping() -> dict[str, Any]:
    """
    Check whether the persistent Vivado Tcl Bridge is reachable.
    """
    return send_bridge_command("ping")


@mcp.tool()
def vivado_version() -> dict[str, Any]:
    """
    Return the Vivado version from the current persistent Vivado session.
    """
    return send_bridge_command("version")


@mcp.tool()
def vivado_state() -> dict[str, Any]:
    """
    Return the current Vivado project state from the persistent Vivado session.
    """
    return send_bridge_command("state")


@mcp.tool()
def vivado_list_sources() -> dict[str, Any]:
    """
    List source files in the current Vivado project.
    """
    return send_bridge_command("list_sources")


@mcp.tool()
def vivado_list_constraints() -> dict[str, Any]:
    """
    List constraint files in the current Vivado project.
    """
    return send_bridge_command("list_constraints")


@mcp.tool()
def vivado_list_runs() -> dict[str, Any]:
    """
    List synthesis and implementation runs in the current Vivado project.
    """
    return send_bridge_command("list_runs")

@mcp.tool()
def vivado_add_source(path: str) -> dict[str, Any]:
    """
    Add a Verilog/SystemVerilog/VHDL source file to sources_1 in the current Vivado project.
    """
    return send_bridge_command(f"add_source {path}")


@mcp.tool()
def vivado_add_constraint(path: str) -> dict[str, Any]:
    """
    Add an XDC constraint file to constrs_1 in the current Vivado project.
    """
    return send_bridge_command(f"add_constraint {path}")

@mcp.tool()
def vivado_set_top(top: str) -> dict[str, Any]:
    """
    Set the top module/entity name for the current Vivado project.
    """
    return send_bridge_command(f"set_top {top}")

@mcp.tool()
def vivado_launch_synth(run_name: str = "synth_1") -> dict:
    """
    Launch synthesis run in the current project.
    """
    return send_bridge_command(f"launch_synth {run_name}")

@mcp.tool()
def vivado_launch_impl(run_name: str = "impl_1") -> dict:
    """
    Launch implementation run in the current project.
    """
    return send_bridge_command(f"launch_impl {run_name}")

@mcp.tool()
def vivado_get_run_status(run_name: str) -> dict:
    """
    Query the status of a given run.
    """
    return send_bridge_command(f"get_run_status {run_name}")

@mcp.tool()
def vivado_reset_run(run_name: str) -> dict:
    """
    Reset a run in the current Vivado project.
    After reset, the run returns to NOT_STARTED state.
    """
    return send_bridge_command(f"reset_run {run_name}")

@mcp.tool()
def vivado_create_project(name: str, path: str, part: str) -> dict:
    """
    Create a new Vivado project.

    Args:
        name: Project name (e.g. "led_test").
        path: Project directory path (e.g. "E:/test/demo").
        part: FPGA part name (e.g. "xc7z020clg400-2").
    """
    return send_bridge_command(f"create_project {name} {path} {part}")

@mcp.tool()
def vivado_open_project(path: str) -> dict:
    """
    Open an existing Vivado project (.xpr file).

    Args:
        path: Path to the .xpr file or project directory.
    """
    return send_bridge_command(f"open_project {path}")

@mcp.tool()
def vivado_close_project() -> dict:
    """
    Close the currently open Vivado project.
    """
    return send_bridge_command("close_project")

@mcp.tool()
def vivado_get_run_log(run_name: str, tail: int = None) -> dict:
    """
    Get the log file contents for a synthesis/implementation run.

    Args:
        run_name: Run name (e.g. "synth_1", "impl_1").
        tail: If set, return only the last N lines of the log.
    """
    cmd = f"get_run_log {run_name}"
    if tail is not None:
        cmd += f" {tail}"
    return send_bridge_command(cmd)

@mcp.tool()
def vivado_get_messages(severity: str = None) -> dict:
    """
    Get Vivado messages (warnings, errors, critical warnings).

    Args:
        severity: Optional filter (e.g. "ERROR", "WARNING", "CRITICAL_WARNING").
                  If None, returns all WARNING/ERROR/CRITICAL_WARNING messages.
    """
    if severity:
        return send_bridge_command(f"get_messages {severity}")
    return send_bridge_command("get_messages")

@mcp.tool()
def vivado_report_utilization(run_name: str) -> dict:
    """
    Generate and return the utilization report for a completed run.

    Args:
        run_name: Run name (e.g. "impl_1"). Must be in COMPLETE state.
    """
    return send_bridge_command(f"report_utilization {run_name}")

@mcp.tool()
def vivado_report_timing_summary(run_name: str) -> dict:
    """
    Generate and return the timing summary for a completed run.

    Args:
        run_name: Run name (e.g. "impl_1"). Must be in COMPLETE state.
    """
    return send_bridge_command(f"report_timing_summary {run_name}")

# ==================================================================
# Simulation tools
# ==================================================================

@mcp.tool()
def vivado_add_sim_source(path: str) -> dict:
    """
    Add a Verilog/SystemVerilog/VHDL source file to sim_1 fileset.

    Args:
        path: Absolute path to the source file.
    """
    return send_bridge_command(f"add_sim_source {path}")

@mcp.tool()
def vivado_set_sim_top(top: str) -> dict:
    """
    Set the top module/entity for simulation (sim_1 fileset).

    Args:
        top: Top module name.
    """
    return send_bridge_command(f"set_sim_top {top}")

@mcp.tool()
def vivado_launch_sim() -> dict:
    """
    Launch the Vivado simulation. Creates the xsim kernel.
    """
    return send_bridge_command("launch_sim")

@mcp.tool()
def vivado_restart_sim() -> dict:
    """
    Restart the simulation, resetting simulation time to 0.
    """
    return send_bridge_command("restart_sim")

@mcp.tool()
def vivado_run_sim(time_ns: int = None) -> dict:
    """
    Run the simulation for the specified time or until $finish.

    Args:
        time_ns: Simulation time in nanoseconds (None = run all).
    """
    if time_ns is not None:
        return send_bridge_command(f"run_sim {time_ns}")
    return send_bridge_command("run_sim")

@mcp.tool()
def vivado_sim_is_running() -> dict:
    """
    Check whether the simulation is currently running.
    Returns {"ok": true, "result": {"running": bool}}.
    """
    return send_bridge_command("sim_is_running")

@mcp.tool()
def vivado_get_sim_log(tail: int = 200) -> dict:
    """
    Get the simulation transcript log.

    Args:
        tail: Return only the last N lines (default: 200).
    """
    return send_bridge_command(f"get_sim_log {tail}")

@mcp.tool()
def vivado_close_sim() -> dict:
    """
    Close the current simulation.
    """
    return send_bridge_command("close_sim")

# ==================================================================
# IP core tools
# ==================================================================

@mcp.tool()
def vivado_list_ips() -> dict:
    """List all IP cores in the current Vivado project."""
    return send_bridge_command("list_ips")

@mcp.tool()
def vivado_create_ip(name: str, vendor: str = "xilinx.com",
                     library: str = "ip", version: str = "1.0",
                     module_name: str = "") -> dict:
    """
    Create an IP core in the current Vivado project.

    Args:
        name: IP core name (e.g. "clk_wiz", "blk_mem_gen").
        vendor: Vendor (default: xilinx.com).
        library: Library (default: ip).
        version: IP version (default: 1.0).
        module_name: Custom module name for the IP instance.
    """
    if not module_name:
        module_name = f"{name}_0"
    cmd = f"create_ip {name} {vendor} {library} {version} {module_name}"
    return send_bridge_command(cmd)

@mcp.tool()
def vivado_set_ip_properties(module_name: str, properties: dict) -> dict:
    """
    Configure properties of an IP core.

    Args:
        module_name: IP instance name (e.g. "clk_wiz_0").
        properties: Dict of CONFIG.* property values.
                    e.g. {"CONFIG.PRIM_IN_FREQ": "50.000"}
    """
    pairs = []
    for k, v in properties.items():
        pairs.append(f"{k}={v}")
    props_str = ";;".join(pairs)
    return send_bridge_command(f"set_ip_properties {module_name} {props_str}")

@mcp.tool()
def vivado_generate_ip(module_name: str) -> dict:
    """
    Generate output products for an IP core.

    Args:
        module_name: IP instance name (e.g. "clk_wiz_0").
    """
    return send_bridge_command(f"generate_ip_targets {module_name}")

if __name__ == "__main__":
    mcp.run()