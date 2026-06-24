# brain/executor.py
# Workflow executor — orchestrates complex multi-step operations.
# Uses Planner for decisions, calls atomic tools for execution.
# Never calls fpga_pilot_mcp directly — uses atomic_bridge.

import time

from brain.state_machine import RunState, RunStateMachine
from brain.source_tracker import SourceTracker
from brain.planner import Planner
from brain.config import (
    DEFAULT_RUN_TIMEOUT,
    DEFAULT_POLL_INTERVAL,
)


class Executor:
    """
    Orchestrates high-level workflows.

    Methods:
      - smart_launch: Launch a run with state-machine awareness.
      - smart_wait: Poll a run until completion with timeout.
      - ensure_project: Ensure a Vivado project is open.
    """

    def __init__(self, call_atomic, state_machine=None,
                 source_tracker=None, planner=None):
        """
        Args:
            call_atomic: Function to call atomic tools (from atomic_bridge).
            state_machine: RunStateMachine instance/class.
            source_tracker: SourceTracker instance.
            planner: Planner instance.
        """
        self.atomic = call_atomic
        self.sm = state_machine or RunStateMachine
        self.st = source_tracker or SourceTracker()
        self.planner = planner or Planner(call_atomic, self.sm, self.st)

    # ------------------------------------------------------------------
    # Smart Launch
    # ------------------------------------------------------------------

    def smart_launch(self, run_name: str) -> dict:
        """
        Smart launch a Vivado run (synth or impl) with state-machine awareness.

        Flow:
          1. Plan the launch (queries status, checks rules).
          2. If reset needed, reset the run.
          3. Launch the run.
          4. Record the snapshot for source tracking.

        Returns:
            {
                "ok": bool,
                "run_name": str,
                "action_taken": str,
                "previous_state": str,
                "new_state": str,
                "details": str,
            }
        """
        plan = self.planner.plan_launch(run_name)
        if not plan.get("ok"):
            return {
                "ok": False,
                "run_name": run_name,
                "action_taken": "none",
                "previous_state": plan.get("current_state", "unknown"),
                "new_state": plan.get("current_state", "unknown"),
                "details": plan.get("reason", "Plan failed"),
            }

        actions = plan.get("actions", [])
        previous_state = plan.get("current_state", "unknown")

        # Execute actions in order
        for action in actions:
            if action == "reset":
                reset_result = self.atomic("vivado_reset_run", run_name)
                if not reset_result.get("ok"):
                    return {
                        "ok": False,
                        "run_name": run_name,
                        "action_taken": "reset_failed",
                        "previous_state": previous_state,
                        "new_state": previous_state,
                        "details": f"Reset failed: {reset_result.get('error')}",
                    }
                self.st.remove_run(run_name)

            elif action == "launch":
                launch_result = self.atomic(
                    "vivado_launch_synth" if "synth" in run_name else "vivado_launch_impl",
                    run_name,
                )
                if not launch_result.get("ok"):
                    return {
                        "ok": False,
                        "run_name": run_name,
                        "action_taken": "launch_failed",
                        "previous_state": previous_state,
                        "new_state": previous_state,
                        "details": f"Launch failed: {launch_result.get('error')}",
                    }

        # Poll for a meaningful post-launch state (Vivado needs a moment)
        new_state = "unknown"
        for _ in range(10):
            time.sleep(0.5)
            status_result = self.atomic("vivado_get_run_status", run_name)
            if status_result.get("ok"):
                inner = status_result.get("result", {})
                raw = inner.get("status", "")
                parsed = self.sm.parse_vivado_status(raw)
                if parsed != RunState.UNKNOWN:
                    new_state = parsed.value
                    break

        # Build summary
        action_taken = plan.get("plan", "unknown")
        details = plan.get("reason", "Launched")

        return {
            "ok": True,
            "run_name": run_name,
            "action_taken": action_taken,
            "previous_state": previous_state,
            "new_state": new_state,
            "details": details,
        }

    # ------------------------------------------------------------------
    # Smart Wait
    # ------------------------------------------------------------------

    def smart_wait(self, run_name: str,
                   timeout: int = DEFAULT_RUN_TIMEOUT,
                   interval: int = DEFAULT_POLL_INTERVAL) -> dict:
        """
        Poll a Vivado run until it reaches a terminal state.

        Args:
            run_name: e.g. "synth_1", "impl_1".
            timeout: Maximum seconds to wait.
            interval: Seconds between polls.

        Returns:
            {
                "ok": bool,
                "run_name": str,
                "final_state": str,
                "progress": str,
                "elapsed_seconds": float,
                "iterations": int,
                "reason": str,
            }
        """
        # Initial check — with retry for UNKNOWN (Vivado timing gap)
        plan = None
        for attempt in range(6):
            plan = self.planner.plan_wait(run_name, timeout, interval)
            if plan.get("ok"):
                break
            if plan.get("plan") == "already_done":
                break
            if plan.get("current_state") == "unknown":
                time.sleep(0.5)
                continue
            break
        else:
            plan = plan or {"ok": False, "plan": "blocked", "current_state": "unknown",
                           "reason": "Run state remains unknown after retries"}

        if not plan.get("ok"):
            # If not running but complete, return early
            if plan.get("plan") == "already_done":
                status = self.atomic("vivado_get_run_status", run_name)
                inner = status.get("result", {}) if status.get("ok") else {}
                return {
                    "ok": True,
                    "run_name": run_name,
                    "final_state": plan.get("current_state", "complete"),
                    "progress": inner.get("progress", ""),
                    "elapsed_seconds": 0.0,
                    "iterations": 0,
                    "reason": plan.get("reason", "Already done"),
                }
            return {
                "ok": False,
                "run_name": run_name,
                "final_state": plan.get("current_state", "unknown"),
                "progress": "",
                "elapsed_seconds": 0.0,
                "iterations": 0,
                "reason": plan.get("reason", "Plan failed"),
            }

        start_time = time.monotonic()
        iterations = 0

        while True:
            elapsed = time.monotonic() - start_time
            iterations += 1

            # Timeout check
            if elapsed > timeout:
                return {
                    "ok": False,
                    "run_name": run_name,
                    "final_state": "timeout",
                    "progress": "",
                    "elapsed_seconds": elapsed,
                    "iterations": iterations,
                    "reason": f"Timed out after {timeout}s ({iterations} polls)",
                }

            # Poll status
            result = self.atomic("vivado_get_run_status", run_name)
            if not result.get("ok"):
                return {
                    "ok": False,
                    "run_name": run_name,
                    "final_state": "error",
                    "progress": "",
                    "elapsed_seconds": elapsed,
                    "iterations": iterations,
                    "reason": f"Status query failed: {result.get('error')}",
                }

            inner = result.get("result", {})
            status_str = inner.get("status", "")
            progress = inner.get("progress", "")
            state = self.sm.parse_vivado_status(status_str)

            if self.sm.is_terminal(state):
                return {
                    "ok": state != RunState.ERROR,
                    "run_name": run_name,
                    "final_state": state.value,
                    "progress": progress,
                    "elapsed_seconds": elapsed,
                    "iterations": iterations,
                    "reason": f"Run reached terminal state: {state.value}",
                }

            time.sleep(interval)

    # ------------------------------------------------------------------
    # Ensure Project
    # ------------------------------------------------------------------

    def ensure_project(self, name: str, path: str, part: str) -> dict:
        """
        Ensure a Vivado project exists and is open.

        Args:
            name: Project name.
            path: Project directory path.
            part: FPGA part name (e.g. "xc7z020clg400-2").

        Returns:
            {
                "ok": bool,
                "project_name": str,
                "project_path": str,
                "action_taken": str,   # "already_open" | "created" | "opened"
                "details": str,
            }
        """
        plan = self.planner.plan_ensure_project(name, path, part)
        if not plan.get("ok"):
            return {
                "ok": False,
                "project_name": name,
                "project_path": path,
                "action_taken": "error",
                "details": plan.get("reason", "Plan failed"),
            }

        plan_type = plan.get("plan", "")

        if plan_type == "already_open":
            return {
                "ok": True,
                "project_name": name,
                "project_path": path,
                "action_taken": "already_open",
                "details": plan.get("reason", "Project already open"),
            }

        # Create project
        if plan_type == "create_project":
            result = self.atomic("vivado_create_project", name, path, part)
            if not result.get("ok"):
                return {
                    "ok": False,
                    "project_name": name,
                    "project_path": path,
                    "action_taken": "create_failed",
                    "details": f"Create project failed: {result.get('error')}",
                }
            return {
                "ok": True,
                "project_name": name,
                "project_path": path,
                "action_taken": "created",
                "details": f"Project '{name}' created at {path} with part {part}",
            }

        # Open existing project
        if plan_type == "open_project":
            import os
            project_file = os.path.join(path, f"{name}.xpr")
            result = self.atomic("vivado_open_project", project_file)
            if not result.get("ok"):
                return {
                    "ok": False,
                    "project_name": name,
                    "project_path": path,
                    "action_taken": "open_failed",
                    "details": f"Open project failed: {result.get('error')}",
                }
            return {
                "ok": True,
                "project_name": name,
                "project_path": path,
                "action_taken": "opened",
                "details": f"Project opened from {project_file}",
            }

        return {
            "ok": False,
            "project_name": name,
            "project_path": path,
            "action_taken": "unknown_plan",
            "details": f"Unknown plan type: {plan_type}",
        }

    # ------------------------------------------------------------------
    # Get Project Summary
    # ------------------------------------------------------------------

    def get_project_summary(self) -> dict:
        """
        Aggregate project state, run statuses, and reports into a single summary.

        For completed runs, includes utilization and timing reports.
        For error runs, includes the log tail.

        Returns:
            {
                "ok": bool,
                "project": {...},
                "runs": [...],
                "messages": {...},
                "reports": {...},
            }
        """
        # Get project state
        state_result = self.atomic("vivado_state")
        project_info = state_result.get("result", {}) if state_result.get("ok") else {}

        # List runs
        runs_result = self.atomic("vivado_list_runs")
        runs = []
        if runs_result.get("ok"):
            runs = runs_result.get("result", {}).get("runs", [])

        # Get messages
        msgs_result = self.atomic("vivado_get_messages")
        messages_info = msgs_result.get("result", {}) if msgs_result.get("ok") else {}

        # For each completed run, get reports
        reports = {}
        for run in runs:
            run_name = run.get("name", "")
            status_str = run.get("status", "")
            state = self.sm.parse_vivado_status(status_str)

            if state == RunState.COMPLETE:
                can_report, _ = self.sm.can_report(state)
                if can_report:
                    util_r = self.atomic("vivado_report_utilization", run_name)
                    if util_r.get("ok"):
                        reports[f"{run_name}_utilization"] = util_r.get("result", {}).get("report", "")[:2000]

                    timing_r = self.atomic("vivado_report_timing_summary", run_name)
                    if timing_r.get("ok"):
                        reports[f"{run_name}_timing"] = timing_r.get("result", {}).get("report", "")[:2000]

            elif state == RunState.ERROR:
                log_r = self.atomic("vivado_get_run_log", run_name, tail=100)
                if log_r.get("ok"):
                    reports[f"{run_name}_error_log"] = log_r.get("result", {}).get("log", "")[:2000]

        return {
            "ok": True,
            "project": project_info,
            "runs": runs,
            "messages": messages_info,
            "reports": reports,
        }

    # ------------------------------------------------------------------
    # Simulation Full Flow
    # ------------------------------------------------------------------

    def run_simulation_full(self, top: str, sources: list[str],
                            time_ns: int = None,
                            timeout: int = 300,
                            idle_timeout: int = 30) -> dict:
        """
        Complete simulation workflow with 3 termination conditions.

        Flow:
          1. Add each source file to sim_1.
          2. Set sim top.
          3. Launch sim → restart → run.
          4. Poll until termination:
             a. sim_is_running() == false → kernel exited
             b. transcript output goes idle for > idle_timeout seconds
             c. Total elapsed > timeout seconds

        Args:
            top: Top module name.
            sources: List of source file paths.
            time_ns: Simulation time in ns (None = run all).
            timeout: Max total seconds to wait.
            idle_timeout: Seconds of no output before declaring done.

        Returns:
            {
                "ok": bool,
                "top": str,
                "reason": str,        # "finished" | "idle" | "timeout" | "kernel_exit"
                "log": str,           # simulation transcript (last 5000 chars)
                "elapsed_seconds": float,
                "iterations": int,
            }
        """
        # Step 1: Add all sources
        for src in sources:
            r = self.atomic("vivado_add_sim_source", src)
            if not r.get("ok"):
                return {
                    "ok": False,
                    "top": top,
                    "reason": f"Failed to add sim source {src}: {r.get('error')}",
                    "log": "",
                    "elapsed_seconds": 0.0,
                    "iterations": 0,
                }

        # Step 2: Set sim top
        r = self.atomic("vivado_set_sim_top", top)
        if not r.get("ok"):
            return {
                "ok": False,
                "top": top,
                "reason": f"Failed to set sim top: {r.get('error')}",
                "log": "",
                "elapsed_seconds": 0.0,
                "iterations": 0,
            }

        # Step 3: Launch and start simulation
        r = self.atomic("vivado_launch_sim")
        if not r.get("ok"):
            return {
                "ok": False,
                "top": top,
                "reason": f"Failed to launch sim: {r.get('error')}",
                "log": "",
                "elapsed_seconds": 0.0,
                "iterations": 0,
            }

        r = self.atomic("vivado_restart_sim")
        if not r.get("ok"):
            return {
                "ok": False,
                "top": top,
                "reason": f"Failed to restart sim: {r.get('error')}",
                "log": "",
                "elapsed_seconds": 0.0,
                "iterations": 0,
            }

        r = self.atomic("vivado_run_sim", time_ns)
        if not r.get("ok"):
            return {
                "ok": False,
                "top": top,
                "reason": f"Failed to run sim: {r.get('error')}",
                "log": "",
                "elapsed_seconds": 0.0,
                "iterations": 0,
            }

        # Step 4: Poll with 3 termination conditions
        import time
        start_time = time.monotonic()
        iterations = 0
        last_log = ""
        last_change_time = start_time

        while True:
            elapsed = time.monotonic() - start_time
            iterations += 1

            # Condition 1: Timeout
            if elapsed > timeout:
                self.atomic("vivado_close_sim")
                log_r = self.atomic("vivado_get_sim_log", tail=5000)
                log_text = log_r.get("result", {}).get("log", "") if log_r.get("ok") else ""
                return {
                    "ok": False,
                    "top": top,
                    "reason": f"Timeout after {timeout}s",
                    "log": log_text[-5000:] if len(log_text) > 5000 else log_text,
                    "elapsed_seconds": elapsed,
                    "iterations": iterations,
                }

            # Condition 2: Kernel exited
            r = self.atomic("vivado_sim_is_running")
            if r.get("ok"):
                running = r.get("result", {}).get("running", True)
                if not running:
                    log_r = self.atomic("vivado_get_sim_log", tail=5000)
                    log_text = log_r.get("result", {}).get("log", "") if log_r.get("ok") else ""
                    return {
                        "ok": True,
                        "top": top,
                        "reason": "Kernel exited (sim_is_running=false)",
                        "log": log_text[-5000:] if len(log_text) > 5000 else log_text,
                        "elapsed_seconds": elapsed,
                        "iterations": iterations,
                    }

            # Condition 3: Idle (no new output)
            log_r = self.atomic("vivado_get_sim_log", tail=5000)
            current_log = log_r.get("result", {}).get("log", "") if log_r.get("ok") else ""

            if current_log != last_log:
                last_log = current_log
                last_change_time = time.monotonic()
            elif (time.monotonic() - last_change_time) > idle_timeout:
                self.atomic("vivado_close_sim")
                return {
                    "ok": True,
                    "top": top,
                    "reason": f"Idle timeout ({idle_timeout}s no output)",
                    "log": current_log[-5000:] if len(current_log) > 5000 else current_log,
                    "elapsed_seconds": elapsed,
                    "iterations": iterations,
                }

            time.sleep(2)
