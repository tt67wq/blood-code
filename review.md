pass sha=650319e50fa8e3cc08fd4a08c57bfb7c8d0455b2 exit=0

# T-2-review — 评审 CLI 入口（blood-code-fx2 @ 650319e）

评审人：blood-code-fx2（review 角色）；契约：.agents/tasks/T-2/task.md。
说明：`main..650319e` 的 diff 含 PLAN.md / fixtures 变化，经核实全部来自 main 先行推进
（dedb08a..5dbbed4），非被审分支改动；真实评审基线为 merge-base 6a92125（= manifest base_sha）。

## 逐项结论

1. **越界 — 通过。** `git diff 6a92125..650319e --name-only` 仅 fx/cli/*（6 个文件）+ fx/workspace.blood。
   workspace 改动逐行核对：members 数组仅追加 "cli"，toolchain/grants 未动。config/、session/、gateway/、lua/、PLAN.md 零改动。
2. **契约符合 — 通过。**
   - `user_message`：argv 空或 trim 后为空 → `fail NoMessage {}`；取 args[0]（Blood 语义 argv[0]=首个用户参数）。
   - 路径 `${home}/.blood-code/sessions/v2/${id}`，id 为 wall_ns 十六进制（M1 允许无随机性）。
   - `record_turn` / `open_log`：session_created + user + assistant 共 3 帧，`session.replay` 校验 crc 后按序回放，turn=1。
3. **gateway 注释块 — 通过。** 注释中 ChatMessage{role,content}、Reply{text,events,done}、
   chat(base_url,model,messages,on_delta) 签名与契约逐字一致。T-1 未合入（本地 gateway 仍是 greet 存根，
   直接引用会令 workspace load 失败），按契约"chat 调用路径留给集成验收"注释掉是正确处理。
4. **测试质量 / TDD — 通过。**
   - 红 commit 71f9a4c：临时 worktree 实跑 `blood test cli` → `executed=4 passed=0 failed=4 refused=0`（真红）。
   - 绿 commit 650319e：验收命令 `blood test | tail -1 | grep -E 'passed=[0-9]+ failed=0'` →
     `passed=13 failed=0`，exit=0。`blood check` ok；`blood lint cli` exit 0。
   - 5 个新测试（契约要求 ≥2）全部真断言：错误类型匹配、精确路径、帧数/kind/item_type/text/turn、hex 字符集、中文文本回放。
5. **Blood 惯用法 — 通过（有建议项，见下）。** `@derive(Copy)` 错误结构、`needs`/`fails` 位置、
   `${...}` 插值、provide 五件套（std.sys.Host）、SimDisk/SimFs/SimClock 测试盘均符合 0.0.23 规范。

## 发现（分级）

严重：无。

建议（不阻塞合并）：
- B1 `main` 里 `Env.var_non_empty("HOME") ?? ""`：HOME 缺失时 config.load 已先 fail BadSettings，实际到不了空串路径，但 `?? ""` 兜底掩盖语义，建议改为显式报错。
- B2 `open_log(home, id, home)`：session_created 的 workspace 字段暂用 $HOME 占位，M2 接 cwd 时应替换。
- B3 注释掉的 `ask` 中 on_delta 闭包捕获 nothing 但内部 `write_out ... catch { _ => () }` 吞 IO 错误——集成时建议至少 eprintln 一次失败原因。
- B4 `record_turn` 5 个连续 str 参数（lint swappable_str_params 已提示），M2 建议收敛为 struct。
- B5 `record_turn` 目前仅测试可达（lint unwired_export）；T-1 合入、`ask` 启用后应让 main 路径复用它，或删除。
- B6 T-1 合入后必须启用注释块并补集成验收（流式打印 + reply.text 落盘 + reply.done 检查），当前 main 落盘 assistant 为空串是已知临时态。

## 证据

- 红：`listed=0 picked=4 executed=4 passed=0 failed=4 skipped=0 refused=0`（71f9a4c，临时 detached worktree，已清理）
- 绿/验收：`ok listed=0 picked=13 executed=9 passed=13 failed=0 skipped=0 refused=0 cached=4`，grep exit=0（650319e）
- `blood check` → ok；`blood lint cli` → exit 0（仅 advice/warning）
- jev precheck T-2 → PRECHECK_OK
