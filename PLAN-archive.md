# PLAN 留档（PLAN.md 已完成项明细）

从 PLAN.md 拆出（2026-12-30 PLAN 瘦身）。新条目前缀照旧：`- T-<n> \`<merge sha>\`（<测试数>）：<要点>`。
- T-160 `4d896cd`（886）：vt/main.blood 几何纯搬家 —— wrap 组（CARD_WIDTH/GUTTER/RIGHT 等常量、usable_cols、block_unit、wrap_margined_with、wrap_with_pad、clip_vis、card_width、user_line、wrap_user、wrap_margined、wrap_role、wrap_user_cont、clip_width）→ `vt/wrap.blood`（399）；block_geom 组（BlockGeom、Rendered、disp_row/col、block_render、submit_clear_geom、redraw_seq、block_clear_lines、block_phys_rows、submit_clear_seq、enter_seq、leave_seq）→ `vt/block_geom.blood`（279）；`vt/main.blood` 1898→1230 行；纯搬家（非空行 0 缺失、顶层符号 112→112）；守卫 `vt/structure_tests.blood` 3 条。

- T-138 `a58ba4a`（808）：#49 `--stdin` 单轮消息（`Args.stdin`；与位置消息/`--list`/`--slim` 冲突 BadArgs，可与 `--resume <id>` 组合；stdin `from_utf8_lossy`，空白→NoMessage；usage 抽 `USAGE`）+8 测试。
- T-140 `6f6d857`（816）：#24 `Log.open_existing` 单读字节，非空且末字节非 `\n` → `BadLine{line=完整行数+1}`（`replay` 只读路径不变）+4 测试。
- T-159 `03d08b8`（883）：P5 帧差绘制 + 空闲零写 —— `vt.FramePainter`（frame.blood 207 行）+ `redraw_prompt_diff`；suggest_drive/bare_drive 每 tick 走帧差；tui_lab `idle` 场景（`idle MS`/`assert_quiet` 步）；`vt/frame_tests.blood` 8 条 + `cli/vt_frame_tests.blood` 2 条。
- T-158 `13d3bec`（872）：P4 vt.blood 拆 5 同包模块（vt.blood 2848→99 行，纯搬家；符号集 135→135、旧行 0 缺失）；`vt_structure_tests.blood` 2 条守卫（vt.blood ≤400 行、5 模块存在）。
- T-157 `e5dc9a4`（870）：P3 dispatch_slash 表驱动 —— 268 → 46 行分发器 + 15 个 `slash_*` handler；`vt_slash_tests.blood` 6 条。
- T-156 `9564e36`（864）：P2 输入循环合一 —— 纯 `input_step(st, ev) -> Vec<InputCmd>` + `input_advance`；`run_input_loop(mode, …, cooked_callback)` 一个 driver（bare_drive/cooked_drive/suggest_drive）；cooked 两处 `submit_slash_or_text` 合 `cooked_submit_line`；`vt_input_tests.blood` 12 条。
- T-155 `25de5f9`（852）：P1 VtOut 单一输出口 —— `cli/vt_out.blood`（VtSink Live/Capture；`VtOut.live()` 默认；write_bytes/write_str `?`、*_ignore 吞错；capture 测试面 priv）；`vt.blood` 38 处直写清零（ctx.out 注入 + *_to 变体），audit 69→33 sites（白名单删 vt.blood 10 条）；+9 测试。
- T-153 `1e39618`（843）：P0 验证基座① —— `scripts/tui_lab.py` 真 PTY lab（6 场景 help/resume-empty/compact-empty/help-resize/unknown-slash/type-no-enter；静止等待 wait_stable；tape `BCTP\x01` 录制 + `--replay` 离线回放 + 屏等硬断言；`--record/--list/--scenario/--bin`）；`scripts/test_tui_lab.py` 48 条；`fixtures/tui_lab/`；Makefile tui-lab/tui-lab-test/audit/audit-test。
- T-154 `469c65c`（843）：P0 验证基座② —— `scripts/audit_writes.py` 终端直接写审计（8 种 Stdio 写 primitive，跳过 `*_tests.blood`/`spike_*`，`.blood` 缓存目录不误扫）；`scripts/audit_writes_allowlist.json` 22 条 file+function 锁住当前 69 处写点；`scripts/test_audit_writes.py` 20 条。
- T-152 `041d2e9`（843）：flaky 根治（vt 侧）—— `vt_test_port(tag)` 同款 pid 槽 + 探绑；`vt_tests.blood` 39 处硬编码端口清零（并发 2×3 轮 181/181 绿）。
- T-150 `e1ba91d`（843）：#41 Ctrl+G 外部编辑器 —— `ExternalEdit` 键位（legacy 0x07/kitty g+CTRL，busy 吞掉）；`editor_core` 抽出与 `/editor` 共用；真 tty 退 raw→编辑器→重进 raw 回填不提交；+5 测试。
- T-151 `93e316e`（838）：flaky 根治（engine 侧）—— `test_port(tag)` 按 pid 取端口槽 + 探绑顺延；`engine_tests.blood` 56 处硬编码端口清零（并发 2×3 轮 61/61 绿）；`vt_tests.blood` 39 处待 T-150 后处理。
- T-149 `32ca325`（838）：真终端 golden —— `scripts/tui_golden.py`（pty 起 `bin/blood-code` + 最小 VT 屏解析）比对 `fixtures/tui_golden/{help,resume-empty,compact-empty}.txt`；`make tui-golden`。
- T-148 `5c57c36`（838）：flaky 治理 —— 8 个假网关端口被两测试共用（并发 bind 撞车→IoError），vt 侧改 41000–41007 全局唯一；确定性复现+3 轮整跑绿（`flaky.md`）。
- T-147 `a4ce050`（829）：#51 `/resume --find <词>` 按标题/首问筛（ASCII 大小写不敏感、中文原样、取前 20、pick 只含命中）；`resume_list_rows` 抽出复用；+4 测试。
- T-146 `cbdedfc`（838）：#36 `--fork <id> [--turn <n>]`（`session/fork.blood` 走 SessionCopy；turn n 须末帧为 assistant 文本；stdout 只打新 id）；+9 测试。
- T-144 `1e3760e`（825）：#50 `/compact <说明>`：`Action.Compact{focus}`；`summarize_prompt_with_anchor(..., focus="")` 锚点后材料前插「本次保留重点」块（focus 空逐字节不变）；`compact_now`/`maybe_compact` 透传；+4 测试。
- T-145 `4e776fd`（821）：`make probe` 复测盘：`scripts/probe.py`（parse 指标 / run 跑固定任务写 `.agents/probes/`）+ `scripts/test_probe.py` 7 条 + `make probe/probe-test`（无图：单轮 CLI 不支持附图）。
- T-143 `f177e49`（821）：#38 `--continue ["一句话"]`；`continue_id(home,cwd)` 取 cwd 下 mtime 最新且 `open_existing` 通过的会话（跳过坏行/缺换行）；冲突 `--resume/--list/--slim/--stdin` → BadArgs；+4 测试。
- T-142 `77bf371`（817）：#8 补完：VT `/resume` 候选行 title 优先、回落 preview（同 `session_rows` 规则）+1 测试。
- T-141 `2de869f`（812）：#8 `SessionInfo.title`；`preview_and_title` 单次 replay 同取首问+标题；`session_rows`/`--list` 表头 → `TITLE`，标题优先回落 preview +4 测试。
- T-139 `2545e72`（800）：#11 摘要材料 tool 消息带 `tool_call_id:` 行；模板加 `## 任务进展`（五→六小节）；`push_summary_template`/`push_summary_materials` 抽公共 helper 消掉 T-126 两处 prompt 复制。
- T-137 `73d7f77`（800）：静默失败审计（`audit.md` 80 处逐条定性 S=74/F=6/X=0）；6 处 T-130 类 `?? ""` 吞非法 UTF-8 改 `from_utf8_lossy`（take_line/cooked EOF×2/busy 粘贴/Editor 粘贴/overflow_400）+5 回归；20 处 `catch { _ =>` 加注。高价值区清空。
- T-136 `df23d90`（795）：user 行 rail 与 ` you #N ` 徽标间改两空格（`user_line`）；`vt/fuzz_tests.blood` t131 checker 对极窄列（usable<11 徽标折行）改字符守恒 + 宽度上界，cols=0 仍逐字节。
- T-134 `dbbcf84`（795）：compactor 纯函数性质测试（`compactor/fuzz_tests.blood` 7 条 tape 测试，tests-only）：触发点/估算/plan 不变量/锚点 prompt 剥离后逐字节等价。
- T-135 `5e34d41`（788）：SSE 分片 + tool_call JSON fuzz（`gateway/fuzz_tests.blood` + `cli/fuzz_tests.blood` 6 条 tape 测试，tests-only）：三面分片等价、随机 chunk JSON、arguments 分片重组、`script_of` 随机 JSON、`tool_calls_array` 往返。
- T-133 `9b49976`（782）：Lua 沙箱 fuzz（`lua/fuzz_tests.blood` 10 条 tape 测试，tests-only）：随机脚本字节、text 1MiB 多字节边界、tools.call 桥垃圾/超大回复、watch 中断。
- T-131 `1f81ac7`（772）：vt 渲染 fuzz + LineState 性质测试（`vt/fuzz_tests.blood` 10 条 tape 测试）；**修真 bug**：ESC 后接非 ASCII 时 `i+2` 切片落进 UTF-8 中间 → 只吞 ESC（`wrap_with_pad`/`clip_vis`/`wrap_user`/`vis_width`/`wrap_vis` 五处）。
- T-132 `719d0f3`（762）：session v2 JSONL fuzz —— `session/fuzz_tests.blood` 8 条 tape 性质测试（tests-only）：seal/crc 往返、随机字节/翻 bit/逐字节截断/重排混垃圾、写读字节幂等（MemFs+Fixed 钟）、blocks 折叠 ≤4 覆盖连续 id 唯一。
- T-130 `3b8dfcc`（754）：`lua/host.blood` `stack_str` 非法 UTF-8 改 `std.text.from_utf8_lossy`（U+FFFD），不再静默吞 `text()` 输出（T-129 复测挖出）。
- T-128 `6150bbd`（751）：user content 尾附 `[attached images: <abs…>]`（wire = 落盘帧；屏幕行与自动标题仍原文）。
- T-127 `a5c10ac`（749）：SYSTEM_PROMPT [3] 写明轮次代价 + 批量脚本示例 + grep 优先 / 分段读 + 一条 shell 跑多条校验。
- T-126 `eace338`（748）：压缩链四项（无 window 时 `auto_compact_tokens` 当预算；折叠阈值 4096→16384；任务锚点进摘要/折叠 prompt；offload 后 covers 对齐）。
- T-125 `610ceed`（744）：终端视觉分层（▎/┊ 竖条、`blood-code:` bold+accent、答案前空行、预览 4 行/70 列、`Line.role`）。
- T-124 `6825fbd`（727）：#17 子进程分段等待+双管排空、#22 Lua text 1 MiB 按 join 后精确计、#29 `image_mime` 嗅探、#28 拒写末端软链。
- T-123 `fea1acc`（719）：`/context` 并进 `/status`（7 行 + `context: used/window/budget (pct)`）；旧命令留隐藏别名。
- T-122 `c7e6996`（715）：#48 失败尾段 8192B、#4 续聊图片、#5 图片计入保留预算、#2 首帧 JSON 转义。
- T-120 `4e4c43c`（701）：#6 read_file 末尾完整 UTF-8（`utf8_rewind_incomplete`）。
- T-118 `7a55c29`（698）：压缩触发校准到实测 prompt_tokens；footer `compact@` 显示真实触发点。
- T-116 `fd83eae`（690）：#30 取消工具批次补未执行结果帧。
- T-113 `fae921e`（681）：工具卡片头宽度饱和减法（长工具名不再下溢）。
- T-112 `0b7b10d`（688）：#23/#16 截断/断流门禁（`finish_reason=length` sticky，不执行工具）。
- T-110 `61cec9e`（679）：#19 围栏标题下溢（饱和减法）。
- T-108 `328bd44`（678）：#15 粘贴新图片避让历史槽位（`clipboard_image_slot`）。
- T-106 `37ec289`（676）：会话内 `/resume` 重绘最近 20 条（`RESUME_REDRAW_MAX`）。
- T-102/T-104 `2cfb982`（672）：`--list` 加 WORKSPACE 列（session_created 首帧 cwd）。
- T-97 `2eee9e9`（670）：#47 `read_file {offset, limit}` + `next_offset` 续读。
- T-99 `0bc8afb`（659）：Chat Completions 流式超时（idle 60s，不再 60s 切断长思考）。
- T-96 `1121664`（658）：ISSUE-6 误判中断（看取消令牌，不嗅输出串）。
- T-94 `ed6dde3`（656）：#44 中断保存已显示回复（partial 拼接）。
- T-92 `4e60fda`（652）：`/copy` 写临时 md + 路径进剪贴板。
- T-90 `1cfd51a`（648）：`--model <name>` 参数（known_models 校验 + effort 前置校验）。
- T-87 `e6d10f1`：`/expand` + 块 id（`[conversation summary] b{id} seq from..to`）。
- T-83 `6784804` / T-85 `e2526ad`：摘要块化（SummaryBlock）+ 多代折叠（>4 块或 >4KiB 折 level+1）。
- PR #43/#51/#57 `a2ee10b`：`/context --source` 原文查询 + `reset_through_seq` + `slash_word_end` 切词。
- PR #14 `c8cd847`：`--slim <id>`（SessionCopy 复制首问+最新块+尾段）。
- PR #55 `1116b71` + #56 `710c587`（含 #39）：回合中草稿/排队（Enter 排队，下一模型请求前 drain）。
- T-81 `e6f3610`：大工具结果外置 BLAKE3 CAS（>16384 外置，2KB 预览+路径；缺 blob 回退原文）。
- T-69/T-71 `e72b4a7`：宽表格排版（`Line.table` + `fit_widths` + 窄屏 key:value 回退）。
- T-73→T-79 `0ba507e`：theme 对齐 fx（fx_dark/fx_light 色板、`~/.fx/themes/*.json`、996n 探测）。
- 更早（T-16..T-61 等）：摘要质量模板 + 首条 user 保留、`/context`、glob_files UTF-8 崩溃修复、VT 外观 — 细节见 git log。

## vt.blood 优化方案原文（2026-12-30，T-153..T-159 已全部落地）

诊断：`cli/vt.blood` 2508 行 / 96 函数 / 369 分支关键字；`VtContext` 24 字段（全文件 93 行引用）；直接 `Stdio.write_out` 29 处；输入循环 4 套（raw_loop / raw_edit_loop / raw_suggest_loop / cooked_loop）；大函数 dispatch_slash 274 行、raw_suggest_loop 238、vt_turn 116、raw_edit_loop 89、submit_slash_or_text 87、resume_into 78。复杂在「输出散、循环多、slash 巨型 match」，不在几何（vt/main.blood 不动）。

六步（每步先有验证兜底）：
- P0 验证基座：`scripts/tui_lab.py` 真 PTY 场景 + 静止等待 + 不变量 + tape 回放；`scripts/audit_writes.py` 直接写审计（白名单）。
- P1 VtOut 单一输出口：新建 `cli/vt_out.blood`，29 处 write_out → 0，测试可注入 sink。
- P2 输入循环合一：`step(state, event) -> [Cmd]` 纯函数 + 一个 driver，raw/cooked 共用；`submit_slash_or_text` 两个调用点合一。
- P3 slash 表驱动：`dispatch_slash` 274 → ≤60 行，每命令一个 handler。
- P4 拆文件：vt_session / vt_slash / vt_render / vt_editor_x / vt_resume；vt.blood ≤ 400 行。（2026-12-30 决定：VtContext 字段不拆——134 处构造点，收益低，只拆文件。）
- P5 差异绘制：`redraw_prompt` 只发变化行；trace 字节数当指标；空闲 0 字节。

验证方案借 fx（`/Users/admin/Project/Zig/fx`）：分层（纯函数测试 → tmux/pty Render Lab → FX_RECORD tape 回放 → 原生只作人证）；`waitForStableGrid`/quiescence 静止等待；analyzer 不变量；`audit-direct-writes.ts` 写点白名单；frame fixed-point + terminal diff。

tape 回放：`BLOOD_CODE_RECORD=<path>` 录二进制 tape（头 magic + 帧 `(delta_ms, kind, payload)`；kind = stdout/stdin/resize/sigint/marker）；replay 把 stdout 帧喂给 VT 网格解析器，resize 帧调 resize，逐帧/最终屏与 golden 比。

验收（每任务）：`blood check`；`BLOOD_NO_VERDICT_CACHE=1 blood test` ≥843 全绿；`blood lint` 实际警告 ≤76；`make build`；原 3 个 tui golden 逐字节不变。T-153/T-154 可并行；T-155→T-159 都动 vt.blood 必须串行。

不做：vt/main.blood 的几何（wrap/LineState/block_render）、markdown、theme。

## T-161 / T-162（2026-12-31）PR 清理：18 个 open PR 全清

- T-162 `867550d`（red `3146965` / green `c55e8be`，890 测试）：`vt/main.blood` `Editor.feed_bytes` `.Paste` 显式 `\r\n`/`\r`→`\n`（#9）；`config/main.blood` `load()` 区分 `NotFound`→MissingSettings、`>1MiB`→`exceeds the 1 MiB limit`、其余→`cannot read ${path}: <msg>`（#25）；`cli/skills.blood` `parse_skill_frontmatter` 未闭合 `---` → 空元数据按目录名兜底（#10）。
- T-161 `ef1024f`（red `1ed7b9b` / green `7532f65`，899 测试）：`cli/resume.blood` `first_line_workspace` 先按字节找 `\n` 再 `from_utf8_slice`（#3）；`parse_mode` 拒绝多余位置参数三条文案（#27）；`sessions_in_workspace` 先筛 cwd 再读 preview/title（#35）；`cli/vt_resume.blood` `direct_resume_id` 精确 id 不受 20 条展示上限、16 位数字 id 优先按 id（#32）；`resume_into` 重算 `ctx.user_count`、目标无标题/`/new` 清终端标题（#18 #33）；`cli/vt_session.blood` `blank_cancels_pick` 空回车取消 `/resume` 待选（#26）。red 段 890/899（9 红）实证。
- 关闭的低价值 8 单：#1 测试夹具路径（仅仓外 cwd 受益）、#21 仅补回溯测试、#31 仅测试、#34 估算显示差、#37 纯文档、#40 纯重构、#45 GitHub Pages 首页、#46 假网关测试竞态重构。

## T-163（2026-12-31）增量重绘光标落点

- 现象：T-159 `FramePainter.paint` 增量路径键入后光标左偏 4 列（用户报「光标永远在左边」）。
- 根因：`vt/frame.blood` 增量路径把 `rows[row]`（已含 gutter+prompt 前导）当逻辑行，`cur_col = disp_col(GUTTER+2+行宽, …)` 多叠 GUTTER+2，随后多发 `ESC[4D`。
- 修：`cur_col = disp_col(rw, rw, unit)`（rw = 行显示宽 = 写完后的绝对列）。3 条新测试（hint→键入、改行+行中光标、逐字键入）。
- 顺带：`scripts/tui_golden.py` 首帧读取加 `need_output`——慢启动时 0.2s 静止窗先到，键入被行规程回显成 `/help` 假红（把 IDLE_WAIT 压到 0.005 可稳定复现）。

### T-163 补修（同日，用户复测仍左偏）

- 首个修法只覆盖 `Theme.plain()`（提示符无 ANSI）的测试，真实 dark/light 主题 `prompt = "ESC[1;38;5;255m❯ESC[0m "` 含 SGR。
- `std.text.str_width` 不是 ANSI 感知：把 `ESC[1;38;5;255m` 等转义字节当可见宽 → 行宽偏大 → 光标回跳十几列，落到行首。
- 修：增量路径行宽改 `vt.vis_width`（markdown.blood 的 ANSI 感知宽度，CSI/OSC 零宽）。3 条 dark 主题测试（hint→键入、改行+行中光标、逐字键入）；pty 逐字键入实测每步都收在 `ESC[K`，不再有回跳。

## T-164（2026-12-31）resume 块摘要消息渲染

- 现象：`/resume` 或 `--resume` 后历史重绘把 `/compact` 摘要块显示成 `you #4 [conversation summary] b94 seq 4531..4612` + 整段原始 markdown（`## 任务目标 …`），且块摘要占用了 `you #N` 编号（与 `ctx.user_count` 口径不一致）。
- 根因：T-106 的摘要判据只认旧平铺头 `"[conversation summary]\n"`；T-87 的块消息头是 `"[conversation summary] bN seq A..B\n…"`，两条判据都没命中 → 走普通 user 分支（`user_line` + `user_n += 1`）。
- 修：`vt/main.blood` 新增 `is_summary_msg`（前缀 `[conversation summary]`，平铺/块同判）与 `summary_text`（去掉头与换行/空格）；`count_user_msgs`、`prefill_recent_lines`（total / skipped / user_n / 渲染）统一用它 → dim `· [conversation summary] …` 摘要行，不占编号。
- 测试 3 条（`vt/main_tests.blood` 2 + `cli/vt_tests.blood` 1：块摘要 dim 行、不占号、`prefill_recent_lines` 计数与编号、`/resume` 重绘线路）；red 3/3 → green 3/3，全量 909 → 912。

## T-165（2026-12-31）键入后 Tab 补全用陈旧 origin 覆盖新键入

- 现象：`/skills` Tab → `/skills `，再键入 `con` 后 Tab，输入行回退成 `/skills `（具体 skill 名补不出来）；用户报「slash skills 没法补全具体 skill name 了」。
- 根因：T-156 统一 driver（`input_step`/`input_advance`）时，「有新键入 → 结束本轮 Tab 轮换」的重置只留在 `input_advance` 的 `_` 臂；而 `feed_bytes` 只把非 `.Continue` 决策入 `ed.edits`，普通字符键入不产生编辑事件 → 该重置永不触发。下一次 Tab 仍用首次 Tab 的 `complete_origin`（`/skills`）重算候选，把新键入整行覆盖。
- 修：`cli/vt_session.blood` 新增 `rotation_after_bytes(idx, origin, typed)`（typed = 本批有非 Tab 的新键入）；`bare_drive`/`suggest_drive` 在 feed 之后、处理编辑之前按字节批次收口 `complete_idx`/`complete_origin`；同批含 `.Complete` 或空批不收口。纯 `input_step`/`input_advance` 语义不变。
- 测试：`cli/vt_input_tests.blood` 纯函数 1 条；`scripts/tui_lab.py` 新场景 `skills-tab`（lab home 造 `~/.claude/skills/conductor`；`/sk<Tab>` → `/skills`，键入 `con` → `/skills con`，Tab → `/skills conductor`）+ 录 tape `fixtures/tui_lab/skills-tab.tape`。red：纯函数未定义、skills-tab `FAIL: screen does not contain '/skills conductor'`；green 后 913/913，门禁全过（lint 41w+35a=76，tui-golden 3/3，tui-lab 8，audit 33/33）。

## T-167（2026-12-31）resume 预填/重绘丢回合留白

- 现象：`--resume` / `/resume` 恢复会话后，user 与 assistant 的消息之间没有空行，整段历史挤在一起；实时对话里每回合本来都有留白。
- 根因：实时路径显式发空行（`cli/vt_session.blood:875` 在 `user_line` 前 `vt.Line { text: "\n" }`；`cli/vt_render.blood` `emit_md_lines_to` 在本回合首个 assistant 渲染行前先发一行空行 T-125），而 resume 走纯函数 `vt.prefill_recent_lines`，摘要行 / user 行 / assistant 行都是紧挨着 `out.push`，没有任何留白。
- 修：`vt/main.blood` 新增 `prefill_blank()`（`Line { text: "\n", err: false }`）；`prefill_recent_lines` 在摘要行、user 行、assistant 块（仅当 `assistant_lines_cols` 非空）之前各推一行空行。`prefill_lines`/`prefill_lines_cols`/`startup_lines`/`vt_resume.resume_into`（`/resume` 重绘）都经同一条路径，一并生效。折行层对纯 `"\n"` 行本来就不加 gutter/竖条（`vt/wrap.blood` 空行特判）。
- 测试：新增 `vt t167: prefill blank-line rhythm matches live turns across full/recent/startup`（全量 8 行空行/消息交替、截断 7 行 hint 后同节奏、startup 10 行）；改 12 条既有 prefill 断言的行数/下标（`vt/main_tests.blood` 10 条 + `cli/vt_tests.blood` 2 条）。全量 913 → 914 绿；门禁：check ok、lint 41w+35a=76（不变）、`make build` ok、tui-golden 3/3、tui-lab 8 场景 EXIT=0、audit 33/33。另用真 PTY `--resume` 两个会话（`18f5fa043d96bfa0`、`18f5a4d561a2b680`）复核：消息块前出现空行。

## T-168（2026-12-31）blood 0.0.28 → 0.0.30 迁移

- 任务：工具链升到 0.0.30；按 changelog（v0.0.29 + v0.0.30）核查项目代码需要变更的点。本机 asdf 已装 0.0.30（`blood 0.0.30 (#76630ce8, store vintage #0a10e4f8)`）。
- 0.0.30：补丁版，api-diff 0 removed / 0 changed / 0 added。breaking 只有 4 条：非 Windows AArch64 要求 Clang 18+ / Apple Clang 17+（本机 Apple clang 21.0.0，OK）；lent 局部变量在 inline slot borrow 活着时重绑被拒（含同调用兄弟实参），返回/存储来自 lent 的 `view buf<T>` 报 `view_escapes`（编译检查，check 通过）；pkg/grammar 累计上限；`OLDEST_CHECKOUT_PIN` 0.0.29 → 0.0.30。
- 0.0.29 与我们相关的 breaking：`http.Tls` connect/connect_start 改收 move `std.os.Fd` 并返 `Result`；`std.os.from_raw` 需 `needs { std.os.Libc }`；`std.sys.Poller` move-only；`std.ffi.CStr` scope-bound（不再是 `std.Storable`）；`crypto.awslc` 的 Dep/Grant 需 `caps: [.Random]`（本仓无 crypto.awslc 依赖）；`tls.Tls.open_client` 增 `groups:` 参数；`~impl:` 前缀测试名保留（本仓无）；`@sealed` 保留、`pub impl`/`priv impl` 被拒（本仓无）；`ui`/`tui` API 折叠（未用被删 API）；`http.FetchError.UnsupportedAddress` 移除（未用）；store 版本齐升：`CACHE_FORMAT` 47→52、`FORM_VERSION` 5→7、`CATALOG_VERSION` 10→11、std-store manifest 6→7、`CLOSE_CACHE_VERSION` 13→16、`hot_state_abi` v14→v15、`hot_box_tag` v2→v3。
- 升级步骤：`BLOOD_TOOLCHAIN=local blood pkg update`（13 依赖 `c3b7430d145e` → `c28f09053cb2`）；`BLOOD_TOOLCHAIN=local blood rewrite --to 0.0.30 --from 0.0.28 --apply --allow-dirty`（自动改 1 文件：`workspace.blood` 的 `toolchain: "0.0.28"` → `"0.0.30"`；另有 63 条 note）；`blood load .`；check/lint/test/build。
- 63 条 note 逐类核实（0 处源码需改）：`http.Tls` 45 条都是 `needs { …, http.Tls, … }` 声明处（只提供 `http.tls.Live` 层，不直接调 connect/connect_start）；`std.os.from_raw` 12 条（`cli/engine.blood` 的 `run_turn` needs 已含 `std.os.Libc`；`lua/lua_tests.blood`、`lua/fuzz_tests.blood` 的 provide 已含 `std.os.Libc`）；`std.sys.Poller` 6 条（`cli/turn_input_tests.blood` 的 `GuidancePoll` layer 签名，未 clone/to_owned）；`CStr` 6 条（`lua/lua.blood`、`lua/host.blood` 的 extern 参数声明）——`blood check` ok，未改任何 .blood 源码。
- 结果：`blood check` ok；`blood test` 914/914；`blood lint` 41 warning + 19 advice = 60（原 76）；`make build` ok；`make tui-golden` 3/3；`make tui-lab` 8 场景；`make audit` 33/33。
- 改动文件：`blood-code/workspace.blood`（toolchain）、`blood-code/package.lock`（13 依赖 commit）、`README.md`/`README.zh-CN.md`/`PLAN.md`（版本号与笔记）、`PLAN-archive.md`（本条）。

## T-169（2026-12-31）resume 后 /copy 失效

- 现象：会话 `/resume`（或 `--resume` / `--continue` 启动）后 `/copy` 报 `No assistant reply to copy.`。
- 根因：`VtContext.last_reply` 只在实时回合完成时写入（`vt_session.blood` `ctx.last_reply = out.final_text`）；`resume_into` 把它清成 `""`，`vt_session` 启动 resume 时默认也是 `""`。`/copy` 只看这个内存字段。
- 修复：`cli/vt_render.blood` 新增纯函数 `last_assistant_reply(msgs: [gateway.ChatMessage]) -> str`——倒序取末条 role=assistant 且 content 非空的回复（工具轮 `content` 为空的帧跳过）。`vt_resume.resume_into` 与 `vt_session.vt_run` 构造 `VtContext` 时从恢复历史填 `last_reply`（`--resume`/`--continue` 与 `/resume` 都覆盖；fresh / `/reset` / `/new` 仍为空）。
- 测试（914→917）：`last_assistant_reply` 纯函数（空、末条、跳过空内容 assistant 与 tool 尾帧）；`/resume 1` 后 `last_reply == 目标会话末条回复` 并 `/copy` 写出该内容（原 t49n 断言 `last_reply == ""` 改为 `== "旧答复甲"`）；`--resume` 启动（cooked，SimDisk）喂 `/copy` 写出恢复的回复。
- 门禁：`blood check` ok；`blood test` 917/917；`blood lint` 41 warning + 19 advice（未增）；`make build` ok；`make tui-golden` 3/3；`make tui-lab` 8；`make audit` 33/33。真 PTY 用真实会话 `18f5a4d561a2b680` 验证 `/copy` 输出 `Copied to …`。
- 改动文件：`blood-code/cli/vt_render.blood`、`cli/vt_resume.blood`、`cli/vt_session.blood`、`cli/vt_slash.blood`、`cli/vt.blood`（注释）、`cli/vt_tests.blood`（+3 测试）。
