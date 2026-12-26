pass sha=04f18ffc9445c10e3c819d7d856b5d2962368fd7 exit=0

# T-1-review — gateway SSE 客户端评审

评审者独立复核（非实现者视角重跑验证）。被审对象：`git diff 6a92125..04f18ff` 中 `fx/gateway/` 的改动
（`main..04f18ff` 全量 diff 另含 PLAN.md / fixtures/session，属 main 分叉后的共享前序提交
7fd1bd0/80de90e/9077002/6a92125，不在 T-1 两个提交内，不计越界）。

## 逐项结论

1. **越界**：T-1 两个提交（7861f2c 红、04f18ff 绿）只动 `fx/gateway/gateway_tests.blood`、`fx/gateway/main.blood`。未碰 workspace.blood、config/、session/、lua/、PLAN.md。✅
2. **接口契约**：`ChatMessage { role, content }`、`Reply { text, events, done }`、
   `chat(base_url, model, messages, on_delta: |str| -> ()) -> Reply` 的 needs 集与契约逐字一致；
   `delta_text(data) -> str` 纯函数、无 needs。fails 契约留白（`fails { ... }`），实现取
   `{ http.ClientError, std.sys.IoError, std.Malformed }`，合理。新增 `pub request_body` 为超集，不破坏接线。✅
3. **SSE 语义**：对照 `fixtures/gateway/sse_chat_completion.txt`（role-only → "spike2 ok" → finish_reason 空 delta → [DONE]）：
   夹具回放测试 events==4、text=="spike2 ok"、done==true 与夹具逐事件吻合；
   `chat` 聚合逻辑与测试回放同构（`next_sse` → `[DONE]` 判定先于 delta 解析 → 非空才 push+回调）。
   on_delta 仅对非空文本增量触发（role-only/finish 块不打扰 CLI），符合"每个文本增量调一次"。✅
4. **错误处理**：断流无 [DONE] → `Reply.done=false` 显式上报（spike 的 fail 改为结构化字段，契约允许，main 演示了 `!done → exit 1`）；
   传输层错误经 `?` 上抛不吞。非 200 与非法 JSON 见下方建议项。⚠️ 可接受（M1）
5. **测试质量**：红 commit 7861f2c 只含测试（实现仍是 greet 桩，实测 `unbound_name: gateway.delta_text` 拒绝加载，真红）；
   绿 commit 04f18ff 实现+修测试。3 个新测试全部夹具/数据驱动，断言具体值（events==4、text=="spike2 ok"、
   JSON 转义往返 `say "hi"\nnow`），无空转断言。夹具经真实 Host FS 读取（`$HOME/worktrees/blood-code-fx1/...`），
   无网络、确定性；本机重跑验收：`blood test | tail -1 | grep 'passed=[0-9]+ failed=0'` →
   `ok listed=0 picked=10 executed=7 passed=10 failed=0 skipped=0 refused=0 cached=3`，exit 0。✅
6. **StreamConfig**：`{ allow_http: true, allow_private_ips: true }` 与契约逐字一致（本地明文网关），
   其余字段走默认（max_body_bytes=None 适合 SSE 长流）。✅

真网络复核：`blood run gateway.main` → `assistant: gateway ok` / `gateway: 6 SSE events, [DONE]=true`，exit 0。

## 严重

无。

## 建议（不阻塞，M2 前处理为宜）

1. **非 200 静默空回复**（建议优先级最高）：`HttpStream.open` 对非 2xx/3xx 不报错（dep 源码
   stream_client.blood:95 注释明示），`chat` 未查 `s.is_ok()`/`s.status()`。实测本地网关坏 model
   返回 404 + JSON `{"error":...}`（非 SSE）：该错误体被当 SSE 解析后吞掉，`chat` 返回
   `Reply { text:"", events:0, done:false }`，调用方看不到任何错误原因。done=false 使其不算完全静默，
   但建议开流后 `if !s.is_ok() { fail ... }`（参照 spike 的 ClientError.Request 构造），把 status/错误体带进 fails。
2. **delta_text 吞非法 JSON**：`catch { _ => "" }` 为契约明示语义（"" 表示无增量），可接受；
   但 OpenAI 兼容网关的流中错误事件 `{"error":{...}}` 也会归为 ""，与上一条叠加会掩盖服务端错误。
   M2 建议区分「无增量」与「error 事件」。
3. **夹具路径耦合 worktree 名**：测试硬编码 `$HOME/worktrees/blood-code-fx1/fixtures/gateway/`，
   分支合并回 main 或在别的 checkout 跑会 ENOENT。建议改为相对 workspace 定位或将夹具纳入包内 test 数据。
4. **main() 的 on_delta 闭包 `write_out(d) ?? ()`**：流式打印失败被吞（演示入口可容忍）；CLI 接线时不应照抄。
5. **lint 残留 advice**：`chat` 的 `std.sys.Stdio` needs / `std.sys.IoError` fails 未用——契约签名如此，保留正确；
   建议在 blood-lint.json 允许这两条而非改签名。

## 验证记录

- `git show 7861f2c:fx/gateway/main.blood`：仍为 greet 桩（红态确凿）
- `blood test`（fx/，被审 SHA 检出）：passed=10 failed=0，验收命令 exit 0
- `blood run gateway.main`：真网络一轮成功，[DONE]=true，exit 0
- 本地网关坏 model 探测：HTTP 404 + JSON error（支撑建议 1）
