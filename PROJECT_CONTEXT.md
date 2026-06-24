# FPGA Pilot MCP Server — 项目上下文文档 v6

---

## 0. 项目铁律

### 0.1 文件存放规则
所有新文件（测试脚本、文档、生成产物等）必须放在 `E:/FPGA_Project_test/fpga_pilot/` 目录下。
- 测试文件：`test_*.py`
- 临时目录：`tmp/`
- 文档：`*.md`

### 0.2 调用铁律
```
brain.py → brain/*.py → brain/atomic_bridge.py → fpga_pilot_mcp.py → Tcl Bridge
```
- brain.py 严禁直接 import fpga_pilot_mcp
- brain/** 子模块（除 atomic_bridge 和 launcher）严禁直接 import fpga_pilot_mcp
- 生产模式仅 brain.py 注册为 MCP Server

### 0.3 生命周期铁律
- `vivado_auto_launch()` 可自动启动 Vivado + Bridge，无需用户手动操作
- `vivado_ping` + `vivado_state` 始终作为逃生通道可用

---

## 1. 总体架构

```
Claude Code CLI
        ↓  MCP (仅 brain.py 注册)
┌───────────────────────────────────────────┐
│  brain.py  (facade + MCP 唯一注册入口)      │
│         ↓ 唯一调用路径                       │
│  brain/launcher.py      (Vivado生命周期)    │
│  brain/planner.py       (决策引擎)          │
│  brain/executor.py      (工作流执行)        │
│  brain/state_machine.py (状态机)           │
│  brain/source_tracker.py(文件追踪)          │
│         ↓ 全部通过                           │
│  brain/atomic_bridge.py (唯一桥接层)        │
│         ↓ import                           │
│  fpga_pilot_mcp.py  (纯函数库，不注册 MCP)   │
│         ↓ TCP 127.0.0.1:10098              │
│  fpga_pilot_bridge.tcl                     │
│         ↓                                  │
│  Vivado GUI (auto-launched)                │
└───────────────────────────────────────────┘
```

---

## 2. 当前已完成功能

### 2.1 模块清单

| 模块 | 文件 | 功能 |
|------|------|------|
| MCP 入口 | `brain.py` | 21个 MCP 工具, 唯一生产注册 |
| 原子库 | `fpga_pilot_mcp.py` | 28个原子工具, Debug 模式独立运行 |
| Tcl Bridge | `vivado/fpga_pilot_bridge.tcl` | 27个命令, TCP 127.0.0.1:10098 |
| 自动启动 | `vivado/auto_start.tcl` | Vivado 启动时自动加载 Bridge |
| 启动器 | `brain/launcher.py` | 搜索 Vivado → 启动 GUI → 轮询就绪 |
| IP 工厂 | `brain/ip_factory.py` | 5种IP核一键生成: clk_wiz/bram/ila/fifo/axi_gpio |
| 唯一桥接 | `brain/atomic_bridge.py` | 32个函数注册, call_atomic() 统一入口 |
| 状态机 | `brain/state_machine.py` | 10状态 + Vivado STATUS 解析 + 决策规则 |
| 源追踪 | `brain/source_tracker.py` | 双向映射 + MD5 hash 变更检测 |
| 决策引擎 | `brain/planner.py` | plan_launch / plan_wait / plan_ensure_project |
| 工作流 | `brain/executor.py` | smart_launch / smart_wait / ensure_project / get_project_summary / run_simulation_full |

### 2.2 MCP 工具清单 (21个)

| 类别 | 工具 | 功能 |
|------|------|------|
| **生命周期** | `vivado_auto_launch` | 自动启动 Vivado + Bridge（零手动） |
| **逃生通道** | `vivado_ping` | 检测 Bridge 连通性 |
| | `vivado_state` | 获取工程状态 |
| | `vivado_list_sources` | 列出源文件 |
| | `vivado_list_constraints` | 列出约束文件 |
| | `vivado_list_runs` | 列出所有 run |
| **工程管理** | `vivado_ensure_project` | 自动创建/打开工程 (3条路径) |
| **智能 Run** | `vivado_smart_launch` | 状态机驱动启动 run |
| | `vivado_smart_wait` | 轮询等待完成 |
| **日志报告** | `vivado_get_run_log` | 读取 run 日志 (支持 tail) |
| | `vivado_get_messages` | 获取 Vivado 消息 |
| | `vivado_get_project_summary` | 综合摘要 |
| **仿真** | `vivado_run_simulation_full` | 全流程仿真 (3种终止条件) |
| **IP 生成** | `vivado_create_clk_wiz` | 时钟向导 (MMCM/PLL) |
| | `vivado_create_bram` | Block Memory Generator |
| | `vivado_create_ila` | ILA 逻辑分析仪 |
| | `vivado_create_fifo` | FIFO Generator |
| | `vivado_create_axi_gpio` | AXI GPIO |
| | `vivado_create_multi_ip` | 批量 IP 创建 |

### 2.3 Tcl Bridge 命令 (31个)

```
ping, version, state
list_sources, list_constraints, list_runs
add_source, add_constraint, set_top
launch_synth, launch_impl, get_run_status, reset_run
create_project, open_project, close_project, stop_server
get_run_log, get_messages, report_utilization, report_timing_summary
add_sim_source, set_sim_top, launch_sim, restart_sim, run_sim,
sim_is_running, get_sim_log, close_sim
list_ips, create_ip, set_ip_properties, generate_ip_targets
```

### 2.4 Run 状态机 (10状态)

```
UNKNOWN ──[查询]──→ NOT_STARTED / QUEUED / RUNNING / COMPLETE / ...
NOT_STARTED ──[launch]──→ QUEUED
QUEUED ──[poll]──→ RUNNING / BLOCKED
BLOCKED ──[poll]──→ QUEUED / ERROR
RUNNING ──[poll]──→ COMPLETE / ERROR / ABORTED
COMPLETE ──[reset]──→ NOT_STARTED
COMPLETE ──[source change]──→ STALE
ERROR ──[log+reset]──→ NOT_STARTED
ABORTED ──[reset]──→ NOT_STARTED
OUTDATED ──[reset]──→ NOT_STARTED
STALE ──[reset]──→ NOT_STARTED
```

### 2.5 仿真终止条件 (3种)

1. `sim_is_running() == false` → kernel 已退出
2. 日志 idle_timeout 秒无新输出 → 假定完成
3. 总时间超 timeout → 强制关闭 + 返回已有日志

---

## 3. 已验证的端到端测试

| 场景 | 结果 | 详情 |
|------|------|------|
| mcp_write_test 综合 ×2 | ✅ | 25s/次，COMPLETE→reset→re-launch |
| 工程创建 | ✅ | xc7z020clg400-2 工程 |
| 工程打开 | ✅ | 从 .xpr 打开 |
| touch_led 综合 | ✅ | 25s 完成 |
| touch_led 实现 | ✅ | 40s 完成 |
| touch_led 仿真 | ✅ | xsim kernel 正常，波形正确 |
| 自动启动 | ✅ | Vivado 路径检测 + Bridge 就绪检测 |

---

## 4. 超级技能 (Superpower Skills) 头脑风暴

### 4.1 🚀 全流程一键编排 (vivado_run_full_flow)
**目标**：一句话完成从源码到 bitstream 的全流程。

```
vivado_run_full_flow(rtl_dir, xdc_path, top, part)
  ├─ vivado_auto_launch()            # 自动启动 Vivado
  ├─ vivado_ensure_project()         # 创建/打开工程
  ├─ 扫描 rtl_dir → add_source × N   # 自动添加所有 .v/.sv/.vhd
  ├─ vivado_add_constraint()         # 添加约束
  ├─ vivado_set_top()                # 设置顶层
  ├─ vivado_smart_launch(synth_1)   # 综合
  ├─ vivado_smart_wait(synth_1)     # 等待
  ├─ [if synth fail] → 分析log → 返回错误+建议
  ├─ vivado_smart_launch(impl_1)    # 实现
  ├─ vivado_smart_wait(impl_1)      # 等待
  ├─ vivado_launch_bitstream()       # 生成 bitstream
  ├─ [optional] vivado_program_device()  # 烧录
  └─ vivado_get_project_summary()    # 返回摘要(含资源+时序)
```

**优先级**：🔴 最高

---

### 4.2 🔧 智能纠错 (vivado_auto_fix)
**目标**：检测综合/实现错误，自动分析日志，尝试修复。

```
vivado_auto_fix(run_name)
  ├─ get_run_log(run_name)
  ├─ 解析 ERROR 行
  ├─ 错误分类:
  │   ├─ "module not found" → 搜索项目目录 → 自动 add_source
  │   ├─ "port mismatch" → 列出实际端口 vs 期望端口
  │   ├─ "no such signal" → 建议相近信号名 (Levenshtein)
  │   ├─ "multiple drivers" → 标记冲突位置
  │   └─ 未知错误 → 返回日志 + 建议人工介入
  └─ [可自动修复的] → 修改源码 → reset_run → re-launch
```

**优先级**：🔴 最高

---

### 4.3 📋 智能 Testbench 生成 (vivado_generate_tb)
**目标**：读取 RTL 模块端口，自动生成 Testbench 骨架。

```
vivado_generate_tb(module_path)
  ├─ 解析 Verilog module 声明
  ├─ 提取: module名, 端口名/方向/位宽
  ├─ 生成:
  │   ├─ 时钟生成 (检测 clk 端口)
  │   ├─ 复位序列
  │   ├─ reg/wire 声明
  │   ├─ DUT 实例化
  │   ├─ 基础测试向量 (计数/随机)
  │   ├─ $display/$monitor 监控
  │   └─ $finish
  └─ 写入文件 → 自动 add_sim_source
```

**优先级**：🟡 高

---

### 4.4 ⚡ 自动烧录 (vivado_program_device)
**目标**：生成 bitstream 后自动烧录到 FPGA。

```
vivado_program_device()
  ├─ 检查 impl_1 是否 complete
  ├─ vivado_launch_bitstream()       # 生成 .bit
  ├─ open_hw_manager                 # 打开硬件管理器
  ├─ connect_hw_server               # 连接
  ├─ get_hw_devices                  # 获取设备
  ├─ program_hw_devices              # 烧录
  └─ 返回烧录结果
```

**优先级**：🟡 高

---

### 4.5 📊 参数扫描 (vivado_param_sweep)
**目标**：自动尝试多种综合/实现策略，对比结果。

```
vivado_param_sweep(strategies: list)
  ├─ 对每个策略:
  │   ├─ reset_run → 设置 strategy → launch → wait
  │   ├─ 收集: WNS, TNS, 资源利用率, 功耗
  │   └─ 存储结果
  ├─ 生成对比表格
  └─ 推荐最优策略
```

**优先级**：🟢 中

---

### 4.6 🔍 时序违规分析 (vivado_analyze_timing)
**目标**：WNS < 0 时自动分析关键路径并给出优化建议。

```
vivado_analyze_timing()
  ├─ report_timing_summary
  ├─ 找到 Worst Negative Slack 路径
  ├─ 分析:
  │   ├─ 逻辑级数过多 → 建议流水线
  │   ├─ 高扇出 → 建议复制/插入 buffer
  │   ├─ 长组合逻辑链 → 建议拆分
  │   └─ 时钟 skew → 建议约束调整
  └─ 生成可读的优化报告
```

**优先级**：🟢 中

---

### 4.7 🔄 增量构建 (vivado_incremental_build)
**目标**：检测源文件变更，只重新综合受影响的模块。

```
vivado_incremental_build()
  ├─ SourceTracker 检测变更文件
  ├─ 反向映射: 哪些 run 受影响?
  ├─ 只 reset + re-launch 受影响的 run
  └─ 跳过未变更的 run
```

**优先级**：🟢 中

---

### 4.8 🧪 回归测试 (vivado_regression_test)
**目标**：批量运行多个测试用例并汇总结果。

```
vivado_regression_test(test_list: list)
  ├─ 对每个测试:
  │   ├─ 创建独立工程
  │   ├─ 添加 RTL + TB
  │   ├─ 运行仿真
  │   └─ 收集 PASS/FAIL
  └─ 生成回归测试报告
```

**优先级**：🔵 低

---

## 5. 分阶段实施计划 (v6)

### 第5阶段 (当前) — 超级技能核心

**5.1 Bitstream + DRC + Power (原子层)**
- Tcl: `launch_bitstream`, `report_power`, `report_drc`
- Python: 对应原子工具
- Bridge: 注册

**5.2 vivado_run_full_flow (全流程一键编排)**
- executor: 完整 8 步流程
- 自动扫描 RTL 目录
- 自动重试 (最多3次)
- 失败时返回日志

**5.3 vivado_program_device (自动烧录)**
- Tcl: `open_hw_manager`, `program_device`
- Python: 对应原子工具
- executor: 烧录工作流

**5.4 自动启动增强**
- 已完成 ✅

### 第5.5阶段 — IP 核自动生成

**5.5.1 IP Factory (brain/ip_factory.py)**
- ✅ create_clk_wiz — 时钟向导 (MMCM/PLL)，自动配置输入/输出频率
- ✅ create_bram — Block Memory Generator (单口/双口/ROM)
- ✅ create_ila — ILA 逻辑分析仪 (多探针可配置宽度和深度)
- ✅ create_fifo — FIFO Generator (同步/异步)
- ✅ create_axi_gpio — AXI GPIO (Zynq PS-PL 通信)
- ✅ create_multi_ip — 批量创建多个 IP

**5.5.2 原子层 (4个新命令)**
- ✅ list_ips — 列出工程中所有 IP
- ✅ create_ip — 通用 IP 创建
- ✅ set_ip_properties — 配置 IP 属性
- ✅ generate_ip_targets — 生成输出产物

**5.5.3 使用示例**
```python
# 单个创建
vivado_create_clk_wiz(50.0, {"clk_out1": 100.0, "clk_out2": 25.0})

# 批量创建
vivado_create_multi_ip([
    {"type": "clk_wiz", "input_mhz": 50, "outputs": {"clk_out1": 100}},
    {"type": "bram", "data_width": 32, "depth": 2048},
    {"type": "ila", "probe_count": 3, "probe_widths": [8, 8, 4]},
])
```

### 第6阶段 — 智能分析

**6.1 vivado_auto_fix (智能纠错)**
- 错误解析器 (正则 + 分类)
- 常见错误自动修复
- Levenshtein 信号名建议

**6.2 vivado_analyze_timing (时序分析)**
- WNS/TNS 提取
- 关键路径分析
- 优化建议生成

### 第7阶段 — 代码生成

**7.1 vivado_generate_tb (Testbench 生成)**
- Verilog 解析器
- 端口提取
- 模板生成

**7.2 vivado_generate_xdc (约束生成)**
- 从端口列表生成基础 XDC

### 第8阶段 — 高级自动化

**8.1 vivado_param_sweep (参数扫描)**
**8.2 vivado_incremental_build (增量构建)**
**8.3 vivado_regression_test (回归测试)**

---

## 6. 快速参考

### 常用命令

```bash
# 启动 MCP Server (生产模式 — Claude Code 自动调用)
python brain.py

# Debug 模式 (手动测试原子工具)
python fpga_pilot_mcp.py

# Vivado 手动启动 Bridge
source E:/FPGA_Project_test/fpga_pilot/vivado/fpga_pilot_bridge.tcl
fpga_pilot::start_server 10098

# Vivado 自动启动 (含 Bridge)
vivado -mode gui -source E:/FPGA_Project_test/fpga_pilot/vivado/auto_start.tcl
```

### 测试文件

| 文件 | 测试内容 |
|------|----------|
| `test_brain_smart_launch.py` | 状态机 + smart_launch/wait |
| `test_brain_project.py` | 工程创建/打开/关闭 |
| `test_brain_reports.py` | 日志/消息/报告 |
| `test_brain_simulation.py` | 仿真系统 |
| `test_touch_led_full_flow.py` | touch_led 全流程 |
| `test_touch_led_sim.py` | touch_led 纯仿真 |

### 已知限制

| 问题 | 状态 |
|------|------|
| get_sim_log 路径用 NAME 属性 | ✅ 已修复, 待重载验证 |
| get_run_log 路径用 NAME 属性 | ⚠️ 仍用 file tail |
| Vivado 重载 Bridge 端口占用 | start_server 含10次重试 |
| Windows 端口释放慢 | stop_server 含 after 500 |
| vivado_auto_launch 需先关闭现有 Vivado | 设计如此 |
