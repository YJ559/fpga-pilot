# brain/planner.py
# Decision engine — determines what actions are needed for each operation.
# Uses RunStateMachine and SourceTracker to make decisions.
# Never calls fpga_pilot_mcp directly — uses atomic_bridge.

from brain.state_machine import RunState, RunStateMachine
from brain.source_tracker import SourceTracker


class Planner:
    """
    Decision engine for the brain layer.

    Responsibilities:
      - Determine the action plan for smart_launch
      - Determine the polling strategy for smart_wait
      - Decide whether a project needs to be created/opened
    """

    def __init__(self, call_atomic, state_machine=None, source_tracker=None):
        """
        Args:
            call_atomic: Function to call atomic tools (from atomic_bridge).
            state_machine: RunStateMachine instance or class (uses class methods, optional).
            source_tracker: SourceTracker instance (required for staleness checks).
        """
        self.atomic = call_atomic
        self.sm = state_machine or RunStateMachine
        self.st = source_tracker or SourceTracker()

    def plan_launch(self, run_name: str) -> dict:
        """
        Determine the sequence of actions needed before launching a run.

        Steps:
          1. Query current run status via atomic bridge.
          2. Parse into RunState.
          3. Apply decision rules.

        Returns:
            {
                "ok": bool,
                "plan": str,          # "launch_directly" | "reset_then_launch"
                                       # | "query_first" | "blocked"
                "current_state": str,
                "reason": str,
                "actions": [str],     # Ordered list of actions to take
            }
        """
        # Query current status
        result = self.atomic("vivado_get_run_status", run_name)
        if not result.get("ok"):
            return {
                "ok": False,
                "plan": "error",
                "current_state": "unknown",
                "reason": result.get("error", "Failed to query run status"),
                "actions": [],
            }

        inner = result.get("result", {})
        status_str = inner.get("status", "")
        state = self.sm.parse_vivado_status(status_str)

        # Check staleness for COMPLETE runs
        if state == RunState.COMPLETE and self.st.check_stale(run_name):
            state = RunState.STALE

        # Decision rules
        if state == RunState.UNKNOWN:
            return {
                "ok": True,
                "plan": "blocked",
                "current_state": state.value,
                "reason": "Run status is unknown — query status first",
                "actions": [],
            }

        if state == RunState.NOT_STARTED:
            return {
                "ok": True,
                "plan": "launch_directly",
                "current_state": state.value,
                "reason": "Run is not started — ready to launch",
                "actions": ["launch"],
            }

        if state in (RunState.QUEUED, RunState.RUNNING):
            return {
                "ok": False,
                "plan": "blocked",
                "current_state": state.value,
                "reason": f"Run is already {state.value}",
                "actions": [],
            }

        if state == RunState.BLOCKED:
            return {
                "ok": False,
                "plan": "blocked",
                "current_state": state.value,
                "reason": "Run is blocked — resolve blocking condition first",
                "actions": [],
            }

        if self.sm.needs_reset_before_launch(state):
            reason = f"Run is {state.value} — reset then launch"
            if state == RunState.ERROR:
                reason = "Run has errors — read log, fix, then reset + launch"
            elif state == RunState.STALE:
                reason = "Run is stale (source files changed) — reset then launch"

            return {
                "ok": True,
                "plan": "reset_then_launch",
                "current_state": state.value,
                "reason": reason,
                "actions": ["reset", "launch"],
            }

        return {
            "ok": False,
            "plan": "blocked",
            "current_state": state.value,
            "reason": f"Unexpected state: {state.value}",
            "actions": [],
        }

    def plan_wait(self, run_name: str, timeout: int, interval: int) -> dict:
        """
        Determine polling strategy for waiting on a run.

        Returns:
            {
                "ok": bool,
                "timeout": int,
                "interval": int,
                "current_state": str,
                "reason": str,
            }
        """
        result = self.atomic("vivado_get_run_status", run_name)
        if not result.get("ok"):
            return {
                "ok": False,
                "plan": "error",
                "current_state": "unknown",
                "reason": result.get("error", "Failed to query run status"),
                "timeout": timeout,
                "interval": interval,
            }

        inner = result.get("result", {})
        status_str = inner.get("status", "")
        state = self.sm.parse_vivado_status(status_str)

        if not self.sm.is_running_state(state):
            if state == RunState.COMPLETE:
                return {
                    "ok": True,
                    "plan": "already_done",
                    "current_state": state.value,
                    "reason": "Run is already complete",
                    "timeout": timeout,
                    "interval": interval,
                }
            return {
                "ok": False,
                "plan": "blocked",
                "current_state": state.value,
                "reason": f"Run is not running (state: {state.value})",
                "timeout": timeout,
                "interval": interval,
            }

        return {
            "ok": True,
            "plan": "poll",
            "current_state": state.value,
            "reason": "Run is active — poll until complete",
            "timeout": timeout,
            "interval": interval,
        }

    def plan_ensure_project(self, name: str, path: str, part: str) -> dict:
        """
        Determine what actions are needed to ensure a project is open.

        Returns:
            {
                "ok": bool,
                "plan": str,       # "already_open" | "create_project" | "open_project"
                "reason": str,
                "actions": [str],
            }
        """
        result = self.atomic("vivado_state")
        if not result.get("ok"):
            return {
                "ok": False,
                "plan": "error",
                "reason": result.get("error", "Failed to query Vivado state"),
                "actions": [],
            }

        inner = result.get("result", {})
        if inner.get("project_open"):
            return {
                "ok": True,
                "plan": "already_open",
                "reason": f"Project '{inner.get('project_name', '')}' is already open",
                "actions": [],
            }

        # Check if project file exists
        import os
        project_file = os.path.join(path, f"{name}.xpr")
        if os.path.isfile(project_file):
            return {
                "ok": True,
                "plan": "open_project",
                "reason": f"Project file exists at {project_file} — open it",
                "actions": ["open_project"],
            }

        return {
            "ok": True,
            "plan": "create_project",
            "reason": f"Project does not exist — create at {path}",
            "actions": ["create_project"],
        }
