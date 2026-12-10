# 本地截图归档工具

用 OCR 读取截图中的文字，按内容命名和归档。可以搜索截图正文，也可以在桌面界面查看识别出的截止日期。

## 功能

- **识别与命名。** 支持简体中文和英文，使用 OCR 文本生成归档文件名。
- **分类归档。** 根据关键词把副本归入通知、学习资料、代码、聊天记录或其他类别。首次归档会保留输入文件。
- **截止日期看板。** 从文字中提取日期，展示剩余时间和过期状态。受图片清晰度与日期写法影响，重要日期请与原图核对。
- **内容搜索。** 对 OCR 正文、摘要和文件名执行关键词匹配，点击结果预览归档图片。
- **重命名。** 可以编辑单张图片的推荐名称，也可以确认后批量重命名归档副本。

## 安装与运行

建议使用 Python 3.11。创建虚拟环境后，在 PowerShell 中运行以下命令。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m screenshot_organizer --download-models
.\.venv\Scripts\python.exe -m screenshot_organizer
```

在 macOS 或 Linux 上，将命令中的 `.\.venv\Scripts\python.exe` 换成 `.venv/bin/python`。首次安装依赖和下载 EasyOCR 模型需要联网。日常启动使用已下载的模型，在本机 CPU 上运行。

打开应用后，选择包含 PNG、JPG、JPEG 或 BMP 文件的目录并点击「开始分析」。分析扫描所选目录的顶层文件。随后可以用关键词查找归档结果，或打开截止日期面板。

## 本地数据

归档副本存放在 `screenshot_organizer/screenshots/`。SQLite 数据库 `screenshot_organizer/index.sqlite3` 会保存 OCR 原文和归档路径，生成的文件名也可能包含图中文字。共享源码时请排除这两处运行数据。截图识别、分类、检索和归档均在本机执行，模型仅通过显式的下载命令获取。

## 许可证

项目源码采用 [MIT 许可证](LICENSE)。PyQt5、EasyOCR 等依赖遵循各自的许可证。
