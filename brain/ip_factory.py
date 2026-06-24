# brain/ip_factory.py
# IP Factory — high-level IP core generators.
# Each function: creates IP → configures properties → generates targets.
# Never calls fpga_pilot_mcp directly — uses atomic_bridge.

from brain.atomic_bridge import call_atomic


class IPFactory:
    """Factory for common Xilinx IP cores with sensible defaults."""

    def __init__(self):
        self.atomic = call_atomic

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _create_and_config(self, ip_name: str, module_name: str,
                           vendor: str, library: str, version: str,
                           properties: dict) -> dict:
        """Create IP, set properties, generate targets. Returns summary dict."""
        r = self.atomic("vivado_create_ip", ip_name,
                        vendor=vendor, library=library, version=version,
                        module_name=module_name)
        if not r.get("ok"):
            return {"ok": False, "error": f"Failed to create {ip_name}: {r.get('error')}"}

        if properties:
            # Set one at a time (set_property -dict fails for some IPs in Vivado 2020.2)
            for k, v in properties.items():
                r = self.atomic("vivado_set_ip_properties", module_name, {k: v})
                if not r.get("ok"):
                    return {"ok": False, "error": f"Failed to set {k}={v} on {module_name}: {r.get('error')}"}

        r = self.atomic("vivado_generate_ip", module_name)
        if not r.get("ok"):
            return {"ok": False, "error": f"Failed to generate {module_name}: {r.get('error')}"}

        return {
            "ok": True,
            "module_name": module_name,
            "ip_type": ip_name,
            "properties": properties,
        }

    # ------------------------------------------------------------------
    # Clocking Wizard (MMCM/PLL)
    # ------------------------------------------------------------------

    def create_clk_wiz(self, input_mhz: float,
                       outputs: dict[str, float] = None,
                       module_name: str = "clk_wiz_0") -> dict:
        """
        Create a Clocking Wizard IP.

        Args:
            input_mhz: Input clock frequency in MHz.
            outputs: Dict mapping output port names to frequencies (MHz).
                     e.g. {"clk_out1": 100.0, "clk_out2": 50.0}
                     Default: single 100MHz output.
            module_name: Custom instance name.

        Returns:
            {"ok": bool, "module_name": str, "ip_type": str, ...}
        """
        if outputs is None:
            outputs = {"clk_out1": 100.0}

        props = {
            "CONFIG.PRIM_IN_FREQ": f"{input_mhz:.3f}",
            "CONFIG.PRIMITIVE": "MMCM",
            "CONFIG.NUM_OUT_CLKS": str(len(outputs)),
        }

        for i, (port, freq) in enumerate(outputs.items(), start=1):
            props[f"CONFIG.CLKOUT{i}_USED"] = "true"
            props[f"CONFIG.CLKOUT{i}_REQUESTED_OUT_FREQ"] = f"{freq:.3f}"
            props[f"CONFIG.CLKOUT{i}_REQUESTED_PHASE"] = "0.000"
            props[f"CONFIG.CLKOUT{i}_REQUESTED_DUTY_CYCLE"] = "50.000"

        return self._create_and_config(
            "clk_wiz", module_name,
            vendor="xilinx.com", library="ip", version="6.0",
            properties=props,
        )

    # ------------------------------------------------------------------
    # Block Memory Generator (BRAM)
    # ------------------------------------------------------------------

    def create_bram(self, data_width: int = 32, depth: int = 1024,
                    module_name: str = "bram_0",
                    memory_type: str = "Single_Port_RAM",
                    write_mode: str = "READ_FIRST") -> dict:
        """
        Create a Block Memory Generator IP.

        Args:
            data_width: Data width in bits (default: 32).
            depth: Memory depth (default: 1024).
            module_name: Custom instance name.
            memory_type: "Single_Port_RAM", "Simple_Dual_Port_RAM",
                        "True_Dual_Port_RAM", "Single_Port_ROM", "Dual_Port_ROM"
            write_mode: "READ_FIRST", "WRITE_FIRST", "NO_CHANGE"

        Returns:
            {"ok": bool, "module_name": str, ...}
        """
        # Map common names to Vivado CONFIG values
        mem_type_map = {
            "Single_Port_RAM": "Single_Port_RAM",
            "Simple_Dual_Port_RAM": "Simple_Dual_Port_RAM",
            "True_Dual_Port_RAM": "True_Dual_Port_RAM",
            "Single_Port_ROM": "Single_Port_ROM",
            "Dual_Port_ROM": "Dual_Port_ROM",
        }
        write_mode_map = {
            "READ_FIRST": "READ_FIRST",
            "WRITE_FIRST": "WRITE_FIRST",
            "NO_CHANGE": "NO_CHANGE",
        }

        # BRAM properties for blk_mem_gen v8.4
        props = {
            "CONFIG.Write_Width_A": str(data_width),
            "CONFIG.Write_Depth_A": str(depth),
            "CONFIG.Read_Width_A": str(data_width),
            "CONFIG.Operating_Mode_A": write_mode_map.get(write_mode, "READ_FIRST"),
            "CONFIG.Enable_A": "Always_Enabled",
            "CONFIG.Register_PortA_Output_of_Memory_Primitives": "true",
            "CONFIG.Use_RSTA_Pin": "false",
        }
        # Simple Dual Port: add Port B read config
        if memory_type == "Simple_Dual_Port_RAM":
            props["CONFIG.Read_Width_B"] = str(data_width)
            props["CONFIG.Enable_B"] = "Always_Enabled"

        return self._create_and_config(
            "blk_mem_gen", module_name,
            vendor="xilinx.com", library="ip", version="8.4",
            properties=props,
        )

    # ------------------------------------------------------------------
    # ILA (Integrated Logic Analyzer)
    # ------------------------------------------------------------------

    def create_ila(self, probe_count: int = 1,
                   probe_widths: list[int] = None,
                   sample_depth: int = 1024,
                   module_name: str = "ila_0") -> dict:
        """
        Create an ILA (Integrated Logic Analyzer) debug core.

        Args:
            probe_count: Number of probe ports (default: 1).
            probe_widths: List of widths per probe (default: [32]).
            sample_depth: Sample buffer depth (default: 1024).
            module_name: Custom instance name.

        Returns:
            {"ok": bool, "module_name": str, ...}
        """
        if probe_widths is None:
            probe_widths = [32] * probe_count

        actual_probe_count = max(probe_count, len(probe_widths))

        props = {
            "CONFIG.C_PROBE0_WIDTH": str(probe_widths[0]) if len(probe_widths) > 0 else "32",
            "CONFIG.C_NUM_OF_PROBES": str(actual_probe_count),
            "CONFIG.C_DATA_DEPTH": str(sample_depth),
        }

        for i, width in enumerate(probe_widths):
            props[f"CONFIG.C_PROBE{i}_WIDTH"] = str(width)

        return self._create_and_config(
            "ila", module_name,
            vendor="xilinx.com", library="ip", version="6.2",
            properties=props,
        )

    # ------------------------------------------------------------------
    # FIFO Generator
    # ------------------------------------------------------------------

    def create_fifo(self, data_width: int = 32, depth: int = 1024,
                    module_name: str = "fifo_0",
                    fifo_type: str = "Independent_Clocks") -> dict:
        """
        Create a FIFO Generator IP.

        Args:
            data_width: Data width in bits (default: 32).
            depth: FIFO depth (default: 1024).
            module_name: Custom instance name.
            fifo_type: "Independent_Clocks" (async) or "Common_Clock" (sync).

        Returns:
            {"ok": bool, "module_name": str, ...}
        """
        # Minimal property set for fifo_generator v13.2 (Vivado 2020.2)
        props = {
            "CONFIG.Input_Data_Width": str(data_width),
            "CONFIG.Input_Depth": str(depth),
            "CONFIG.Output_Data_Width": str(data_width),
            "CONFIG.Output_Depth": str(depth),
            "CONFIG.Reset_Type": "Asynchronous_Reset",
            "CONFIG.Full_Flags_Reset_Value": "1",
        }
        # For independent clocks (async FIFO)
        if fifo_type == "Independent_Clocks":
            props["CONFIG.Fifo_Implementation"] = "Independent_Clocks_Block_RAM"

        return self._create_and_config(
            "fifo_generator", module_name,
            vendor="xilinx.com", library="ip", version="13.2",
            properties=props,
        )

    # ------------------------------------------------------------------
    # AXI GPIO
    # ------------------------------------------------------------------

    def create_axi_gpio(self, gpio_width: int = 4,
                        module_name: str = "axi_gpio_0",
                        dual_channel: bool = False,
                        intr: bool = False) -> dict:
        """
        Create an AXI GPIO IP (for Zynq PS-PL communication).

        Args:
            gpio_width: GPIO bus width (default: 4).
            module_name: Custom instance name.
            dual_channel: Enable GPIO2 channel (default: False).
            intr: Enable interrupt (default: False).

        Returns:
            {"ok": bool, "module_name": str, ...}
        """
        props = {
            "CONFIG.C_GPIO_WIDTH": str(gpio_width),
            "CONFIG.C_ALL_INPUTS": "0",
            "CONFIG.C_ALL_OUTPUTS": "1",
            "CONFIG.C_DOUT_DEFAULT": "0x00000000",
            "CONFIG.C_TRI_DEFAULT": "0xFFFFFFFF",
            "CONFIG.C_IS_DUAL": "1" if dual_channel else "0",
            "CONFIG.C_INTERRUPT_PRESENT": "1" if intr else "0",
        }

        return self._create_and_config(
            "axi_gpio", module_name,
            vendor="xilinx.com", library="ip", version="2.0",
            properties=props,
        )

    # ------------------------------------------------------------------
    # Convenience: multi-IP batch creation
    # ------------------------------------------------------------------

    def create_multi_ip(self, specs: list[dict]) -> list[dict]:
        """
        Create multiple IP cores from a spec list.

        Args:
            specs: List of dicts like:
                [{"type": "clk_wiz", "input_mhz": 50, "outputs": {"clk_out1": 100}},
                 {"type": "bram", "data_width": 32, "depth": 2048}]

        Returns:
            List of result dicts.
        """
        results = []
        for spec in specs:
            ip_type = spec.pop("type", "")
            module_name = spec.pop("module_name", "")

            if ip_type == "clk_wiz":
                r = self.create_clk_wiz(module_name=module_name or "clk_wiz_0", **spec)
            elif ip_type == "bram":
                r = self.create_bram(module_name=module_name or "bram_0", **spec)
            elif ip_type == "ila":
                r = self.create_ila(module_name=module_name or "ila_0", **spec)
            elif ip_type == "fifo":
                r = self.create_fifo(module_name=module_name or "fifo_0", **spec)
            elif ip_type == "axi_gpio":
                r = self.create_axi_gpio(module_name=module_name or "axi_gpio_0", **spec)
            else:
                r = {"ok": False, "error": f"Unknown IP type: {ip_type}"}

            results.append(r)

        return results


# Singleton
ip_factory = IPFactory()
