# Phase I 本机验证 · 2026-11-30

macOS 14.3.1 arm64，Chrome 158.0.8127.88，Python 3.9.6。在项目 .venv 安装了 yt-dlp 2025.10.14、youtube-transcript-api 1.2.5、Playwright 1.60.0。复用本机 Chrome。另测了 ChatGPT 附带的 Node Playwright。以下是小样本的单次墙钟耗时，每项命令各算一次 CLI 调用，含启动开销，不能外推成功率。

| 场景 | 字幕与画面证据 | 时间与结果 |
|---|---|---|
| [MDN 花朵视频](https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4)，本地 HTTP 提供真实 MP4，加两条人工测试用 VTT | 原生字幕 1/1 成功。在 2 秒查询只返回 0–1 秒的测试行；3–4 秒行被排除。Canvas 960×540 和视频矩形 320×180 均人工查看，中心同为红色花苞 | 有界面 Chrome 的另一标签在前，系统前台应用为 ChatGPT。state 467 ms，读数 2.000 秒，与设定位置相差 0；两种截图均在暂停的 2.000 秒，256/347 ms。fetch 537 ms，context 34 ms。后台恢复 818 ms，随后 state 317 ms 读到 2.840 秒，pause 259 ms 读到 3.234 秒。播放倍速 1.5 |
| 同一通用视频，移除字幕轨 | 原生字幕 0/1，返回 No loaded native caption cues；花朵截图 Vision OCR 返回空数组 | 一次 native-only 调用。没有语音转录结果 |
| [B 站 TED 双语 CC 合集 P1](https://www.bilibili.com/video/BV15E411p7Da/) | 匿名播放器有画面且无已加载原生轨；匿名字幕 API 空列表，yt-dlp 仅列弹幕，并提示字幕需要登录。字幕 0/1。Canvas 图像可读，2.483 秒为 TED-Ed 片头。OCR 1.30 秒识别到 LESSONSWORTHSHARING，并将徽标误识别为 TaDEd | 独立 Chrome 六次 CLI 调用。state 485 ms，总时长 312 秒；pause 2067 ms；Canvas 705 ms；裁剪 635 ms，稳定性检查失败，丢弃结果；原生字幕 476 ms；play 733 ms。另测 API 346 ms，yt-dlp 列表 1425 ms |
| [B 站官方 MV](https://www.bilibili.com/video/BV1GJ411x7h7/) | 匿名浏览器成功加载，播放器 213 秒，无原生轨。匿名 API 按 CID 查到空字幕，0/1 | 页面与播放器就绪共 2.42 秒；平台适配器 588 ms |
| [YouTube Stanford 演讲](https://www.youtube.com/watch?v=UF8uR6Z6KLc) | 本机匿名 Chrome 连接被关闭。字幕 0/1，播放、截图均无法验证。youtube-transcript-api 报 TLS EOF，yt-dlp 也在取页面时失败 | 浏览器 10.07 秒；API 5.86 秒；yt-dlp 列表模式 41.36 秒（该探针含提取器默认重试）。据此在发行脚本中限制 yt-dlp 提取重试及 socket 超时 |
| 日常 Chrome / AppleScript | 用户启用 Apple Events JavaScript 后复测通过。回环 HTTP 样片可读取标题、URL、5.055 秒时长和 1.5 倍速。切到空白标签后，按完整 URL 仍可读取和控制后台视频。0 秒的 Canvas 花苞帧通过目视检查。另一次 file:// 样片因 Canvas 安全策略而无法导出 | 5 次调用。前台 state 651 ms，后台 state 243 ms，frame 218 ms，play 468 ms，pause 173 ms。播放读数从 0.118 秒增至暂停时的 0.377 秒 |
| macOS 窗口捕获 / 本地 ASR | 窗口捕获可能包含浏览器周围内容，当前使用视频矩形截图。FFmpeg 与 MLX Whisper 未安装 | 未测试录屏、录音、模型下载或视频上传 |

播放进度精度的独立基准只有受控的静止时间点。运行中读数验证了位置递增，尚未用外部时钟测量绝对误差。素材中的 VTT 专用于检索验证；它不能证明商业平台原生字幕或语音识别成功。裁剪返回前后的播放器时间，播放期间只能把它解释成时间范围。

## 复现

从 Skill 目录运行 `python3 -m unittest discover -s tests -v`。浏览器回归依赖项目虚拟环境、系统 Chrome 和 Node，测试在本地回环 HTTP 服务提供媒体，结束时关闭测试浏览器。通过 TEST_AGENT_APP 可选测窗口焦点。运行公共样本会访问对应平台。

```sh
mkdir -p .validation
curl -fL https://interactive-examples.mdn.mozilla.net/media/cc0-videos/flower.mp4 -o .validation/flower.mp4
source .venv/bin/activate
export MEDIA_COMPANION_PLAYWRIGHT="$(python -c 'import pathlib, playwright; print(pathlib.Path(playwright.__file__).parent/"driver/package")')"
node tests/browser.cjs
```

## 全局安装验收

2026-11-30。两个用户级软链接分别位于 `~/.claude/skills/media-companion` 和 `~/.agents/skills/media-companion`，共同指向项目中的 `media-companion`。安装前检查过同名入口。YAML 元数据已解析，新启动器通过链接找到同一个虚拟环境，默认共用 `~/.cache/media-companion`。

| 宿主 | 本机验证 |
|---|---|
| Claude Code CLI 2.1.332 | 从 /tmp 提问「陪我看视频，现在播放的视频在讲什么？」实际调用 Skill 工具并加载 media-companion，返回 scripts/run。 |
| Codex CLI | 从 /tmp 启动 codex exec，用自然语言触发并从用户级路径读取 SKILL.md。另用 app-server 的 skills/list 确认该项为启用的 user Skill。 |
| Claude Desktop 本地 Code | 官方文档确认本地 Code 读取相同用户级目录，可从斜杠菜单调用。桌面控制服务启动失败，本轮未在桌面界面独立确认发现。 |
| Codex App 本地会话 | 当前桌面会话从项目外执行了两个安装入口并完成实际视频测试。新会话中的 Skill 菜单与自动触发仍待桌面界面复核。 |

原标签已关闭。用日常 Chrome 的临时窗口重开此前测试的 [TUN 视频](https://www.youtube.com/watch?v=uWM2eDiOYO8)，从 /tmp 交替调用两个软链接下的启动器。状态读取返回 1.860 秒、总长 424.901 秒和 1 倍速。现有人工简体中文缓存共 207 条，结束于 424.866 秒；查询 20.561 秒时返回 10 条，结束时间均在查询上限内。第 2.834 秒的 Canvas 截图经过目视确认。恢复播放后进度推进，最终在 3.476 秒暂停。随后关闭测试窗口。CLI 自然语言测试验证了所测句子的路由，其他问法由 description 提供匹配线索。

### Claude Desktop 普通 Chat

可在 Customize → Skills 上传独立 ZIP，并按账户设置启用代码执行。上传后的脚本在 Claude 的代码执行沙盒中运行，沙盒无法访问这台 Mac 的 Chrome、Apple Events 或本地字幕缓存。用户主动提供的字幕文件可在同一个沙盒中导入并按时间查询。[上传规范](https://support.claude.com/en/articles/12512198-how-to-create-custom-skills) · [Claude 代码执行](https://support.claude.com/en/articles/12111783-create-and-edit-files-with-claude)

最小本地桥接候选是独立 Claude Desktop 扩展（MCPB），在本机用 stdio 启动短生命周期工具进程，复用 scripts/run。仅暴露读取状态、按 URL 和时间检索字幕、单次截图、暂停与继续，参数逐项校验。截图可作为 MCP 图像结果返回，且当前项目的媒体授权要求仍适用。官方区分独立 Desktop 扩展与插件内的本地 MCP，后者在 Chat 不可用。应先用只返回固定文本的试验工具确认该机器和账户的 Chat 会话可见性，再接 Chrome。当前阶段只完成评估，未部署桥接。[桌面连接器](https://support.claude.com/en/articles/11725091-when-to-use-desktop-and-web-connectors) · [本地 MCP](https://support.claude.com/en/articles/10949351-getting-started-with-local-mcp-servers-on-claude-desktop)

桌面加载规则参见 [Claude Desktop 本地 Code](https://code.claude.com/docs/en/desktop#use-skills) 和 [Codex Skill 目录](https://learn.chatgpt.com/docs/build-skills)。

## 发布前回归 · 2026-12-12

使用已有虚拟环境和本地花朵样片重新运行。6 项单元测试通过，B 站测试隔离了本机登录态。独立无头 Chrome 在第二个标签置前时读到 2.000 秒和 1.5 倍速，字幕检索排除了未来行。Canvas 与区域截图均返回 2.000 秒，耗时分别为 252 和 462 毫秒。恢复后进度推进，暂停读到 2.910 秒。移除轨道后原生字幕查询按预期报错。本轮未重新验证线上平台和宿主自动触发。
