# blood-code

[English](README.md) | **中文**

用 [Blood](https://github.com/anomalyco/blood) 语言编写的个人 coding agent CLI，设计上借鉴了 fx（Zig 版 coding agent）。交互是 VT 纯终端形态（非全屏 TUI）。


[![演示](assets/demo.gif)](assets/demo.gif)

## 特性

- **codemode**：唯一模型工具。Lua 沙箱（vendor Lua FFI）内通过 `tools.*` 桥调用 7 个内置工具：`read_file`（可选 `offset`/`limit` 按行读，带 `next_offset` 续读）、`write_file`、`edit_file`、`glob_files`、`grep_files`、`run_command`、`web_fetch`；协议层只有一种 tool_call。
- **SSE 流式网关**：OpenAI chat completions 协议（`pkg/http` + `http.tls`），增量流式输出。
- **会话 v2 JSONL**：每帧 crc32c 封帧，落盘于 `~/.blood-code/sessions/v2/<id>/`；`--resume` / `--list`（`--list` 显示 ID、workspace、时间、首条用户消息）；退出时打印 `Continue session with: blood-code --resume <id>`。
- **上下文压缩**：按 settings 预算自动压缩（摘要顶替旧消息），`/compact` 可手动触发。
- **skills**：`/skills` 列出并启用；从 `~/.claude/skills`、`~/.agents/skills` 与工作区 `.claude/skills`、`.agents/skills` 四根发现。
- **图片**：Cmd+V / `/paste` 粘贴剪贴板图片（macOS），`/image <path>` 按路径挂图；提交文本里的图片路径自动提升为附件（`[image #N]`），resume 时还原。
- **输入**：多行编辑（Ctrl+J / Shift+Enter）、`/editor` 调 `$EDITOR`、Tab 补全、Up/Down 历史、`/rename` 改标题（Rex 环境下同步改终端 tab）。
- **输入建议**：可选 `prompt_suggestions.model`；回合正常结束且输入栏为空时，在输入栏内以暗色 ghost 显示建议。Tab 接受填入输入栏（不自动提交）；键入即隐藏，清空恢复。
- **渲染**：流式 Markdown——标题分级、列表、引用、box 表格（CJK 列宽）、围栏代码卡片（语法高亮）、OSC 8 超链接；codemode 调用左竖线卡片。
- **外观**：256 色主题 dark / light / plain；`NO_COLOR`、`BLOOD_CODE_THEME`、`COLORFGBG` 与 OSC 11 终端底色探测自动选档。
- **用户消息定位**：每条用户消息（含折行续行与 resume 回放）行首带青色色条 `▌` 与反色 `you #N` 徽标（编号跨 resume 延续）；同时发出 OSC 133 A/B 标记，供 Rex/Ghostty 的 prompt 跳转使用。
- **thinking**：思考增量折叠暗显（不落盘），等待时 braille spinner + 计时。

## 环境与构建

工具链 blood **0.0.28**（`blood-code/workspace.blood` 锁定）。

```sh
make build    # 构建 CLI 二进制 -> bin/blood-code（不入库）
make test     # blood test 全量测试
make check    # blood check 类型/能力检查
make lint     # blood lint
```

> TLS 后端 `tls.awslc` 链接的是预编译原生包，首次构建会联网下载。离线构建/测试前先在联网环境跑一次 `blood pkg fetch`（同时缓存包检出与原生包），之后用暖缓存 `BLOOD_OFFLINE=1 make build` 即可。

不装二进制也可直接跑：`make tui`（VT 交互）、`make run MSG="一句话"`（单轮）、`make resume ID=<id> MSG="一句话"`、`make list`。

## 配置

配置根 `~/.blood-code/`，settings 读取 `~/.blood-code/settings.json`（解析逻辑见 `blood-code/config/main.blood`）。

| 字段 | 说明 |
|---|---|
| `provider` | 当前 provider 名 |
| `models.<provider>` | 该 provider 使用的模型名 |
| `effort` | 顶层；未给 `--effort` 时的默认推理力度（须在 reasoning_efforts 映射内，未映射忽略） |
| `providers.<provider>.base_url` | 网关地址（请求发往 `<base_url>/chat/completions`） |
| `providers.<provider>.auth` | 网关鉴权配置 |
| `providers.<provider>.model_metadata.<model>.context_window` | 模型上下文窗口，用于压缩预算与状态行 |
| `providers.<provider>.model_metadata.<model>.reasoning_efforts` | `/effort` / `--effort` 的 level → wire 映射 |
| `auto_compact_tokens` | 顶层；压缩 token 阈值（≥ 50000 才生效） |
| `auto_compact_percent` | 顶层；按窗口百分比压缩（有效区间 10–80） |
| `prompt_suggestions.model` | 顶层；输入栏 ghost 建议使用的模型（未设或空 = 关闭） |

环境变量：

| 变量 | 作用 |
|---|---|
| `NO_COLOR` | 非空 → plain 主题（无样式） |
| `BLOOD_CODE_THEME` | `light` / `dark` 显式选档（优先于 COLORFGBG / OSC 11 探测） |
| `BLOOD_CODE_COMPACT_BUDGET` | 覆盖压缩预算（token 数，测试注入口） |
| `BLOOD_CODE_MAX_ROUNDS` | 单回合模型↔沙箱轮数上限（默认 0 = 不限） |
| `EDITOR` | `/editor` 使用的编辑器（回退 `vi`） |

## 用法

```sh
blood-code                          # VT 交互（无参即进；需要真终端）
blood-code --resume <id>            # 续会话进 VT 交互（预填历史）
blood-code --resume <id> "一句话"    # 续会话单轮（stdout 流式输出）
blood-code "一句话"                  # 新会话单轮
blood-code --list                   # 最近 20 条会话列表（ID、workspace、时间、首条消息）
blood-code --slim <id>              # 将压缩后续聊所需的首问、摘要和尾段复制为新会话，保留原会话
blood-code --effort <level> ...     # 对话模式可加；level 须在模型 reasoning_efforts 映射内
blood-code --model <name> ...      # 覆盖本次运行的模型（不写回 settings）
```

会话存储：`~/.blood-code/sessions/v2/<id>/log.jsonl`。

## 交互与快捷键

提示符 `❯`。

| 按键 | 行为 |
|---|---|
| Enter | 发送（slash 命令仅单行生效） |
| Ctrl+J / Shift+Enter | 光标处插换行（多行输入） |
| Tab | 先接受可见的输入建议；否则补全 slash 命令名 / `/skills` 参数（连续 Tab 轮换候选） |
| Up / Down | 输入历史回填（raw 路径） |
| ESC | 空闲清输入；回合中打断本回合 |
| Ctrl+C | 回合中打断本回合；空闲退出 |
| Ctrl+D | 退出（EOF；残行先提交） |
| Cmd+V | 粘贴剪贴板图片挂到待发列表（macOS，kitty 键盘协议终端） |
| `q` | 空闲时输入 q 退出 |

回合中 ESC / Ctrl+C 只中断当前回合、回到提示符继续，不退出进程。

在 raw 模式下，模型回复或执行工具时仍能编辑草稿。按 Enter 将文字排队，工具结果收齐后，按顺序加入本回合的下一次模型请求。如果本回合提前结束或被中断，尚未消费的内容会放回草稿上方，不会自动开启新回合。

## Slash 命令

| 命令 | 说明 |
|---|---|
| `/help` | 列出可用命令 |
| `/clear` | 清屏 |
| `/new` | 新建会话 |
| `/reset` | 清空当前会话上下文（messages 只留 system；日志不删） |
| `/resume [number\|id]` | 列当前路径的会话编号列表，输编号/id 进程内切换；带参直切。切换后重绘目标会话最近 20 条可见消息 |
| `/status`、`/status --source [关键词]` | 显示运行配置、会话 ID、上下文占用与分项；`--source [关键词]` 只读查看当前摘要覆盖的最近 8 条原文片段（可按关键词精确匹配，区分大小写；不会发给模型或回填对话）。（`/context` 仍可用，作为隐藏别名。） |
| `/effort [level]` | 查看/切换当前模型的推理力度 |
| `/skills [name]` | 列出 skills；带名启用注入 |
| `/copy` | 把最后一条 assistant 回复写到临时 `.md` 文件，并把文件路径复制到系统剪贴板（pbcopy/xclip） |
| `/paste` | 取剪贴板图片挂到下条消息 |
| `/image <path>`（别名 `/img`） | 按路径挂图到下条消息 |
| `/compact` | 立即压缩上下文 |
| `/rename <title>` | 设会话标题（Rex 环境下改当前 tab 名与终端标题） |
| `/editor` | 打开 `$EDITOR` 编辑多行输入（读回填入输入栏，不自动提交） |
| `/quit`（别名 `/exit`） | 退出 |

## 仓库结构

```
blood-code/
  README.md  README.zh-CN.md  PLAN.md  PLAN-archive.md  Makefile  fixtures/  assets/(demo.gif)  bin/(gitignore)
  blood-code/            # Blood workspace（workspace.blood 锁 toolchain + grants）
    cli/                 # 入口 main / 引擎 engine / VT 交互 vt / resume / prompt / slash / skills
    config/              # settings 读取
    gateway/             # SSE chat completions 网关客户端
    session/             # v2 JSONL 会话日志（crc32c 封帧 / replay）
    compactor/           # 上下文压缩预算与计划
    bridge/              # codemode 沙箱内 tools.* 桥（7 工具）
    lua/                 # vendor Lua FFI 宿主
    vt/                  # VT 纯终端面（行编辑器 / Markdown 渲染 / 主题 / 状态上报）
    spike_http/ spike_tui/  # M0 探路存档
```

`fixtures/` 是行为夹具（SSE 报文样本、tool-turn 请求/回复等），测试对照用。

## 已知限制与红线

- **个人自用**：无 permissions 门，模型可直跑任意命令（full access），风险自负。
- **TLS unaudited**：HTTPS 走 `pkg/http.tls`，Blood 的 crypto/TLS 未经审计，不用于生产。
- **不做 MCP、不做 QuickJS**：codemode 只保留 Lua；无权限询问工具，澄清用回复文本。
- **不读旧会话**：resume 只读自家 v2 JSONL 格式。
- **Blood pre-alpha**：1.0 前不保语言/工具链兼容；升级单独排期。
