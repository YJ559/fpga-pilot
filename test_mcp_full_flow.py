import time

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
    vivado_launch_synth,
    vivado_launch_impl,
    vivado_get_run_status,
)

RTL_FILE = "E:/FPGA_Project_auto/mcp_write_test/led.v"
XDC_FILE = "E:/FPGA_Project_auto/mcp_write_test/led.xdc"
TOP_NAME = "led"

SYNTH_RUN = "synth_1"
IMPL_RUN = "impl_1"


def show(title, result):
    print(f">>> {title}")
    print(result)
    print()
    return result


def is_run_finished(result):
    if not result.get("ok"):
        return False

    info = result.get("result", {})
    status = str(info.get("status", ""))
    progress = str(info.get("progress", ""))

    if progress == "100%":
        return True

    finished_keywords = [
        "Complete",
        "complete",
        "Finished",
        "finished",
    ]

    return any(word in status for word in finished_keywords)


def is_run_failed(result):
    if not result.get("ok"):
        return True

    info = result.get("result", {})
    status = str(info.get("status", ""))

    failed_keywords = [
        "Failed",
        "failed",
        "ERROR",
        "Error",
        "error",
    ]

    return any(word in status for word in failed_keywords)


def wait_for_run(run_name, timeout_seconds=1800, interval_seconds=10):
    print(f">>> wait_for_run {run_name}")
    start = time.time()

    while True:
        result = vivado_get_run_status(run_name)
        print(result)

        if is_run_finished(result):
            print(f">>> {run_name} finished")
            print()
            return result

        if is_run_failed(result):
            raise RuntimeError(f"{run_name} failed: {result}")

        elapsed = time.time() - start
        if elapsed > timeout_seconds:
            raise TimeoutError(f"Timeout waiting for {run_name}: {result}")

        time.sleep(interval_seconds)


def main():
    show("vivado_ping", vivado_ping())
    show("vivado_version", vivado_version())

    state_before = show("vivado_state before", vivado_state())
    if not state_before.get("ok") or not state_before.get("result", {}).get("project_open"):
        raise RuntimeError("No Vivado project is open. Please open mcp_write_test first.")

    show("vivado_list_sources before", vivado_list_sources())
    show("vivado_list_constraints before", vivado_list_constraints())
    show("vivado_list_runs before", vivado_list_runs())

    show("vivado_add_source", vivado_add_source(RTL_FILE))
    show("vivado_add_constraint", vivado_add_constraint(XDC_FILE))
    show("vivado_set_top", vivado_set_top(TOP_NAME))

    show("vivado_state after add/set_top", vivado_state())
    show("vivado_list_sources after", vivado_list_sources())
    show("vivado_list_constraints after", vivado_list_constraints())

    show("vivado_launch_synth", vivado_launch_synth(SYNTH_RUN))
    wait_for_run(SYNTH_RUN)

    show("vivado_launch_impl", vivado_launch_impl(IMPL_RUN))
    wait_for_run(IMPL_RUN)

    show("vivado_list_runs final", vivado_list_runs())

    print("FULL FLOW PASSED")


if __name__ == "__main__":
    main()
