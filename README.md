# Media Companion

这是一个给 **Claude Code 和 Codex** 用的 Skill。它可以按需读取 Chrome 里的视频进度，帮 AI 找到刚才那段字幕，或看一眼此刻的画面。看视频时有疑问，调用它就能分析。

适用于 macOS 上的 Google Chrome。支持 YouTube、哔哩哔哩和部分 HTML5 视频页面。无需运行 MCP Server，不会持续录屏。

[命令参考](references/cli.md) · [实测记录](LOCAL_VALIDATION.md) · [English](#english)

## 可以怎么问

| 你问 | 它会怎么做 |
| --- | --- |
| 他刚才为什么提到 ROG 掌机？ | 回看最近 45 秒内已结束的字幕，找出这个例子在解释什么。 |
| 这张图里，蓝线为什么突然掉下来了？ | 截取当前视频帧，结合图例和附近的解说分析。 |
| 她用的本地模型客户端叫什么？ | 从当前画面里找应用名称、图标和界面线索。 |
| 前面是不是也提过这个数字？ | 在当前进度之前的可用字幕里查找，给出时间点。 |
| 看到这里，帮我总结成七条。 | 只总结播放到这里的内容，注明字幕缺失的部分。 |
| 暂停一下。继续看吧。 | 暂停或恢复当前播放器，并检查播放状态。 |

**默认不剧透。** 如果你在 06:40 提问，即使本地已经缓存了整集字幕，回答也只用 06:40 前结束的字幕。如果拖动了进度条，目前暂时无法判断你中途跳过了哪些片段。

## 快速开始

macOS、Google Chrome、Python 3.9+ 和一个能在本机执行命令的 Agent。先用基础功能，不需要额外安装 Python 包。

### 1. 把项目链接到你的 Agent

在下载或克隆后的项目根目录里，按需选择一条命令。

```bash
sh install.sh codex    # Codex
sh install.sh claude   # Claude Code
sh install.sh both     # 两个都用
```

安装脚本只创建软链接，遇到已有的同名 Skill 会停止，不会覆盖。两个入口共用一份源码，建议把项目放在打算长期保留的位置。

### 2. 让 Chrome 允许读取播放器

在 Chrome 菜单栏勾选 **查看 → 开发者 → 允许 Apple 事件中的 JavaScript**。这项设置允许获准控制 Chrome 的本机程序在网页中执行脚本。首次运行时，macOS 可能还会询问是否允许当前宿主控制 Chrome。

打开一个视频，把它留在 Chrome 最前窗口的选中标签，然后切回终端，在项目目录执行：

```bash
./scripts/run state
```

检查返回的标题和 `time`。如果对应你正在看的视频，就可以新开一个本地会话，问「我现在看到几分几秒了？」

在 Claude Code 里可以输入 `/media-companion`，在 Codex 里可以输入 `$media-companion`。只把 Skill 上传到云端聊天环境，无法直接控制你这台 Mac 上的 Chrome。

### 3. 想问解说内容？装上字幕工具

播放器已经加载的标准字幕轨可以直接读取。很多网站使用自己的字幕播放器，建议在项目目录安装以下可选依赖。

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

启动器会自动使用这个虚拟环境。在视频播放时试着问「他刚才说了什么？」第一次可能需要联网获取字幕，之后同一视频可以复用本地缓存。

## 哪些内容能读到

- **字幕**：绑定页面后，依次尝试本地缓存、已加载的播放器字幕、平台接口和 yt-dlp。B 站按分 P 区分缓存。能播放不代表有字幕，也不代表字幕完整。
- **画面**：默认截取视频本身的一帧，不包含桌面和其他窗口。网页浮层、外挂字幕可能不会出现在图片里。需要读浮层时，可以使用独立 Chrome 的区域截图。
- **没有字幕时**：可用 macOS Vision 识别当前帧的硬字幕，也可以导入已有的字幕文件。项目没有内置语音转录。
- **播放位置**：首次读取默认看 Chrome 最前窗口的选中标签。定位后可以用完整 URL 跟随后台标签。相同网址打开两次时，需要先消除歧义。

直播、跨域内嵌播放器和受保护媒体有额外限制。后台跳到指定秒数取帧只在独立浏览器做过实验，当前的 `frame` 命令只截取此刻的画面。

## 隐私与权限

脚本按次运行。字幕、视频地址和截取的图片默认保存在 `~/.cache/media-companion`。可通过 `MEDIA_COMPANION_CACHE` 更换目录。联网取字幕会向视频平台发送请求。

B 站字幕适配器默认会尝试读取 Chrome 中的 B 站登录态，可能触发钥匙串提示。Skill 要求 Agent 先取得许可。直接运行命令时，如需禁用登录态，在执行命令的同一环境里设置：

```bash
unset MEDIA_COMPANION_COOKIE
export MEDIA_COMPANION_NO_BROWSER_COOKIES=1
```

使用云端模型时，Agent 可能把标题、链接、字幕片段或图片发给模型服务。观看私密视频前，请先检查宿主的数据设置。

## 开发与测试

```bash
python3 -m unittest discover -s tests -v
```

[Skill 指令](SKILL.md) · [命令与缓存](references/cli.md) · [无字幕时怎么办](references/fallbacks.md) · [浏览器测试与兼容性](LOCAL_VALIDATION.md)

感谢 [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api)、[yt-dlp](https://github.com/yt-dlp/yt-dlp) 和 [Playwright](https://playwright.dev/)。

## English

**Ask about the moment you're watching.** Media Companion is a skill for Claude Code and Codex on macOS. Ask “Why did she mention that example?” or “What does this chart mean?” It reads Chrome's playback position, looks up recent captions, or captures the current video frame on demand. It can also pause and resume playback.

From the project directory, run `sh install.sh both` or choose `codex` or `claude`. In Chrome, enable **View → Developer → Allow JavaScript from Apple Events**. Select a video tab and run `./scripts/run state` with Python 3.9+ available. Start a new local agent session. For optional subtitle providers, create a virtual environment with `python3 -m venv .venv` and run `.venv/bin/python -m pip install -r requirements.txt`.

Caption coverage varies. The skill limits answers to the current playback position by default. It does not record continuously or transcribe audio. Captions and frames are cached in `~/.cache/media-companion`. The Bilibili adapter may use Chrome cookies. To disable this, unset `MEDIA_COMPANION_COOKIE` and set `MEDIA_COMPANION_NO_BROWSER_COOKIES=1`. Your agent may send selected content to its model provider.

[MIT License](LICENSE)
