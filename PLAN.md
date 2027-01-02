# fx → Blood 功能迁移：规划与施工文档

源规格：/Users/admin/Project/Zig/fx（Zig 版，commit 9c8d489bab，版本 0.0.17）。
目标仓库：本仓库 blood-code（github.com/tt67wq/blood-code）。工具链：blood 0.0.30。

## 1. 定性：功能迁移，不是源码翻译

fx 只当**行为规格**（跑它、抓输入输出、录回放夹具）；Blood 版按 Blood 习惯重设计，模块/类型/行数不对应。
保真四样：session 磁盘格式（自家 v2 JSONL crc32c，**不读 fx 旧会话**）、网关协议（SSE/chat completions）、CLI 交互、工具语义；不保真：内部划分、并发结构、测试代码、行数。

## 2. 已定决策

1. **不做 permissions**：full access 直跑；要加回时工具执行入口是唯一插入点。
2. **不做 MCP**；capability_search 一并省掉。**不做 fx ask**：澄清用回复文本。**不做回复语言校验**：靠提示词。
3. **codemode 只砍 QuickJS，保留 Lua**（vendor/lua FFI）；模型工具面只有 `codemode`，7 个内置工具全是沙箱内 tools.* 桥，协议层只一种 tool_call。
4. **HTTPS 用 pkg/http.tls**：unaudited，个人使用风险接受。
5. **功能迁移**：Zig 源码不逐行读，只当行为规格（见 §1）。
6. **配置根 `~/.blood-code`**：settings 沿用 fx schema（首次从 ~/.fx 拷贝）；夹具从 ~/.fx 取。
7. **不兼容 fx session 历史**：resume 只读自家 v2 JSONL，字段可演进。

## 3. 形态与包选型

CLI → agent 循环（`cli/engine.blood`，TurnEvent）→ gateway（http+SSE）；唯一模型工具 `codemode`（vendor/lua FFI）→ tools.* 桥 7 工具；session v2 JSONL crc32c；VT 纯终端（无参/make tui；全屏 TUI 已删 @1cd1012）；配置 `~/.blood-code/settings.json`（fx schema）。
现成包：http/http.tls、tui+terminal+ansi、std.sys.Process、walk/fuzzy/diff/regex/syntax/md 按需；compactor/profiles/recovery 并入相邻模块。

## 4. 风险与红线

- **Blood pre-alpha**：1.0 前不保兼容；`workspace.blood` 锁 toolchain（0.0.30），升级单独排期。
- **并发**：Blood 无隐藏引用计数，Channel/Shared 显式线性，不照抄 Zig 线程结构。
- **行为遗漏**：夹具没覆盖的边角会丢，自用中缺啥补啥；**会话数据**：写路径先过回放测试。
- **HashDoS**：模型/网络来的键用 `std.SecureMap`；**无权限门**：模型可直跑任意命令，个人机自担。

## 5. 施工总则

- 每个里程碑交付一个能用的功能；验收 = `blood test` 通过 + 行为夹具对照。
- 完工门：`blood check` + `blood test` + `blood lint` + `blood build` 全过。
- 测试先行：先写夹具和 `*_tests.blood` 断言，再写实现。
- 新库先 `blood pkg add <name>`，再 `blood map '<name>.*' --docs` 读 API，不凭记忆写。
- FFI 依赖要 `Dep { allow_ffi: true }`；回调列入 `allow_callbacks`。
- 卡住看 `blood guide effects`（needs/fails/provide）和 `blood guide ffi`。
- 每处理/合并完 PLAN 里一项 → 立刻做一次 PLAN 瘦身（已完成压成一行进留档、剩余重排、更新测试数与 PR 台账）。

## 6. 仓库结构

```
blood-code/            # 仓库根：PLAN.md fixtures/ Makefile bin/(gitignore)
  blood-code/          # workspace（workspace.blood 锁 toolchain + grants）
    lua/ config/ gateway/ session/ compactor/ bridge/ cli/ vt/   # cli=main/engine/vt/resume/prompt/loop；vt=LineState/status_line/事件渲染
    spike_http/ spike_tui/   # M0 探路存档
```

## 7. 里程碑台账

M0–M5 + T-16..T-169 完成；当前 917 测试绿，blood 0.0.30。逐条留档（sha + 测试数）见 `PLAN-archive.md`。

### 未完成

（当前无。新项来源：issues/ 与 PR 巡检；派发走 `.agents/tasks/T-<n>/` 契约 + manifest。）

### vt.blood 结构优化（T-153..T-159，已完成，详版见 PLAN-archive.md）

诊断（2026-12-30）：`cli/vt.blood` 2508 行 / 96 函数 / 369 分支关键字；输出散（29 处 `Stdio.write_out`）、输入循环 4 套、`dispatch_slash` 274 行。复杂在「输出散、循环多、slash 巨型 match」，不在几何（`vt/main.blood` 不动）。

六步全部落地：
- P0 验证基座：`scripts/tui_lab.py`（真 PTY 场景 + 静止等待 + tape `BCTP\x01` 录制/回放）；`scripts/audit_writes.py`（写点白名单）。
- P1 `VtOut` 单一输出口（`cli/vt_out.blood`；`vt.blood` 直写清零，audit 69→33）。
- P2 输入循环合一：纯 `input_step`/`input_advance` + `run_input_loop` 一个 driver（bare/cooked/suggest 三面）。
- P3 `dispatch_slash` 268→46 行 + 15 个 `slash_*` handler。
- P4 拆 5 同包模块（`vt_session`/`vt_slash`/`vt_render`/`vt_editor_x`/`vt_resume`；`vt.blood` 2848→99 行，守卫测试 ≤400 行）；VtContext 字段不拆。
- T-160 二次搬家（`vt` 包）：`vt/main.blood` 1898→1230 行——wrap 组 → `vt/wrap.blood`（399）、block_geom 组 → `vt/block_geom.blood`（279）；守卫 `vt/structure_tests.blood` 3 条（main ≤1400、两新文件存在且含关键函数、main 不留重复定义）。
- P5 帧差绘制 `vt.FramePainter` + 空闲零写（tui_lab `idle` 场景断言 1s 静默 0 字节）。

已知取舍：多逻辑行（含 `\n`）块文本变化仍整块重绘（T-51 逐字节锁测试不可改）；caret-only 与空闲零写对多行同样生效。不做：`vt/main.blood` 几何（wrap/LineState/block_render）、markdown、theme。

验收口径（沿用）：`blood check`；`BLOOD_NO_VERDICT_CACHE=1 blood test` 全绿；`blood lint` warning+advice ≤76；`make build`；`make tui-golden` 3 场景逐字节不变；`make tui-lab` 8 场景；`make audit` 33/33。

## 8. 速查与活页

技术要点（踩坑沉淀，写代码前先看）：
- Lua FFI：lua_pcall→lua_pcallk(L,n,r,f,0,NULL)；luaL_newstate 作分配器
- http：http.tls 独立 add；SSE 走 HttpStream.open+next_sse；本地明文网关要 StreamConfig{allow_http,allow_private_ips}；SSE 尾块 choices 可能为空（usage）
- tui：包要 ffi: Ffi {}；main 提供 Host/Libc/ExitCleanup/terminal.HostSys/TermWakeCtlSys；测试用 tui.TestApp
- Blood 语法：Option<T>；无 as 用 .to_u64()；! 非 not；try { expr? } catch { _ => ... }；${...} 内不转义引号；切片 s[a..b]（view 要 .clone()）
- 测试：内存盘 provide { std.sim.SimDisk(), std.sys.SimFs, ... }；写文件走 std.sys.Fs.write_all；TempDir path() 无 ?；assert 不支持消息参数
- fuzz/性质测试（工具自带，T-131/132/133 已用 `(seed, mut t: std.Tape)`）：`blood test --seeds 0:32` / `--fuzz 30s` / `--replay bt1_…` / `--guard` / `--asan`；`test "x" (seed: u64, mut t: std.Tape)` 里 `t.pick(n)` / `t.draw<T>()` 自动 shrink；`pkg/verify` 的 `verify.property(seed:, trials:)` / `verify.compare` / `Model<S,A>`
- **conductor ownership**：`.agents/tasks/<id>/manifest.json` 的 `ownership` 一律写目录前缀（`blood-code/vt/`，不是 glob `**`）——`jev.py precheck` 用字面 `f.startswith(p)`，glob 不展开会误报越界；不连续路径列多个前缀
- 磁盘格式测试覆盖平铺+嵌套 JSON（ISSUE-1）；seal 入参=不含顶层闭括号的前缀；worker 自报校验不可信，conductor 独立复核
- **CRC 复核**：`payload_crc`=std.hash.crc32c（session/main.blood:4），`seal` 补唯一 `}`（:13）。整行 = `<payload>,"crc":"<8位小写hex>"}`；`i=line.rfind(b',"crc"')` → crc32c(line[:i])（不加 `}`）比 `int(j['crc'],16)`；禁止 json.dumps 重序列化；帧类型字段是顶层 `type` 非 `item_type`
- **Channel/Sink 线性契约（T-24）**：Sink 进 fork 必须在 job 内 `ch.sink()`；泵收尾用 `sink.release()` 非 `close()`（close 后 `into_vec` 掉尾字节）；`try_send` 的结果必须 match；join 泵之后再 `into_vec` 排干
- **假网关 cancel 坑（T-21）**：`Net.accept_nonblocking` 不查 cancel token；cancel 后 `Net.connect` poke 一下 listener 再 join；replies 末尾加 done 哨兵
- **Blood 闭包传参坑（T-22）**：多行块闭包 `{ x => { ... } }` 后不能再跟实参；捕获闭包不能 let 绑定；cancel 参数放闭包形参之前
- 测量教训：宽字符行比对以 raw 字节为权威；termios 恢复以子进程内 stty 为权威；流式判定用内容 hash 采样 + 长任务 ≥1.5s 窗
- **blood 0.0.30（T-168）**：升级管道 = `blood pkg update` → `blood rewrite --to 0.0.30 --from 0.0.28 --apply` → `blood load .` → check/lint/test；0.0.30 是补丁版（api-diff 0/0/0），大头在 0.0.29。0.0.29 相关 breaking：`http.Tls` connect/connect_start 改收 move `std.os.Fd` 返 `Result`、`std.os.from_raw` 需 `needs { std.os.Libc }`、`std.sys.Poller` move-only、`std.ffi.CStr` scope-bound、`crypto.awslc` dep 需 `caps: [.Random]`（本仓无此依赖）；store 版本齐升：`CACHE_FORMAT` 47→52、`FORM_VERSION` 5→7、`CATALOG_VERSION` 10→11、std-store manifest 6→7、`CLOSE_CACHE_VERSION` 13→16、`hot_state_abi` v14→v15、`hot_box_tag` v2→v3。0.0.30：`OLDEST_CHECKOUT_PIN` 0.0.30（低 pin 须 `BLOOD_TOOLCHAIN=local`）；非 Windows AArch64 要求 Clang 18+/Apple Clang 17+（本机 Apple clang 21.0.0）；lent 局部变量重绑/返回 view 被拒（`view_escapes`）。
- **blood 0.0.28（T-166）**：根 `Grant` 必须带 `source:`；`http.tls.Live` 只是适配层，必须显式提供 `tls.Tls`——main 用 `tls.awslc.Sys`+`tls.awslc.Live`（`cli` 配 `tls.awslc` allow_ffi dep，cap `.Fs/.Random`），单测统一 `tls.Unaudited`（纯 Blood、零 host 能力）；`http.tls`/`tls` 直接依赖后要删旧的 `via:["http","tls"]` 根 Grant；`terminal` 裸 LF 由 KEY_ENTER 改解成 Ctrl-J（`vt/main.blood` 的 `legacy_lf` 改写已永不触发，留着无害）。
- **离线 CI（T-166）**：`cli` 依赖 `tls.awslc` 原生包（[anoma.ly](https://anoma.ly) 按 target 下载）→ 离线构建/测试须先联网 `blood pkg fetch`（缓存 git 检出 + native 包）；否则报 `prebuilt native archive … is not cached … cannot download while offline`（空缓存还会先报 `missing or invalid package provenance receipt`）。实测：fetch 后离线 `build`/`test` 均通过；`tls.awslc` 真实 HTTPS 实测 example.com → 200/1.2KB。
- codemode 预算头是 Lua `-- @options:`；macOS 无 timeout（python subprocess 包超时）；`rex window ls --json` 字段是 `label`；skill 发现只认 4 根（.claude/.agents skills）

### PR 台账（tt67wq/blood-code，2026-12-30）

- 2026-12-30 收官：main push 到 `a3b5685`（883 测试绿）；T-153..T-159（vt.blood 结构优化 P0–P5）全部合并；PLAN 瘦身（留档拆到 `PLAN-archive.md`）。
- 2026-12-30：main 曾 push 到 `6ec9abc`（843 测试绿）；本轮关闭 26 个「已在 main 实现」的 PR：#2 #4 #5 #6 #8 #11 #12 #15 #16 #17 #19 #22 #23 #24 #28 #29 #30 #36 #38 #41 #44 #47 #48 #49 #50 #51（逐单评论带 T/commit 依据，台账见 triage.md 末节）。余 open 18 单：#1 #3 #9 #10 #18 #21 #25 #26 #27 #31 #32 #33 #34 #35 #37 #40 #45 #46（候选/低价值，未实现）。
- 2026-12-31 收官：18 单全清——10 个 fix 由 T-161（`ef1024f`）/ T-162（`867550d`）落地并逐单评论关闭（#3 #9 #10 #18 #25 #26 #27 #32 #33 #35）；8 个测试/文档/重构低价值关闭（#1 #21 #31 #34 #37 #40 #45 #46）。当前 open PR = 0。
- 已闭（已被 main 取代）：#54（重复 B/T-81）、#52（重复 theme）、#20（重复窄表格）；#54 的 hardlink 防 TOCTOU / compactor 工具 ID 校验留作可选加固。
- 2026-12-29 巡检（T-89，表 `.agents/tasks/T-89/triage.md`）：关闭已在 main 的 8 个；高/中价值 23 + 存疑 2 录入「未完成」；低价值 9 个不入 PLAN。

### 已取消 / 不搬（记录）
- 已取消：双版本同任务集对照（M5 收官门，2026-12-31 决定不做，草案 `.agents/m5-task-set-draft.md` 已删）；超长 JSONL 治理（zstd 归档）。
- 不搬：MITM 代理与 20+ 客户端适配、SQLite/MySQL 会话仓储、四个顶层工具（破坏 codemode 唯一工具）、模型主动 nudge 压缩（先不做）、多代 LSM 全量实现（先块化后按需高层折叠）；MIT 代码若照抄需评估署名条款。

### 已完成（留档）

逐条明细（T-16..T-168 的 sha、测试数、要点）见 `PLAN-archive.md`；近期：
- T-170 `1a24756`（917）：README 精简——中英文两份同构压到 68 行 6 节（核心特点 6 条、快速开始、配置 JSON 示例、常用命令 8 条、快捷键、限制 5 条）；配置字段表、环境变量表、完整 slash 表、目录结构删去，细节指向 `blood-code/config/main.blood` 与 `PLAN-archive.md`。纯文档改动，无代码与测试变化。
- T-169 `effdd9b`（917）：resume（`--resume` / `/resume`）后 `/copy` 失效报 `No assistant reply to copy.`——`VtContext.last_reply` 只在实时回合写入、resume 时被清成 `""`；新增 `cli.last_assistant_reply(msgs)`（倒序取末条非空 assistant 回复，工具轮空内容帧跳过），`resume_into` 与 `vt_session` 启动（`--resume` / `--continue`）都从恢复历史填 `last_reply`。3 条新测试：纯函数、`/resume` 后 `/copy` 写出目标会话末条回复、`--resume` 启动 cooked `/copy`。
- T-168 `ff53d3b`（914）：工具链 blood 0.0.28 → 0.0.30（跨 0.0.29/0.0.30；0.0.30 仅补丁，api-diff 0 removed/0 changed/0 added）——`blood pkg update` 13 依赖锁 `c3b7430d145e` → `c28f09053cb2`；`blood rewrite --to 0.0.30 --from 0.0.28 --apply` 只改 `workspace.blood` 的 `toolchain:`（+63 条 note：`http.Tls` connect/connect_start 改 move `Fd`、`std.os.from_raw` 需 `std.os.Libc`、`Poller` move-only、`CStr` scope-bound，逐条核实 0 处源码需改）；`blood load .` 重建本地 store。
- T-167 `63f395f`（914）：resume（`--resume` / `/resume`）后 user 与 assistant 消息间空行丢失、画面挤在一起——`prefill_recent_lines` 没补实时路径的留白（`vt_session.blood:875` user 前 `"\n"`、`vt_render.blood` `emit_md_lines_to` 首个 assistant 渲染行前 `"\n"`）；新增 `vt.prefill_blank()`，摘要/user/assistant 每个可见块前推一行空行（assistant 空块不推）；`prefill_lines`/`prefill_lines_cols`/`startup_lines`/`/resume` 重绘同路径一并生效。
- T-166 `ddcf46a`（913）：工具链 blood 0.0.26 → 0.0.28（跨 0.0.27/0.0.28 破坏性变更）——根 `Grant` 补 `source: .Blood`；`http.tls.Live` 改为显式 `tls.Tls` 层：main 提供 `tls.awslc.Sys`+`tls.awslc.Live`（`cli` 加 `tls.awslc` FFI dep），测试统一 `tls.Unaudited`（224 个 provide 位）；`http.tls` 包加直依赖 `tls`（caps `.Fs`），删掉旧的 `via: ["http","tls"]` 根 Grant；`package.lock` 全量迁到 0.0.28 提交；`terminal` 裸 LF 解码改 Ctrl-J（既有 `is_ctrl_j` 已兼容）。
- T-165 `b314e38`+`1719b0b`（913）：键入后 Tab 补全用陈旧 origin 覆盖新键入（`/skills con<Tab>` → `/skills `）——T-156 统一 driver 后普通字符键入是 `.Continue`、不入 `ed.edits`，轮换只在编辑事件上重置；driver 改按字节批次收口（`rotation_after_bytes`），新增 tui_lab `skills-tab` 场景。
- T-164 `56e523d`+`a8c1532`（912）：resume 预填/重绘把 `/compact` 块摘要（`[conversation summary] bN seq A..B…`）当普通 user 消息渲染成 `you #N` 并占编号；摘要判据改为前缀 `[conversation summary]`（旧平铺头与块消息头同判）→ dim 摘要行、不占编号。
- T-163 `fe76f55`+`（补）`（909）：修增量重绘光标落点（`vt/frame.blood` 行宽即绝对列不再叠 GUTTER+2；行宽改 `vis_width` —— dark/light 提示符带 SGR，`str_width` 把转义当可见宽导致光标左偏）；`scripts/tui_golden.py` 首帧等首输出再起静止窗（修慢启动时键入被行规程回显的假红）。
- T-161 `ef1024f`（899）/ T-162 `867550d`（890）（合并后 903 绿）：PR 清理——10 个 open PR 的 fix 在现 main 重新落地（/resume 7 项：64KiB UTF-8 截断、精确 id 越 20 条、cwd 先筛后读 preview、切会话编号/标题、空回车取消待选、argv 多余参数；vt/config/skills 3 项：粘贴 CR、settings 读错区分、未闭合 frontmatter）。
- T-160 `4d896cd`（886）：vt/main.blood 几何纯搬家（wrap→`vt/wrap.blood`、block_geom→`vt/block_geom.blood`；main 1898→1230 行）。
- T-153..T-159 `1e39618..03d08b8`（843→883）：vt.blood 结构优化 P0–P5（见 §7）。
- T-150 `e1ba91d` / T-151 `93e316e` / T-152 `041d2e9`（838→843）：Ctrl+G 外部编辑器 + 两处 flaky 根治（`test_port(tag)` / `vt_test_port(tag)`）。
- T-148 `5c57c36` / T-149 `32ca325`（838）：端口错开 + `scripts/tui_golden.py` 真终端 golden。
- T-144 `1e3760e` / T-145 `4e776fd` / T-146 `cbdedfc` / T-147 `a4ce050`（821→838）：`/compact <说明>`、`make probe`、`--fork`、`/resume --find`。
