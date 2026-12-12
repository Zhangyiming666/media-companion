# 字幕与画面的降级选择

YouTube 的自定义字幕可能未出现在 HTML textTracks。platform 使用 youtube-transcript-api 按人工、自动顺序选取，也可指定语言；yt-dlp 支持手动与自动字幕下载。网络失败、登录或限流时停止该路线。B 站 platform 按 BV 和 p 查 cid，再读播放器提供的字幕地址；弹幕不能充当讲稿。有权使用的播放器若提供字幕文件，可手动导入。B 站适配器默认会尝试 Chrome 登录态。未经同意应取消 MEDIA_COMPANION_COOKIE 并设置 MEDIA_COMPANION_NO_BROWSER_COOKIES=1。[youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api) · [yt-dlp](https://github.com/yt-dlp/yt-dlp)

无可用字幕时，Vision OCR 可读取当前帧的硬字幕或图表文字，结果依赖分辨率、遮挡及语言。窗口捕获需要 macOS 录屏权限，也可能带入标签栏、通知或其他内容。本轮仅实现 Canvas 和独立浏览器内的视频矩形裁剪；用户提供截图也可作证据。受保护媒体停止捕获。

对用户有权处理的本地文件，先检查嵌入字幕。经允许且工具已就绪，可用 ffmpeg 选择字幕流转 SRT；只有音频时按问题截取局部，例如从 90 秒截 20 秒，交给已有本地 Whisper 模型。片段转录的每条 start/end 都需加回 90 秒后才能导入，否则检索会错位。FFmpeg、MLX Whisper 和模型在本轮未安装或实测。直播、无可靠时间基准或只有一张图时说明能确认的范围。
