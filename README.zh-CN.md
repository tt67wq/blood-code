# blood-code

[English](README.md) | **中文**

用 [Blood](https://github.com/anomalyco/blood) 写的个人 coding agent CLI，纯终端 VT 交互（不是全屏 TUI）。

[![演示](assets/demo.gif)](assets/demo.gif)

## 核心特点

- **只有一个工具：`codemode`** —— 模型永远只调用一个 Lua 沙箱；沙箱里 `tools.*` 桥接出 `read_file`、`write_file`、`edit_file`、`glob_files`、`grep_files`、`run_command`、`web_fetch` 七个工具。协议层只有一种 tool_call。
- **纯终端里的流式 Markdown** —— 标题、列表、引用、CJK 列宽的 box 表格、带语法高亮的代码卡片、OSC 8 链接；工具调用是左竖线卡片，thinking 暗显；每条用户消息带 `you #N` 定位条，resume 后编号延续。
- **可续的会话** —— 每帧 crc32c 封帧落 `~/.blood-code/sessions/v2/<id>/`；`--resume` / `/resume` 把历史、图片、编号都恢复回来。
- **自动压缩上下文** —— 按预算自动摘要旧消息，`/compact` 手动触发。
- **skills 与图片** —— `/skills` 从 `~/.claude/skills`、`~/.agents/skills` 与工作区 `.claude/skills`、`.agents/skills` 发现；Cmd+V / `/paste` / `/image` 挂图。
- **跟终端配色走** —— dark / light / plain 自动选档（`NO_COLOR`、`BLOOD_CODE_THEME`、`COLORFGBG`、OSC 11 探测）。

## 快速开始

工具链 blood **0.0.30**（`blood-code/workspace.blood` 锁定）。

```sh
make build                     # 构建 bin/blood-code
bin/blood-code                 # 交互模式（需真终端）
bin/blood-code "一句话"         # 单轮
bin/blood-code --resume <id>   # 续会话进入交互
bin/blood-code --list          # 最近会话
```

首次构建会下载 `tls.awslc` 预编译原生包；要在离线环境构建或测试，先联网跑一次 `blood pkg fetch`。

## 配置

`~/.blood-code/settings.json`：

```json
{
  "provider": "myprovider",
  "providers": { "myprovider": { "base_url": "http://127.0.0.1:8080/v1" } },
  "models": { "myprovider": "gpt-5-codex" },
  "auto_compact_percent": 60
}
```

可选：`context_window` 等模型元数据、`reasoning_efforts` 力度映射、`prompt_suggestions.model` 输入栏建议模型。字段细节见 `blood-code/config/main.blood`。

## 常用命令

| 命令 | 作用 |
|---|---|
| `/help` | 列出全部命令 |
| `/resume [序号\|id]` | 切会话 |
| `/compact` | 立刻压缩上下文 |
| `/status` | 看配置、会话 ID、上下文占用 |
| `/skills [name]` | 列 / 启用 skill |
| `/copy` | 把最后一条回复写成临时 `.md`，复制其路径 |
| `/editor` | 用 `$EDITOR` 写多行输入 |
| `/quit` | 退出 |

快捷键：Enter 发送 · Ctrl+J 换行 · Tab 补全 / 接受建议 · ESC / Ctrl+C 打断本回合 · Ctrl+D 退出。

## 限制

- **个人自用**：没有权限校验，模型可直跑任意命令，风险自负。
- **TLS 未经审计**：HTTPS 走 `pkg/http.tls`，不用于生产。
- **只用 Lua**：不做 MCP、不做 QuickJS、没有权限询问工具。
- **只读自家会话**：resume 只读 v2 JSONL，不读 fx 旧会话。
- **Blood pre-alpha**：1.0 前不保证语言 / 工具链兼容。
