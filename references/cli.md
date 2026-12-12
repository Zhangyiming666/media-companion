# 命令参考

安装后可从任意目录执行。下文使用 Codex 的入口，Claude Code 用户将第一行中的 .agents 换成 .claude。

```sh
run="$HOME/.agents/skills/media-companion/scripts/run"
"$run" state
```

启动器优先使用项目的 .venv，没有时使用 PATH 上的 python3。成功时向标准输出写 JSON，失败时检查错误输出与退出码。

## 定位与播放

`state` 返回页面标题、完整 URL、当前秒数 time、时长 duration、倍速 rate、暂停状态 paused、分辨率及字幕轨。首次读取后，复制 url 字段的完整值，保留查询参数。不要用 canonical_url 代替它匹配标签页。

```sh
export MEDIA_COMPANION_URL='替换为 state 返回的完整 URL'
"$run" state
"$run" pause
"$run" play
```

绑定地址必须唯一匹配。切换视频后用 `unset MEDIA_COMPANION_URL` 重新定位。播放器可能需要用户手势才能恢复。

## 取字幕与检索

以下示例假设已绑定地址。先记录提问时的秒数，再获取字幕，以免请求期间视频继续播放。示例中的 400 表示 06:40。

```sh
unset MEDIA_COMPANION_COOKIE
export MEDIA_COMPANION_NO_BROWSER_COOKIES=1
"$run" fetch
"$run" context --url "$MEDIA_COMPANION_URL" --at 400 --window 45
"$run" context --url "$MEDIA_COMPANION_URL" --at 400 --window 400
```

- `context` 只返回结束时间落在 (at − window, at] 的字幕。CLI 省略窗口时用 90 秒，Skill 查询“刚才”时显式传 45 秒。
- `fetch --url URL` 可预取。只有省略 URL 或与绑定的 URL 相同时才会尝试浏览器字幕轨。原生轨可能只覆盖已加载的片段。
- `fetch --native-only --refresh` 只查已加载的原生轨。`fetch --external --refresh` 跳过原生轨。省略 --refresh 会优先使用已有缓存。
- `platform URL --language zh-Hans` 直接调用平台适配器。YouTube 可能回退到英文。yt-dlp 的语言筛选可用 `fetch --langs 'zh.*,en.*'`。
- `import-caption URL FILE` 支持 SRT、VTT、JSON3 和 B 站字幕 JSON。导入或重新获取成功会替换该地址已有的字幕缓存。
- 默认目录为 ~/.cache/media-companion，可由 MEDIA_COMPANION_CACHE 覆盖。B 站分 P 独立缓存。state 的 transcript_cached 仅表示文件存在。

## 画面

`frame` 保存当前帧为 JPEG，返回 path、state 和 end_time。需要定格时才用 `frame --pause`，它会先暂停。macOS 有 Swift 工具链时，在仓库目录运行 `swift scripts/ocr.swift /path/to/frame.jpg` 读取图中文字。

### 可选的独立 Chrome

在仓库根目录完成 README 中的虚拟环境创建后，运行以下命令。只在本机回环地址开启调试，不使用日常 Chrome 的用户数据目录。调试端口允许本机进程控制这个浏览器，请避免登录敏感账户，使用后关闭独立窗口。

```sh
.venv/bin/python -m pip install -r requirements-cdp.txt
"/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" \\
  --user-data-dir="$PWD/.companion-chrome" \\
  --remote-debugging-address=127.0.0.1 \\
  --remote-debugging-port=9222 >/dev/null 2>&1 &
unset MEDIA_COMPANION_URL
export MEDIA_COMPANION_CDP=http://127.0.0.1:9222
```

在独立窗口打开一个 YouTube 或 B 站视频，运行 `./scripts/run state` 和 `./scripts/run frame --crop`。其他站点需设置准确的 MEDIA_COMPANION_URL。裁剪可能包含覆盖在视频上的网页元素。截图与状态时间可能略有偏差。用 `unset MEDIA_COMPANION_CDP` 切回 AppleScript。

CDP 只改变浏览器控制目标。若不希望字幕适配器尝试读取日常 Chrome 的登录态，仍需使用上面的禁用设置。
