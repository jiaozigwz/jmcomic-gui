# JMComic GUI

给 [JMComic-Crawler-Python](https://github.com/hect0x7/JMComic-Crawler-Python) 做的桌面客户端：不用写命令，用图形界面完成 **预览 → 加入队列 → 下载 → 导出**。

> 本项目只是 jmcomic 的 GUI 封装，不包含、不托管任何内容资源。请确保你已成年，并遵守所在地法律法规。

![下载页](docs/screenshot.png)

## 功能

- **车号解析**：`JM123456`、`/album/123456`、`p654321`、混合文本都能识别，自动去重
- **详情预览**：封面、标题、作者、标签、章节/页数、日期、观看/点赞/评论、章节列表
- **下载队列**：多任务排队、逐任务进度、总进度、停止/取消、双击预览
- **关键词搜索**：按关键词/分类/排序/时间检索，结果可直接预览或加入队列
- **参数设置**：下载目录、目录规则、图片格式、线程数、代理、域名、账号、繁简转换
- **导出**：下载完成后自动生成 PDF / ZIP / 长图（可删除原图）
- **配置兼容**：可导入/导出 jmcomic 的 `option.yml`
- **实时日志**：彩色分级日志、自动滚动、保存到文件
- **本地持久化**：配置保存在 `%APPDATA%\jmcomic-gui\config.json`，日志写入同目录 `logs\`

| 搜索页 | 设置页 |
| --- | --- |
| ![搜索页](docs/screenshot-search.png) | ![设置页](docs/screenshot-settings.png) |

## 环境要求

- Windows 10/11（其他系统也可运行，需自行安装 Qt 依赖）
- Python 3.10+（推荐 3.13）
- 能访问禁漫的域名/代理

## 安装与启动

```powershell
cd D:\opencode\jmcomic-gui
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run.py
```

安装完成后也可以双击 **`启动.bat`**（使用 `pythonw.exe`，不弹黑框）。

也可以作为包安装：

```powershell
pip install -e .
jmcomic-gui
```

## 使用步骤

1. 在「设置」里选好 **保存目录**、线程数；需要代理就填 HTTP 代理
2. 回到「下载」，粘贴车号/链接，选择「自动识别」或手动指定本子/章节
3. 点「预览」确认是本子后，点「加入队列」（或直接加入）
4. 点「开始下载」，右侧日志与中间进度条实时更新；可随时「停止」
5. 需要 PDF/ZIP/长图，在「设置 → 导出」中勾选，下载完成后自动生成

## 设置说明

| 配置 | 说明 |
| --- | --- |
| 目录规则 | 默认 `Bd / Pname`，即 `下载目录/本子名/章节名`，字段含义见 jmcomic 文档 |
| 客户端实现 | 移动端 API（默认，兼容性好）/ 网页端 HTML（搜索分类筛选需要它） |
| 图片线程 / 章节线程 | 并发数，网络不稳时建议降到 4~8 |
| 重试次数 | 单请求失败重试次数，默认 5 |
| 图片格式 | 保持原格式或统一转 PNG/JPG/WEBP |
| 导出 PDF / ZIP / 长图 | 导出插件；同时启用多种时不会删除原图 |
| 账号 | 可选，用于登录后访问账号相关能力；仅保存在本机 JSON |

> 搜索页的分类筛选只在「网页端 HTML」客户端下生效；移动端 API 只支持关键词与排序。

### 导入 / 导出 option.yml

- 「设置 → 导入 option.yml」：读取 jmcomic 配置并回填到界面（点击「保存设置」生效）
- 「设置 → 导出 option.yml」：把当前界面配置写成标准 `option.yml`，可交给 CLI 使用

## 项目结构

```
jmcomic_gui/
├── app.py              # 应用入口、日志、主题
├── config.py           # AppConfig：JSON 持久化 + option 字典生成
├── constants.py        # 常量、下拉选项
├── utils.py            # 车号解析、打开目录等
├── worker.py           # 下载/预览/搜索后台线程 + 进度回调 + 日志桥接
└── ui/
    ├── main_window.py  # 主窗口、菜单、状态栏
    ├── download_page.py# 下载页（输入、队列、进度、日志）
    ├── preview_card.py # 详情预览卡片
    ├── search_page.py  # 搜索页
    ├── settings_page.py# 设置页
    ├── log_view.py     # 日志面板
    └── theme.py        # 深色主题 QSS 与图标
tests/                  # 车号解析、配置转换单元测试
```

## 开发与测试

```powershell
# 单元测试
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# 无头冒烟测试（不联网）
$env:QT_QPA_PLATFORM="offscreen"
.\.venv\Scripts\python.exe -c "from PySide6.QtWidgets import QApplication; from jmcomic_gui.config import AppConfig; from jmcomic_gui.ui.main_window import MainWindow; app=QApplication([]); w=MainWindow(AppConfig()); w.show(); app.processEvents(); print('ok')"
```

### 打包为 exe（可选）

```powershell
.\.venv\Scripts\python.exe -m pip install pyinstaller
.\.venv\Scripts\pyinstaller.exe --noconfirm --windowed --name JMComicGUI --collect-all jmcomic run.py
```

## 常见问题

- **下载很慢/超时**：禁漫 CDN 不稳定，jmcomic 会自动重试与换域名；把线程数降到 4~8 通常更稳。
- **提示缺少 img2pdf**：`.\.venv\Scripts\python.exe -m pip install img2pdf`。
- **搜索分类不生效**：切换到「网页端 HTML」客户端。
- **想改下载命名**：修改「目录规则」，例如 `Bd / [Aid] Pname`。

## 致谢

- [hect0x7/JMComic-Crawler-Python](https://github.com/hect0x7/JMComic-Crawler-Python)：全部下载与接口能力
- PySide6 / Qt：界面框架

## License

MIT（仅覆盖本仓库的 GUI 代码）
