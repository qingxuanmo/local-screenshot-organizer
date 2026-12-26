# 本地截图归档工具

把散落在图片里的通知、笔记、聊天记录和代码归档到本地。程序用 OCR 读取简体中文和英文，按内容命名和分类，并把截图正文和识别出的截止日期整理到同一个桌面界面。

[快速开始](#快速开始) · [操作演示](#操作演示) · [系统设计](#系统设计) · [本地数据与隐私](#本地数据与隐私)

![主界面左侧显示 OCR 处理和分类日志，右侧显示归档结果和地球观测示例](docs/demo/01-overview.png)

## 快速开始

建议使用 Python 3.11。在 Windows PowerShell 中执行以下命令。

```powershell
git clone https://github.com/qingxuanmo/local-screenshot-organizer.git
cd local-screenshot-organizer
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m screenshot_organizer --download-models
.\.venv\Scripts\python.exe -m screenshot_organizer
```

在 macOS 或 Linux 上，用 `python3` 创建虚拟环境，并用 `.venv/bin/python` 执行其余 Python 命令。安装依赖和首次下载 EasyOCR 模型需要联网。模型准备好后，日常启动和识别可在离线环境下运行。

1. 点「选择文件夹」，选中包含 PNG、JPG、JPEG 或 BMP 文件的目录。
2. 点「开始分析」，在左侧查看识别和归档进度。程序扫描所选目录的顶层图片，将识别出文字的图片复制到分类目录。
3. 在右侧输入关键词搜索归档记录，或点「查看DDL」集中查看截止日期。点列表中的记录可以预览对应图片。

## 操作演示

### 搜索截图正文

在文件名、摘要和 OCR 正文中查找关键词。例如，搜索「海洋云带」可以找到标题为「地球观测课程」的截图。选中结果后，右下方会显示图片预览。

![搜索海洋云带，右侧显示一条学习资料结果并预览地球照片示例](docs/demo/02-search.png)

### 查看截止日期

点「查看DDL」，列表按日期展示已过期、今天截止、三天内到期和其他待办。点任一条目可回看截图。程序把识别结果保存为日期，请从图片中核对具体时刻和重要截止日期。

![截止日期列表同时展示已过期、今天截止、两天内到期和九天后到期的示例](docs/demo/03-deadlines.png)

### 编辑单张截图的名称

选中归档记录后，点「智能重命名选中图片」。程序重新识别图片并给出推荐名称，你可以在确认之前修改它。保存后，归档文件与索引中的名称会一起更新。

![单张重命名对话框显示当前文件名和可编辑的新名称](docs/demo/04-rename.png)

### 批量重命名归档副本

点「一键批量重命名」后，先核对确认框中的图片数量。确认后，界面显示处理进度、每张图片的命名结果，以及完成时的成功和跳过数量。批量改名作用于归档目录中的副本，改名后可重新搜索刷新列表。

![批量重命名确认框显示将处理七张图片及命名规则](docs/demo/05-batch-confirm.png)

![批量重命名进行中，进度条和左侧日志显示已处理的截图](docs/demo/06-batch-progress.png)

![批量重命名完成，提示七张图片改名成功](docs/demo/07-batch-result.png)

## 系统设计

```mermaid
flowchart LR
    A[选择截图目录] --> B[EasyOCR 读取图片文字]
    B --> C[关键词评分分类]
    B --> D[生成文件名与提取日期]
    C --> E[复制图片到分类目录]
    D --> E
    E --> F[(SQLite 本地索引)]
    F --> G[搜索与图片预览]
    F --> H[截止日期面板]
```

- **OCR 与命名。** EasyOCR 在 CPU 上识别图片文字。命名规则优先提取标题或关键词，遇到同名归档文件时添加序号。
- **分类。** 分类器按关键词命中情况和权重选取类别。匹配到「截止」「紧急」等高权重词时，通知类得分会增加。
- **日期。** 识别 `2030-05-18`、`2030年5月18日` 等完整日期，也尝试从带截止或提交语境的 `5月18日`、`5.18` 等写法提取日期。省略年份时使用运行时的年份。
- **检索。** SQLite 保存文件名、分类、摘要、截止日期、归档路径和 OCR 正文。搜索对文件名、摘要和正文执行 `LIKE` 匹配。
- **界面。** PyQt5 主窗口负责显示日志、列表和图片，批量分析和批量改名放在 `QThread` 中运行。

| 归档目录 | 典型内容 |
| --- | --- |
| `Notice` | 通知、报名、提交要求 |
| `Study` | 课程笔记、实验资料、课件 |
| `Code` | 源码截图、调试记录 |
| `Chat` | 群聊、消息、回复 |
| `Other` | 未匹配到其他类别的截图 |

## 本地数据与隐私

| 内容 | 位置与行为 |
| --- | --- |
| 原始图片 | 保留在所选目录 |
| 归档副本 | `screenshot_organizer/screenshots/`，按类别分目录存放 |
| 本地索引 | `screenshot_organizer/index.sqlite3`，包含 OCR 正文和文件路径 |
| OCR 模型 | 由 `--download-models` 下载到 EasyOCR 的本地缓存 |

截图识别、归档和检索在本机完成。归档文件名和数据库都可能包含图中文字。共享源码或提交问题时，请使用虚构示例替换真实图片、索引和文件路径。

## 常见问题

- **启动提示模型缺失。** 在可以联网时运行 `python -m screenshot_organizer --download-models`，然后用同一个 Python 环境启动。
- **分析后搜不到图片。** 先确认图片位于所选目录的顶层，再检查日志中是否识别出文字。文字过小、模糊或对比度低时，可以换一张更清晰的截图再试。
- **分类或截止日期与预期不同。** 分类依赖关键词，日期提取依赖 OCR 文本和格式规则。截图含多个事项时，建议打开图片核对。

## 许可证与演示素材

项目源码采用 [MIT 许可证](LICENSE)。演示图拍摄自本项目的桌面界面，示例文本、文件名和日期均为虚构数据。地球照片《蓝色弹珠》由 NASA Johnson Space Center 提供，素材页将其标注为美国公有领域。[NASA 原始页面](https://science.nasa.gov/earth/earth-observatory/history-of-the-blue-marble/) · [图片授权说明](https://commons.wikimedia.org/wiki/File:Blue-marble-apollo-17-16x9-1.jpg)
