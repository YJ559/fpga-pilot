# FPGA Pilot MCP Server — 实施流程与功能总览

---

## 一、本次任务完整流程图

```
用户指令: "根据计划书实现 FPGA Pilot MCP Server"
│
├── ═══════════════════════════════════════════════════════════════
│  第1阶段：架构搭建 + 状态机核心
│  ═══════════════════════════════════════════════════════════════
│
├─ 1.1 探索现有代码
│      └─ Agent(Explore) → 遍历 E:/FPGA_Project_test/fpga_pilot/
│
├─ 1.2 读取关键文件
│      ├─ Read: fpga_pilot_mcp.py
│      ├─ Read: vivado/fpga_pilot_bridge.tcl
│      └─ Read: .claude/settings.local.json
│
├─ 1.3 新增原子层 reset_run
│      ├─ Edit: fpga_pilot_bridge.tcl → 添加 "reset_run" 命令
│      │      调用: reset_run $run_obj (Vivado Tcl)
│      └─ Edit: fpga_pilot_mcp.py → 添加 vivado_reset_run() 工具
│              → send_bridge_command("reset_run <name>")
│
├─ 1.4 创建 brain/ 包结构
│      ├─ Write: brain/__init__.py
│      ├─ Write: brain/config.py (常量: 超时/端口/间隔)
│      └─ Write: brain/atomic_bridge.py
│              import fpga_pilot_mcp (13函数)
│              ├─ _ATOMIC_FUNCS 注册表
│              ├─ call_atomic(func_name, *args) → 统一调用入口
│              └─ list_atomic_funcs()
│
├─ 1.5 实现状态机
│      └─ Write: brain/state_machine.py
│             RunStateMachine 类:
│             ├─ RunState 枚举 (10状态)
│             ├─ parse_vivado_status() → 解析 Vivado STATUS 字符串
│             ├─ can_launch(state) → (bool, reason)
│             ├─ needs_reset_before_launch(state) → bool
│             ├─ can_report(state) → (bool, reason)
│             ├─ is_terminal(state) → bool
│             └─ is_running_state(state) → bool
│
├─ 1.6 实现源追踪器
│      └─ Write: brain/source_tracker.py
│             SourceTracker 类:
│             ├─ _run_snapshots: run_name → {file: md5hash}
│             ├─ _file_to_runs:  filepath → {run_names}
│             ├─ snapshot_run() → 记录快照 + 建立反向映射
│             ├─ check_stale() → hash 对比检测变更
│             ├─ mark_stale_by_file() → 级联标记
│             └─ _hash_file() → MD5 计算
│
├─ 1.7 实现决策引擎 + 执行器
│      ├─ Write: brain/planner.py
│      │        Planner 类:
│      │        ├─ plan_launch()  → 决策: launch_directly|reset_then_launch|blocked
│      │        │   调用: call_atomic("vivado_get_run_status")
│      │        │   调用: RunStateMachine.parse_vivado_status()
│      │        │   调用: SourceTracker.check_stale()
│      │        ├─ plan_wait()   → 决策: poll|already_done|blocked
│      │        └─ plan_ensure_project() → 决策: create|open|already_open
│      │
│      └─ Write: brain/executor.py
│               Executor 类:
│               ├─ smart_launch(run_name)
│               │   ├─ Planner.plan_launch()
│               │   ├─ [reset]: call_atomic("vivado_reset_run")
│               │   ├─ [launch]: call_atomic("vivado_launch_synth/impl")
│               │   └─ 轮询 call_atomic("vivado_get_run_status") ×10
│               ├─ smart_wait(run_name, timeout, interval)
│               │   ├─ Planner.plan_wait() → 最多重试6次
│               │   └─ while循环: vivado_get_run_status + sleep
│               ├─ ensure_project(name, path, part)
│               │   ├─ Planner.plan_ensure_project()
│               │   ├─ [create]: call_atomic("vivado_create_project")
│               │   └─ [open]: call_atomic("vivado_open_project")
│               └─ get_project_summary()
│
├─ 1.8 创建 brain.py 入口
│      └─ Write: brain.py
│             FastMCP("fpga-pilot") → 注册为唯一 MCP Server
│             暴露工具 (8个):
│             ├─ vivado_ping()          → call_atomic("vivado_ping")
│             ├─ vivado_state()         → call_atomic("vivado_state")
│             ├─ vivado_list_sources()  → call_atomic(...)
│             ├─ vivado_list_constraints()
│             ├─ vivado_list_runs()
│             ├─ vivado_ensure_project() → _executor.ensure_project()
│             ├─ vivado_smart_launch()   → _executor.smart_launch()
│             └─ vivado_smart_wait()     → _executor.smart_wait()
│
├─ 1.9 更新配置 + 测试
│      ├─ Edit: .claude/settings.local.json → 仅注册 brain.py
│      ├─ Write: test_brain_smart_launch.py
│      └─ Bash: python test_brain_smart_launch.py
│              ├─ 测试1: vivado_ping → ✅
│              ├─ 测试2: vivado_state → ✅
│              ├─ 测试3: vivado_list_runs → ✅
│              ├─ 测试4: smart_launch(synth_1) → ✅ (COMPLETE→reset→launch)
│              ├─ 测试5: smart_wait(synth_1) → ✅ (25s完成)
│              ├─ 测试6: 重跑 smart_launch → ✅ (再次reset+launch)
│              └─ 测试7: 重跑 smart_wait → ✅ (25s完成)
│              Bug修复:
│              - parse_vivado_status: 添加 .rstrip(".") 处理 "Running synth_design..."
│              - smart_launch: 添加 launch 后10次轮询(0.5s)等待状态更新
│              - smart_wait: UNKNOWN 状态重试6次
│              - 修正 self.sm.UNKNOWN → RunState.UNKNOWN
│
├── ═══════════════════════════════════════════════════════════════
│  第2阶段：工程管理
│  ═══════════════════════════════════════════════════════════════
│
├─ 2.1 新增 Tcl Bridge 命令 (4个)
│      └─ Edit: fpga_pilot_bridge.tcl
│             ├─ "create_project" → create_project $name $path -part $part
│             ├─ "open_project"   → open_project $xpr_path
│             ├─ "close_project"  → close_project
│             └─ "stop_server"    → fpga_pilot::stop_server
│             Bug: start_server 端口重试机制 (10次 × 1s)
│             Bug: stop_server 添加 after 500 等待端口释放
│
├─ 2.2 新增原子工具 (3个)
│      └─ Edit: fpga_pilot_mcp.py
│             ├─ vivado_create_project(name, path, part)
│             ├─ vivado_open_project(path)
│             └─ vivado_close_project()
│
├─ 2.3 接入 atomic_bridge + executor
│      ├─ Edit: brain/atomic_bridge.py → 添加3个新注册
│      └─ Edit: brain/executor.py → ensure_project 完整实现
│             ├─ "already_open" → 直接返回
│             ├─ "create_project" → call_atomic("vivado_create_project")
│             └─ "open_project" → call_atomic("vivado_open_project")
│
├─ 2.4 测试
│      └─ Write + Bash: test_brain_project.py
│              ├─ 测试1: ping → ✅
│              ├─ 测试2: state → ✅
│              ├─ 测试3: close_project → ✅
│              ├─ 测试4: ensure_project(create) → ✅
│              ├─ 测试5: state(verify) → ✅
│              ├─ 测试6: ensure_project(already_open) → ✅
│              ├─ 测试7: close_project → ✅
│              ├─ 测试8: state(closed) → ✅
│              └─ 测试9: open_project(.xpr) → ✅
│              Bug: create_project 路径解析含 part 名 → 修正
│
├── ═══════════════════════════════════════════════════════════════
│  第3阶段：日志与报告
│  ═══════════════════════════════════════════════════════════════
│
├─ 3.1 新增 Tcl Bridge 命令 (4个)
│      └─ Edit: fpga_pilot_bridge.tcl
│             ├─ "get_run_log" → 读 LOG_FILE 属性
│             │                  + 回退: <proj>.runs/<run>/runme.log
│             │                  + 可选 tail 参数
│             ├─ "get_messages" → get_messages -severity (WARNING/ERROR/CRITICAL_WARNING)
│             ├─ "report_utilization" → open_run + report_utilization -file tmp
│             └─ "report_timing_summary" → open_run + report_timing_summary -file tmp
│
├─ 3.2 新增原子工具 (4个)
│      └─ Edit: fpga_pilot_mcp.py
│             ├─ vivado_get_run_log(run_name, tail)
│             ├─ vivado_get_messages(severity)
│             ├─ vivado_report_utilization(run_name)
│             └─ vivado_report_timing_summary(run_name)
│             + 超时: BRIDGE_TIMEOUT_SECONDS 5→60s
│
├─ 3.3 接入 brain 层
│      ├─ Edit: brain/atomic_bridge.py → 注册4个
│      ├─ Edit: brain/executor.py → get_project_summary()
│      │        ├─ call_atomic("vivado_state")
│      │        ├─ call_atomic("vivado_list_runs")
│      │        ├─ call_atomic("vivado_get_messages")
│      │        ├─ 对 COMPLETE run: call_atomic("vivado_report_utilization")
│      │        ├─ 对 COMPLETE run: call_atomic("vivado_report_timing_summary")
│      │        └─ 对 ERROR run:    call_atomic("vivado_get_run_log")
│      └─ Edit: brain.py → 新增 vivado_get_run_log, vivado_get_messages,
│                          vivado_get_project_summary
│
├─ 3.4 测试 (待 Vivado 重启验证)
│      └─ Write: test_brain_reports.py
│             Bug: get_run_log 路径使用 file tail → 已修复 (改用 NAME 属性)
│             Bug: open_run 超时 5s → 已修复 (60s)
│
├── ═══════════════════════════════════════════════════════════════
│  第4阶段：仿真系统
│  ═══════════════════════════════════════════════════════════════
│
├─ 4.1 新增 Tcl Bridge 命令 (8个)
│      └─ Edit: fpga_pilot_bridge.tcl
│             ├─ "add_sim_source" → add_files -fileset sim_1
│             ├─ "set_sim_top"    → set_property top [get_filesets sim_1]
│             ├─ "launch_sim"     → launch_simulation
│             ├─ "restart_sim"    → close_sim + launch_simulation
│             ├─ "run_sim"        → launch_simulation (批量模式运行到 $finish)
│             ├─ "sim_is_running" → try get_sim_status
│             ├─ "get_sim_log"    → 读 <proj>.sim/sim_1/behav/xsim/simulate.log
│             │                     + 多路径候选 (兼容版本差异)
│             └─ "close_sim"      → close_sim
│
├─ 4.2 新增原子工具 (8个)
│      └─ Edit: fpga_pilot_mcp.py
│             vivado_add_sim_source, vivado_set_sim_top,
│             vivado_launch_sim, vivado_restart_sim, vivado_run_sim,
│             vivado_sim_is_running, vivado_get_sim_log, vivado_close_sim
│
├─ 4.3 接入 brain 层
│      ├─ Edit: brain/atomic_bridge.py → 注册8个仿真工具
│      ├─ Edit: brain/executor.py → run_simulation_full()
│      │        3种终止条件:
│      │        ├─ sim_is_running()==false → kernel 退出
│      │        ├─ 日志 idle_timeout 秒无变化 → 假定完成
│      │        └─ 总时间超 timeout → 强制 close + 返回
│      └─ Edit: brain.py → 新增 vivado_run_simulation_full
│
├─ 4.4 仿真测试 (Bug 修复)
│      Bug: restart_sim → 调用 restart_sim (Vivado无此命令)
│          修复: close_sim + launch_simulation
│      Bug: run_sim → 调用 run_sim (Vivado无此命令)
│          修复: launch_simulation (批量模式)
│      Bug: get_sim_log 路径 → file tail 取 prj 而非项目名
│          修复: get_property NAME [current_project]
│
└── ═══════════════════════════════════════════════════════════════
    touch_led 工程：从 Markdown 到上板
    ═══════════════════════════════════════════════════════════════

    5.1 解析 Markdown 需求
          └─ Read: E:/FPGA_Project_auto/touch_led/touch_led.md
                 提取: 模块设计、端口、时序、约束、仿真要点

    5.2 创建目录结构
          └─ Bash: mkdir -p touch_led/{rtl,sim,xdc,prj}

    5.3 生成 RTL 源码 (3文件)
          ├─ Write: rtl/touch_detector.v
          │        ├─ 2级同步器 (消除亚稳态)
          │        └─ 上升沿检测 → single-cycle pulse
          ├─ Write: rtl/water_light_ctrl.v
          │        ├─ 参数化: COUNT_MAX=25_000_000 (0.5s@50MHz)
          │        ├─ pause_en=1: 计数器停止, LED保持
          │        └─ LED 交替: 01 ↔ 10
          └─ Write: rtl/touch_led_water.v
                   ├─ 参数化: COUNT_MAX 透传
                   ├─ run_flag: 每次touch_pulse翻转
                   ├─ 例化: touch_detector + water_light_ctrl
                   └─ Bug: 缺少参数 → 已修复 #(COUNT_MAX)

    5.4 生成约束文件
          └─ Write: xdc/touch_led.xdc
                  create_clock (20ns, 50MHz)
                  5个 IO 管脚 (sys_clk, sys_rst_n, touch_key, led[0], led[1])

    5.5 生成 Testbench
          └─ Write: sim/tb_touch_led_water.v
                  ├─ COUNT_MAX=5 (快速仿真)
                  ├─ 50MHz 时钟 (20ns period)
                  ├─ 测试序列:
                  │   ├─ 复位 → LED=01
                  │   ├─ 释放复位 → LED交替
                  │   ├─ 第1次触摸 → LED暂停
                  │   ├─ 第2次触摸 → LED恢复运行
                  │   └─ 第3次触摸 → LED再次暂停
                  └─ $finish

    5.6 创建 Vivado 工程 + 全流程
          └─ Bash: test_touch_led_full_flow.py
                  ├─ Step 1: ensure_project("touch_led", prj/, xc7z020clg400-2)
                  │          → call_atomic("vivado_create_project") ✅
                  ├─ Step 2: add_source × 3
                  │          → call_atomic("vivado_add_source") ×3 ✅
                  ├─ Step 3: add_constraint
                  │          → call_atomic("vivado_add_constraint") ✅
                  ├─ Step 4: set_top("touch_led_water")
                  │          → call_atomic("vivado_set_top") ✅
                  ├─ Step 5: smart_launch("synth_1")
                  │          → _executor.smart_launch() ✅ (NOT_STARTED→launch)
                  ├─ Step 6: smart_wait("synth_1", timeout=600)
                  │          → _executor.smart_wait() ✅ (25s, complete)
                  ├─ Step 7: smart_launch("impl_1")
                  │          → _executor.smart_launch() ✅
                  ├─ Step 8: smart_wait("impl_1", timeout=600)
                  │          → _executor.smart_wait() ✅ (40s, complete)
                  ├─ Step 9: get_project_summary()
                  │          → _executor.get_project_summary() ✅
                  └─ Step 10: 仿真
                              ├─ vivado_add_sim_source ✅
                              ├─ vivado_set_sim_top ✅
                              ├─ vivado_launch_sim ✅
                              ├─ vivado_restart_sim... → ❌ (Bug,已修复)
                              └─ vivado_get_sim_log... → ❌ (路径,已修复)

    5.7 仿真验证 (GUI 模式)
          └─ Bash: vivado_launch_sim
                  ├─ xsim 启动, 用户查看波形
                  ├─ xsimkernel.log: "Simulation completed" ✅
                  └─ simulate.log: 显示 LED 交替 + 触摸检测正常 ✅
```

---

## 二、项目当前功能清单

### 2.1 架构层

| 组件 | 文件 | 说明 |
|------|------|------|
| MCP 入口 | `brain.py` | 14个 MCP 工具, 唯一生产注册 |
| 原子库 | `fpga_pilot_mcp.py` | 28个原子工具, Debug 模式独立运行 |
| Tcl Bridge | `vivado/fpga_pilot_bridge.tcl` | 27个命令, TCP 127.0.0.1:10098 |
| 唯一桥接 | `brain/atomic_bridge.py` | 28个函数注册, `call_atomic()` 统一入口 |
| 状态机 | `brain/state_machine.py` | 10状态 + Vivado STATUS 解析 + 决策规则 |
| 源追踪 | `brain/source_tracker.py` | 双向映射 + MD5 hash 变更检测 |
| 决策引擎 | `brain/planner.py` | plan_launch / plan_wait / plan_ensure_project |
| 工作流 | `brain/executor.py` | smart_launch / smart_wait / ensure_project / get_project_summary / run_simulation_full |

### 2.2 MCP 工具清单 (14个, brain.py)

#### 逃生通道 (只读透传, 始终可用)
| 工具名 | 功能 |
|--------|------|
| `vivado_ping` | 检测 Tcl Bridge 连通性 |
| `vivado_state` | 获取当前工程状态 (打开/名称/路径/顶层) |
| `vivado_list_sources` | 列出 sources_1 中的源文件 |
| `vivado_list_constraints` | 列出 constrs_1 中的约束文件 |
| `vivado_list_runs` | 列出所有 run 及状态/进度 |

#### 工程管理
| 工具名 | 功能 |
|--------|------|
| `vivado_ensure_project` | 自动创建/打开工程 (3条路径: create/open/already_open) |

#### 智能 Run 操作 (状态机驱动)
| 工具名 | 功能 |
|--------|------|
| `vivado_smart_launch` | 智能启动 run (自动 reset, 状态校验) |
| `vivado_smart_wait` | 轮询等待 run 完成 (超时保护) |

#### 日志与报告
| 工具名 | 功能 |
|--------|------|
| `vivado_get_run_log` | 读取 run 日志 (支持 tail) |
| `vivado_get_messages` | 获取 Vivado 消息 (WARNING/ERROR/CRITICAL_WARNING) |
| `vivado_get_project_summary` | 综合摘要 (状态 + run + 报告 + 消息) |

#### 仿真
| 工具名 | 功能 |
|--------|------|
| `vivado_run_simulation_full` | 全流程仿真 (添加源→设顶→启动→轮询→3种终止条件) |

### 2.3 Tcl Bridge 命令清单 (27个)

```
ping, version, state
list_sources, list_constraints, list_runs
add_source, add_constraint, set_top
launch_synth, launch_impl, get_run_status, reset_run
create_project, open_project, close_project
stop_server
get_run_log, get_messages, report_utilization, report_timing_summary
add_sim_source, set_sim_top, launch_sim, restart_sim, run_sim,
sim_is_running, get_sim_log, close_sim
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

### 2.5 仿真终止条件 (3种, 优先级从高到低)

1. `sim_is_running() == false` → kernel 已退出
2. 日志 idle_timeout 秒无新输出 → 假定完成
3. 总时间超 timeout → 强制关闭 + 返回已有日志

---

## 三、已验证功能 (端到端)

| 场景 | 测试 | 结果 |
|------|------|------|
| mcp_write_test 综合 | smart_launch + smart_wait ×2 | ✅ 25s/次 |
| mcp_write_test 重复启动 | COMPLETE→reset→re-launch | ✅ |
| 工程创建 | create_project xc7z020clg400-2 | ✅ |
| 工程打开 | open_project from .xpr | ✅ |
| touch_led 综合 | synth_1 complete | ✅ 25s |
| touch_led 实现 | impl_1 complete | ✅ 40s |
| touch_led 仿真 | launch_simulation + GUI 查看 | ✅ 波形正确 |

## 四、待修复/完善

| 问题 | 状态 |
|------|------|
| get_sim_log 路径用 NAME 属性 | 代码已修复, 待重载验证 |
| get_run_log 路径用 NAME 属性 | 代码已修复, 待重载验证 |
| Vivado 重载 Bridge 端口占用 | 已有重试机制, Windows 端口释放慢 |
| 第5阶段 bitstream/power/DRC | 未实施 |
