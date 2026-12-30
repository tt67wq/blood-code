# fx → Blood 功能迁移：规划与施工文档

源规格：/Users/admin/Project/Zig/fx（Zig 版，commit 9c8d489bab，版本 0.0.17）。
目标仓库：本仓库 blood-code（github.com/tt67wq/blood-code）。工具链：blood 0.0.26。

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

- **Blood pre-alpha**：1.0 前不保兼容；`workspace.blood` 锁 toolchain（0.0.26），升级单独排期。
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
    lua/ config/ gateway/ session/ compactor/ bridge/
    cli/               # main/engine/vt/resume/prompt/loop
    vt/                # VT 纯终端面（LineState 编辑器/status_line/事件渲染）
    spike_http/ spike_tui/   # M0 探路存档
```

## 7. 里程碑台账

M0–M5 + T-16..T-130 全部完成（详情见 git log 与 .agents/tasks/）；当前 754 测试绿，blood 0.0.26。
已完成项见 §8 留档。

### 未完成

**高价值**

**中价值**
- [ ] #24 续写前拒绝缺末尾换行的日志（M/低，#38 依赖）
- [ ] #50 手动压缩指定本次保留重点 `/compact <说明>`（S/低）
- [ ] #41 Ctrl+G 外部编辑器编辑当前草稿（M/低）
- [ ] #8 /resume 列表优先显示已保存标题（M/低）
- [ ] #38 `--continue` 继续当前目录最近有效会话（M/中，依赖 #24/#35）
- [ ] #11 摘要材料保留 tool_call_id 与任务进展（S/低）
- [ ] #49 `--stdin` 管道作为单轮消息（S/低）
- [ ] 视觉：user 行 rail `▌` 与 ` you #N ` 徽标之间加一个空格（`vt/main.blood` `user_line`：`▌${reset} ${chip}` → `▌${reset}  ${chip}`；`wrap_user` 与 `vt/main_tests`、`cli/vt_tests` 精确断言同步）（S/低；T-125 已合并，`vt/main.blood` 已空出，可做）

**存疑（部分已在 main，未关闭，待确认）**
- [ ] #36 `--fork <id> [--turn <n>]` 复制已完成轮次为新会话（中/M）：仅 SessionCopy 已随 #14 入 main
- [ ] #51 `/resume --find <词>` 按标题/首问筛当前目录会话（中/M）：仅切词前置已入 main

## 8. 速查与活页

技术要点（踩坑沉淀，写代码前先看）：
- Lua FFI：lua_pcall→lua_pcallk(L,n,r,f,0,NULL)；luaL_newstate 作分配器
- http：http.tls 独立 add；SSE 走 HttpStream.open+next_sse；本地明文网关要 StreamConfig{allow_http,allow_private_ips}；SSE 尾块 choices 可能为空（usage）
- tui：包要 ffi: Ffi {}；main 提供 Host/Libc/ExitCleanup/terminal.HostSys/TermWakeCtlSys；测试用 tui.TestApp
- Blood 语法：Option<T>；无 as 用 .to_u64()；! 非 not；try { expr? } catch { _ => ... }；${...} 内不转义引号；切片 s[a..b]（view 要 .clone()）
- 测试：内存盘 provide { std.sim.SimDisk(), std.sys.SimFs, ... }；写文件走 std.sys.Fs.write_all；TempDir path() 无 ?；assert 不支持消息参数
- 磁盘格式测试覆盖平铺+嵌套 JSON（ISSUE-1）；seal 入参=不含顶层闭括号的前缀；worker 自报校验不可信，conductor 独立复核
- **CRC 复核**：`payload_crc`=std.hash.crc32c（session/main.blood:4），`seal` 补唯一 `}`（:13）。整行 = `<payload>,"crc":"<8位小写hex>"}`；`i=line.rfind(b',"crc"')` → crc32c(line[:i])（不加 `}`）比 `int(j['crc'],16)`；禁止 json.dumps 重序列化；帧类型字段是顶层 `type` 非 `item_type`
- **Channel/Sink 线性契约（T-24）**：Sink 进 fork 必须在 job 内 `ch.sink()`；泵收尾用 `sink.release()` 非 `close()`（close 后 `into_vec` 掉尾字节）；`try_send` 的结果必须 match；join 泵之后再 `into_vec` 排干
- **假网关 cancel 坑（T-21）**：`Net.accept_nonblocking` 不查 cancel token；cancel 后 `Net.connect` poke 一下 listener 再 join；replies 末尾加 done 哨兵
- **Blood 闭包传参坑（T-22）**：多行块闭包 `{ x => { ... } }` 后不能再跟实参；捕获闭包不能 let 绑定；cancel 参数放闭包形参之前
- 测量教训：宽字符行比对以 raw 字节为权威；termios 恢复以子进程内 stty 为权威；流式判定用内容 hash 采样 + 长任务 ≥1.5s 窗
- codemode 预算头是 Lua `-- @options:`；macOS 无 timeout（python subprocess 包超时）；`rex window ls --json` 字段是 `label`；skill 发现只认 4 根（.claude/.agents skills）

### PR 台账（tt67wq/blood-code，2026-12-29）

- 已合入 main（672 测试绿）：#53 HistoryCut、#14 slim（含 #36）、#55+#56 草稿/排队（含 #39）、#43/#51/#57（`reset_through_seq`、切词、`/context --source`）。
- 已合入 main（T-122，715 测试绿）：#48 失败尾段、#4 续聊图片、#5 图片计入保留预算、#2 首帧 JSON 转义（PR 单未关）。
- T-124（merge `6825fbd`，727 测试绿）：落地 #17 管道排空、#22 Lua text 上限、#29 图片 MIME、#28 拒写末端软链接；PR #17/#22/#29/#28 单未关。
- T-125（merge `610ceed`，744 测试绿）：终端视觉分层（▎/┊ 竖条、`blood-code:` bold+accent、答案前空行、预览 4 行/70 列）；非 PR 项。
- T-126（merge `eace338`，748 测试绿）：压缩链四项（无 window 时 auto_compact_tokens 当预算、fold 阈值 4096→16384、任务锚点进摘要/折叠 prompt、offload 后 tool 帧 covers 对齐）；非 PR 项。
- T-127（merge `a5c10ac`，749 测试绿）：SYSTEM_PROMPT 写明轮次代价（一轮 = 一次往返 + 整个上下文重发）并给批量示例、先 grep 后分段读、一条 shell 跑多条校验；非 PR 项。
- T-128（merge `6150bbd`，751 测试绿）：user content 末尾附附件图绝对路径清单 `[attached images: …/images/N.png]`（wire 与落盘帧一致；屏幕 user 行与自动标题仍用原文）；非 PR 项。
- T-130（merge `3b8dfcc`，754 测试绿）：`lua/host.blood` `stack_str` 非法 UTF-8 改 `std.text.from_utf8_lossy`（U+FFFD），不再把 `text()` 输出静默吞成空串；非 PR 项。
- 已关（已被 main 取代）：#54（重复 B/T-81）、#52（重复 theme）、#20（重复窄表格）；#54 的 hardlink 防 TOCTOU / compactor 工具 ID 校验留作未来可选加固。
- 2026-12-29 巡检（T-89，表 `.agents/tasks/T-89/triage.md`）：关闭已在 main 的 8 个；高/中价值候选 23+存疑 2 已录入「未完成」；低价值/不收 9 个不入 PLAN。未 push、未关单。

### 已取消（不再做）
双版本同任务集对照 → 转正；超长 JSONL 治理（zstd 归档）。

### 不搬（记录）
MITM 代理与 20+ 客户端适配、SQLite/MySQL 会话仓储、四个顶层工具（破坏 codemode 唯一工具）、模型主动 nudge 压缩（先不做）、多代 LSM 全量实现（先块化后按需高层折叠）；MIT 代码若照抄需评估署名条款。

### 已完成（留档）
- lua `stack_str` 非法 UTF-8 静默吞输出（T-130，merge `3b8dfcc`，754 测试绿）：T-129 复测挖出——Lua `sub` 按字节切中文切在半个字上时 `text()` 输出含非法 UTF-8，`stack_str` 的 `bytes.to_str() ?? ""` 把整段输出吞成空串，工具结果只回 `(script ran ok; no text() output)`，worker 浪费 6/12 轮。改 `lua/host.blood` 一行 → `std.text.from_utf8_lossy(bytes)`（非法序列按 Unicode §3.9 换 U+FFFD；合法 UTF-8 不变、空串仍空、nil 仍 `""`）。测试 3 条（`lua_tests.blood`）：截断多字节 `雷`+峰首字节 → `雷�`、合法中文不变、孤立续字节各 1 个 U+FFFD。
- 图片附件路径对模型可见（T-128，merge `6150bbd`，751 测试绿）：`cli/vt.blood` 新增 `with_image_paths_suffix(text, images_abs)`（空图 `clone` 恒等；有图 → `\n\n[attached images: <abs1> <abs2>]`）；`vt_turn` 的 `content_text` 用于落盘 user 帧与 `messages`（wire content = 帧文本），`shown_text`（屏幕行）与 `vt.derive_title(text)`（自动标题）仍用原文。测试：`t128 with_image_paths_suffix` 单测 + `t128 vt_turn: attached image absolute path visible to the model` 端到端（wire contains 绝对路径 / 帧=content / stdout 无后缀 / title 帧无后缀）；既有 t48 两处断言同步。
- codemode 轮次开销（T-127，merge `a5c10ac`，749 测试绿）：`cli/prompt.blood` `SYSTEM_PROMPT` [3] 把「多步操作合进一个脚本，别拆成多轮调用。」换成四条：① 一轮 = 一次模型往返 + 整个上下文重发一遍（目标 15–25 轮/盘）；② 批量示例（一个脚本里 2×read_file + run_command `for f in a b c; do blood check $f; done` + edit_file + text）；③ 大文件先 `grep_files` 定位再 `read_file` 带 offset/limit 分段读（next_offset 续读）；④ 多条校验一条 shell 串跑。断言：`cli/loop_tests.blood` 新增 t127 测试 + 既有 system prompt 测试加防回退断言。
- 压缩链四项（T-126，merge `eace338`，748 测试绿）：`budget_for_settings` 在 `context_window==0` 且 `auto_compact_tokens>=compactor.MIN_TOKENS`(50k，提为 pub) 时拿它当预算（256000 → 80% 触发点 204800），否则仍回退 env/DEFAULT_BUDGET；`SUMMARY_BLOCK_MAX_BYTES` 4096→16_384（T-85 断言同步 4096/4097）；新增 `compactor.summarize_prompt_with_anchor`/`fold_prompt_with_anchor`（空 anchor 逐字节等价原函数），`engine.maybe_compact` 在 `keeps_first_user` 为真时把 `messages[1].content` 作锚点注入摘要与折叠 prompt；`session.is_offloaded_form(raw, content)` 对齐 offload 后 tool 结果的 covers 匹配（`engine.matches_message` 的 tool 分支容忍 offload 形式）。
- 终端视觉分层（T-125，merge `610ceed`，744 测试绿）：`vt/main.blood` `Theme` 新增 `ans_rail`/`think_rail`（dark 255/245、light 235/247、plain 空），`s_md` 升 bold+accent，`apply_slots` 同步 `dim→think_rail`、`marker→ans_rail`、`tag→s_md` 并删 `statusline→s_md`；`LineRole{Plain,Assistant,Thinking}` + `Line.role`，markdown 14 处构造标 `.Assistant`，prefill/startup/resume/emit_lines 透传；`wrap_with_pad` 折行内核 + `wrap_role`（Assistant ▎/Thinking ┊/Plain 2 空格，空行只出竖条无尾随空格，残行不加竖条）；ThinkingView 去 `⋯ `、折叠行去前导两空格、全 `.Thinking`；`emit_md_lines` 首段前补 `\n`；预览 4/4 行 + `PREVIEW_LINE_COLS=70` + `clip_vis`（ANSI 零宽保留、宽字符不劈半、活跃 SGR 补 reset）。
- #17 + #22 + #29 + #28 四项（T-124，merge `6825fbd`，727 测试绿）：`bridge.watch_child` 改用 `IoChild.wait_within(min(timeout_ms, 50ms))` 分段等待并逐片排空 stdout/stderr（大流量不再管道写满假超时；`TimedOut` 视为未退出、其它 IoError abort，顶部补 `scope_cancelled` 检查，取消/超时文案与 `shape_output` 不变）；Lua `text()` 按 join 后正文精确计 1 MiB（`sep` 仅非首行计 1、`utf8.offset` 截到完整字符、`room<0` 直接 false、写满后不再追加且返回 false，marker 在正文外）；`gateway.image_mime(head)` 统一嗅探 PNG/JPEG/GIF/WebP，`image_parts` 的 data URL 按实测 MIME（未知头回退 PNG），`cli.is_image_file` 复用；`write_file`/`edit_file` 经 `reject_symlink` 拒绝末段软链（含悬空，父目录软链放行，不跟随链接）。
- 合并 /context 进 /status（T-123，merge `fea1acc`，719 测试绿）：`/status` 输出 7 行（session/model/provider/effort + `context: <used> used / <window> window / <budget> budget tokens (<pct>%)`（实测优先、无实测回退 `compactor.estimate_tokens`）+ `breakdown:` 分项 + `messages:`）；`/status --source [keyword]` 同旧 `/context --source`（其余 payload 忽略走 7 行）；`/context` 留隐藏别名（行为同 `/status`，`/help` 与 Tab 补全不再列，`classify_action` 仍当已知命令）；`context_lines(messages, used, budget, window)` + `status_lines(t, messages, budget, measured)`；help 16 行；README 中英同步。
- #48 + #4 + #5 + #2 四项（T-122，merge `c7e6996`，715 测试绿）：`bridge.shape_output` 超限才写 `truncated:true`，失败（非 0/信号/Unknown）时头+`\n...\n`+尾段（stderr 非空取 stderr 尾、否则 stdout 尾，≤8192B 两处 UTF-8 边界）总长 ≤1 MiB，成功超限仍只留前缀；`cli.messages_with_history(system, history)` 统一 `ask_resume`/`vt_session`/`resume_into` 三处（克隆 ChatMessage，images/tool_calls 保留）；`compactor.plan` 的 `room` 与候选组 `unit_chars` 计入 `IMAGE_TOKENS*4`（`BYTES_PER_TOKEN`），最后一条带图 user 消息不因超预算被摘要；`session.Log.create` 的 `id`/`workspace` 走 `std.json.encode`（旧日志读取不变）。
- #6 read_file 末尾完整 UTF-8（T-120，merge `4e4c43c`，701 测试绿）：`bridge/main.blood` `utf8_prefix` 区分「被 1 MiB 上限截断」与「真 EOF」——`end < xs.len()` 时 `std.bytes.utf8_rewind_incomplete(xs, end)` 回退到字符边界；真 EOF 直接整段解码（坏编码仍 `std.Malformed`）；`café`/`中文`/`ok🙂` 结尾无换行、恰好 1 MiB、切在完整字符/字符中间均正确。
- 压缩触发校准到实测 token + footer compact@ 真实触发点（T-118，merge `7a55c29`，698 测试绿）：`compactor.compact_trigger(budget)=budget*80/100`；`calibrated_tokens(est_now, est_at, measured)` / `estimate_units(budget, est_at, measured)`；`Turn.last_prompt_tokens/last_estimate_tokens`（`run_turn` 在有 usage 时与当次请求粗估一起落值）；`maybe_compact` 未校准走旧 `should_compact`，校准后 `calibrated > compact_trigger(budget)`，plan 的 room 用 `estimate_units` 换回粗估口径；`vt.status_line(used, budget, compact_at, window, th)` 的 `compact@` 显示真实触发点（256k budget → `compact@204k`）。
- #30 取消工具批次补齐未执行结果（T-116，merge `fd83eae`，690 测试绿）：`run_turn` 用 `executed` 记已进入执行路径的调用数；取消时给 `executed..len` 每个未执行调用按声明顺序补 `tool call cancelled before execution`（messages 的 role:tool + 日志 tool_result 帧），不重复补已执行/被中断的调用，不执行剩余脚本、不发下一轮。
- #23 + #16 截断/断流门禁（T-112，merge `0b7b10d`，688 测试绿）：网关 `Reply`/`ChunkAcc` 加 `truncated`（`finish_reason=="length"` sticky，`acc_apply` 在取 delta 前判）；`run_turn` 工具回复只有 `done && !truncated` 才执行（否则保留已收正文 + `warning: incomplete tool reply (...); tool calls not executed` + done=false 失败收尾，整批不落帧不执行）；`maybe_compact` 摘要与 fold 拒绝未结束/被截断的 reply（`warning: compaction summary incomplete; continuing with full history` / `fold_warn`，不写 checkpoint）。
- 工具卡片头宽度饱和减法（T-113，merge `fae921e`，681 测试绿）：`vt/main.blood` `.ToolStart` 的 `fill` 改 `if w > hw { w - hw } else { 0 }`，长工具名（模型幻觉，head 宽 > 72）不再 u64 下溢；短名输出不变。
- #19 围栏标题下溢（T-110，merge `61cec9e`，679 测试绿）：`vt/markdown.blood` 开围栏 `fill` 改饱和减法（`hw >= MD_WIDTH → 0`），长 info（如 `rust file=src/main.rs title=…`）不再 u64 下溢崩溃；`head` 原样不截断；测试覆盖长 info/边界 24/23/CJK 按显示宽/正文+闭围栏。
- #15 粘贴新图片避开已有附件（T-108，merge `328bd44`，678 测试绿）：`cli/vt.blood` 新增 `clipboard_image_slot(dir, pending_len) = next_image_slot(dir, pending_len+1)`；`attach_clipboard_image`（`/paste` 与 raw Cmd+V 共用）改用它，不再拿 pending 个数当文件槽位覆盖历史 `images/N.png`；提示行 `📎 #k` 仍为 pending 序号（与 `[image #k]` 占位一致）；`/image` 与路径提升本就走 `copy_image_into`。
- 会话内 `/resume` 重绘最近对话（T-106，merge `37ec289`，676 测试绿）：`vt.prefill_recent_lines(history, th, cols, max_msgs)`（可见消息判据同 `prefill_lines_cols`，取最后 max_msgs 条，user rail 沿用全文编号，截断前置 dim 提示行 `… N earlier messages not shown (total T)`；`prefill_lines_cols` 改为委托它）；`resume_into` 在 `resumed` 行后接 `RESUME_REDRAW_MAX=20` 重绘（`ctx.cols` 由 `submit_slash_or_text` 顶部 `out_cols()` 刷新）；`/resume <arg>` 与 resume_pick 都生效；空历史只留 resumed 行。
- `--list` WORKSPACE 列（T-102 路径列 → T-104 改 WORKSPACE，merge `2cfb982`，672 测试绿）：`SessionInfo.workspace`（T-49，session_created 首帧 cwd）；`session_rows` 列序 `ID(18) WORKSPACE(30) MTIME(20) FIRST USER MESSAGE`（workspace 原样 pad、空补 30 格）；`list_sessions` 表头同步；T-102 的 path 字段/`abbreviate_home`/目录路径计算已撤。
- #47 read_file 行范围（T-97，merge `2eee9e9`，670 测试绿）：`read_file {path, offset?, limit?}`；都不传走 `read_file_whole`（旧行为不变）；`offset`（1 起始）/`limit`（最多行数），`bridge/read_lines.blood` 64 KiB 分块扫描、完整行原样（CRLF/空行/末行无换行/UTF-8）；limit 或 1 MiB 上限截断 → `truncated:true` + `next_offset`；单行 >1 MiB → error 含 `continue at offset N+1`；`offset=0`/`limit=0` → ToolError；`cli/prompt.blood` SYSTEM_PROMPT 示例 + TOOL_DESCRIPTION 说明续读。
- Chat Completions 流式超时（T-99，merge `0bc8afb`，659 测试绿，ISSUE-7）：`gateway.chat_request(base_url, body)` 统一构造请求并 `.with_timeout(http.ClientTimeout.streaming())`（connect 10s / headers 120s / total 0 / idle 60s）；`gateway.chat_tools_effort` 与 `cli/engine.blood` `chat_prechecked` 均接入（原默认 total 60s 会把慢模型长思考请求在 60 秒切断）。
- ISSUE-6 误判中断修复（T-96，merge `1121664`，658 测试绿）：`run_tool_call` 的 `bridge_interrupted` 改为看取消令牌（`tok.is_cancelled()`），不再嗅 `text_output` 里的 bridge 中断标记串；回归测试：脚本 text 输出含该串 + 未取消令牌不中断（served==2）。
- #44 中断保存已显示回复（T-94，merge `ed6dde3`，656 测试绿）：`run_turn` 每轮请求前重置 `partial`，两处流式回调在 `cancel is .Some(_)` 时把 delta 拼进 partial；`catch Cancelled` → `final_text = partial.clone()`（日志帧/messages/outcome 一致）；thinking 不入正文、跨轮隔离、正常完成仍用 `r.text`；其它取消点不变。
- `/copy` 写临时 md + 路径进剪贴板（T-92，merge `4e60fda`，652 测试绿）：`cli/vt.blood` `copy_tmp_dir`（TMPDIR 去尾 `/`，缺省 `/tmp`）、`copy_file_path`（`${dir}/blood-code-copy-${t.id}.md`，覆盖写）、`write_copy_file`（`std.sys.write_text`，IoError→false）；dispatch `.Copy` 无回复→`No assistant reply to copy.`、写失败→`Failed to write <path>`、成功→`copy_to_clipboard(path)` 并输出 `Copied to <path> (path on clipboard)` / `(clipboard copy failed)`；slash help/README 更新。
- `--model <name>` 参数（T-90，merge `1cfd51a`，648 测试绿）：`config.model_flag()` + `Settings.known_models`（model_metadata 键）；`load()` 用覆盖模型的 efforts/context_window；`parse_args` 剥 `--model`（重复/缺值/空 → BadArgs，`--slim` 拒）；`check_model` 未知模型 → `--model X: unknown model for provider <p>`；dispatch 先 model 后 effort；usage/README。
- D `/expand` + 块 id（T-87，merge `e6d10f1`）：`SummaryBlock.id`（旧日志补 1..n，折叠块 max+1）；块消息头 `[conversation summary] b{id} seq {from}..{to}`（`block_message`）；`/expand <bN|#N|N|关键词>` 从 log 取 covered 原始帧（6000B UTF-8 截断、关键词最近 4 帧、每会话 3 次），落 user 帧并重注入 messages；slash help/补全/classify 接线。
- C 摘要块化 + 多代折叠（T-83 `6784804` / T-85 `e2526ad`）：checkpoint 带 `blocks`（SummaryBlock id/from/to/level/summary；旧单 summary 迁移 1 块）；每次只折新增区间、旧块不重写（稳定前缀）；>4 块或 >4096B 经 gateway 折 level+1 高层块（失败 Warning 保留原块）。
- `/context --source` 原文查询 + 依赖（PR #43/#51/#57，`a2ee10b`）：`cli/context_source.blood`；`reset_through_seq`（#43）；`slash_word_end` 切词（#51）。
- session slim（PR #14，`c8cd847`）：`--slim <id>` 用 SessionCopy 复制首问+最新块+尾段成新会话。
- 回合中草稿/排队指导（PR #55 `1116b71` + #56 `710c587`，含 #39）：`cli/busy_input.blood`/`busy_view.blood`/`turn_input.blood`；Enter 排队，下一模型请求前 drain。
- B 大工具结果外置 + CAS（T-81，`e6f3610`）：`session/blob.blood` BLAKE3 CAS `~/.blood-code/blobs/<hex64>`；>16384 字节外置（2KB UTF-8 预览+字节数+路径），日志全文、缺 blob 回退原文。
- 宽表格排版（T-69/T-71，`e72b4a7`）：`Line.table` + `fit_widths` + 窄屏 key:value fallback。
- theme 对齐 fx（T-73 → T-75/77/79，`0ba507e`）：fx_dark/fx_light 色板；`~/.fx/themes/*.json`（hex/256、sibling、回退）；996n 探测 + probe 前移。
- A 摘要质量（结构化模板+首条 user 保留）；D 的 `/context`；glob_files UTF-8 崩溃；T-56..T-61 VT 外观（细节 git log）。
