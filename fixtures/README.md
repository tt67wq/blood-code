# 行为夹具

M0 spike 2 期间录制。sse_chat_completion.txt 是本地 magpie 网关真实回复的
SSE 结构样本（内容按 spike 实测重写，事件骨架与线上一致：role 增量 →
content 增量 → finish_reason → [DONE]）。完整原始报文抓录在 M1 接网关时补。

## tool-turn fixtures (M2, 2026-12-26)
- tool_turn_request.json / tool_turn_sse.txt: round 1, model emits codemode tool_call (arguments streamed in 3 chunks)
- tool_turn_request_round2.json / tool_turn_sse_round2.txt: round 2, tool result fed back, model emits final text
- captured live from local magpie gateway, protocol openai-chat-completions
