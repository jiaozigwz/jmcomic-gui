# JMComic GUI

给 [JMComic-Crawler-Python](https://github.com/hect0x7/JMComic-Crawler-Python) 做的桌面客户端：不用写命令，用图形界面完成 **预览 → 加入队列 → 下载 → 导出**。

> 本项目只是 jmcomic 的 GUI 封装，不包含、不托管任何内容资源。请确保你已成年，并遵守所在地法律法规。

![下载页](docs/screenshot.png)

## 功能

- **车号解析**：`JM123456`、`/album/123456`、`p654321`、混合文本都能识别，自动去重
- **详情预览**：封面、标题、作者、标签、章节/页数、日期、观看/点赞/评论、章节列表
- **下载队列**：多任务排队、逐任务进度、总进度、停止/取消、双击预览
- **按话补下载**：预览本子后章节列表可勾选，只下选中章节；「检查缺号」自动对照本地目录勾出缺失话数
- **整本缺话提醒**：整本下载完成后自动核对目录，缺话时在队列与日志里列出话号并弹窗提醒
- **自动归档**：默认按 `漫画名-禁漫ID/漫画名 序号` 存放，同一本自动集中到 `秘密教学-1114751\` 这类文件夹；章节序号按左侧章节列表的顺序，不再用杂乱的详情标题
- **目录干净**：章节目录只按最终标题建一次，失败/取消不留空文件夹；菜单可一键清理历史空目录
- **防误操作**：滚轮划过下拉框/数字框不会改值（不管有没有点它），滚轮只用来滚页面；改值请点开下拉或直接用键盘输入
- **整理目录**：一键把杂乱的章节目录统一成 `漫画名-禁漫ID/漫画名 序号`（例：`秘密教学-1114751/秘密教学 1`），PDF/ZIP 一并归档，可撤销
- **关键词搜索**：按关键词/分类/排序/时间检索，结果可直接预览或加入队列
- **参数设置**：下载目录、目录规则、图片格式、线程数、代理、域名、账号、繁简转换（内置 zhconv）
- **导出**：下载完成后自动生成 PDF / ZIP / 长图（长图仅章节任务；可删除原图）
- **配置兼容**：可导入/导出 jmcomic 的 `option.yml`
- **跟随上游更新**：自动检查 jmcomic 新版本、一键升级、接口兼容自检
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

1. 在「设置」里选好 **保存目录**、线程数；HTTP 代理留空时自动跟随系统代理，也可手动填写
2. 回到「下载」，粘贴车号/链接，选择「自动识别」或手动指定本子/章节
3. 点「预览」确认是本子后，点「加入队列」（或直接加入）
4. 点「开始下载」，右侧日志与中间进度条实时更新；可随时「停止」
5. 需要 PDF/ZIP/长图，在「设置 → 导出」中勾选，下载完成后自动生成
6. 目录乱了用 **文件 → 整理下载目录…** 统一命名（见下一节）
7. 只缺几话：预览本子 → 章节列表勾选（或点「检查缺号」自动勾选）→ **下载选中章节**

## 补下载缺失章节

某一话失败或当时没下全时，不需要整本重下：

1. 在「下载」输入本子车号 → 点「预览」
2. 章节列表里勾选需要的（可「全选 / 全不选」）
3. 点 **检查缺号**：程序会比对 `保存目录/<漫画名>` 下已有的章节目录，把缺的话自动勾上并提示数量
4. 点 **下载选中章节**，这些章节会以「章节」任务进入队列，逐个下载

说明：

- 缺号按目录名里的数字比对；`4-6`、`7-9` 这种合章目录只会记一个号，属于正常现象。
- 已有的图片会因磁盘缓存跳过，不会重复下载。
- 只补几话时，导出（PDF/ZIP）作用范围是这几话，不会重做整本。
- 整本下载结束时也会自动核对一次：缺话会在队列状态显示「已完成（缺 N 话）」并在日志列出具体话号，弹窗提醒。

## 整理下载目录（模板甲）

多个工具/历史版本下载下来，章节目录名会五花八门（`10`、`秘密教学 11`、`秘密教學_第100話_-_xxx`）。菜单 **文件 → 整理下载目录…** 可以一次性统一：

```
秘密教学-1114751/
    秘密教学 1/
        00001.jpg ...
    秘密教学 11/
        ...
    秘密教学 100/
        ...
    [JM1114751]秘密教學 _ 秘密の授業.pdf
    [JM1114751]秘密教學 _ 秘密の授業.zip
```

| 规则 | 说明 |
| --- | --- |
| 本子目录 | `<本子标题>-<禁漫ID>`，例：`秘密教学-1114751`（与下载落盘位置一致） |
| 章节目录 | `<本子标题> <序号>`，序号 = 章节在列表里的位置（1、2、3… 与网站「第N話」一致，不跳号），例：`复仇母女丼 119`、`秘密教学 1`；不使用标题里的数字或详情标题 |
| 编号 | 取目录名里的第一个数字（与章节标题里的编号一致）；取不到时用相册列表名 |
| 本子名 | 从 `[JMxxx]` 文件名或手填 ID 联网获取；失败时可用手填「本子标题」，否则按目录名整理 |
| 手动改名 | 表格「整理后」列可双击直接改，改完点「执行整理」就按你写的名字整理 |
| PDF / ZIP | 一起收进本子目录 |
| 安全 | 先扫描预览，确认后才执行；只重命名/移动，不删除；生成撤销清单，可「撤销上次整理」 |
| 冲突 | 同一序号出现多个目录、或目标已存在时 **不动**，标为跳过交人工确认 |
| 空目录 | 只报告，不处理（用「清理空文件夹」单独删） |

命令行同样可用（默认只预览，加 `--apply` 才执行）：

```powershell
# 预览
python -m jmcomic_gui.organize "C:\Users\Jiaozi\Downloads\JMComic" --id 1114751
# 执行
python -m jmcomic_gui.organize "C:\Users\Jiaozi\Downloads\JMComic" --id 1114751 --apply
# 撤销最近一次
python -m jmcomic_gui.organize . --undo latest
```

> 改名后 jmcomic 的缓存按路径判断，同一本若用旧目录规则重下会重新下载图片；建议把「目录规则」也固定成同一套命名。

## 设置说明

| 配置 | 说明 |
| --- | --- |
| 目录规则 | 默认 `Bd / Atitle / Pname`，即 `下载目录/漫画名-禁漫ID/章节名`；本子目录只取漫画名 + ID（自动转简体、去掉「A / B」后半段） |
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

## 跟随上游更新（重要）

这个客户端只是 jmcomic 的界面外壳：**下载能力全在 jmcomic 里，它一更新，客户端也要跟上**。为此做了三层保障：

### 1. 自动提醒

启动 2.5 秒后静默查询 PyPI（每天最多一次，可在「设置 → 关于与更新」关闭）。有新版本时：

- 状态栏右下角显示 `可升级 x.y.z`
- 「设置 → 关于与更新」出现红色提示与「升级 jmcomic」按钮

### 2. 一键升级（客户端内）

「设置 → 关于与更新 → 检查更新 → 升级 jmcomic」会调用当前虚拟环境的
`pip install --upgrade jmcomic`，pip 输出实时打到右侧日志面板，完成后自动跑一次接口自检。
升级后**重启客户端**才生效（Python 已加载旧模块）。

### 3. 接口兼容自检（防止悄悄坏掉）

客户端用到的上游接口（`JmOption.construct/deconstruct`、`JmDownloader` 的六个回调、
`DownloadControl`、详情/搜索客户端方法、`img2pdf`/`zip`/`long_img` 插件名）
在每次启动时都会检查一遍（`jmcomic_gui/compat.py`）：

- 全部可用 → 日志写「兼容自检通过」
- 有不匹配 → 日志与设置页明确列出**哪个接口变了**，而不是下载到一半莫名报错
- 也可手动触发：「帮助 → 兼容自检」

### 4. 命令行/批处理跟进

双击 `update.bat`（或 `.\.venv\Scripts\python.exe scripts\update_check.py`），一次完成：

```
查询 PyPI 最新版 → 有新版则 pip 升级 → 兼容自检 → 跑单元测试 → 汇总结论
```

常用参数：`--check`（只看版本）、`--no-install`（只自检）、`--yes`（不询问）、`--no-test`。

### 上游大版本怎么办

`requirements.txt` 约束为 `jmcomic>=2.7.14,<3`：小版本可以放心自动升级，
**3.x 这类大版本升级需要人工适配**（接口可能改名或改语义）。流程：

1. 运行 `update.bat --check` 确认新版
2. 手动 `pip install -U "jmcomic>=3"` 后运行 `.\.venv\Scripts\python.exe scripts\update_check.py --no-install`
3. 自检会指出缺失的接口，按提示改 `worker.py` / `config.py`
4. 同步更新 `compat.py` 里的 `TESTED_JMCOMIC` 与测试，提交 `feat: 适配 jmcomic X.Y`

## 项目结构

```
jmcomic_gui/
├── app.py              # 应用入口、日志、主题、启动自检
├── config.py           # AppConfig：JSON 持久化 + option 字典生成
├── compat.py           # 上游 jmcomic 接口兼容自检
├── updater.py          # PyPI 版本查询 + pip 一键升级线程
├── constants.py        # 常量、下拉选项
├── utils.py            # 车号解析、打开目录等
├── worker.py           # 下载/预览/搜索后台线程 + 进度回调 + 日志桥接
└── ui/
    ├── main_window.py  # 主窗口、菜单、状态栏
    ├── download_page.py# 下载页（输入、队列、进度、日志）
    ├── preview_card.py # 详情预览卡片
    ├── search_page.py  # 搜索页
    ├── settings_page.py# 设置页（含「关于与更新」）
    ├── log_view.py     # 日志面板
    └── theme.py        # 深色主题 QSS 与图标
scripts/update_check.py # 上游更新跟进：查新版 → 升级 → 自检 → 测试
tests/                  # 车号解析、配置转换、版本比较、兼容自检
```

## 开发与测试

```powershell
# 单元测试
.\.venv\Scripts\python.exe -m unittest discover -s tests -v

# 上游更新跟进（查新版、升级、兼容自检、跑测试）
.\update.bat

# 无头冒烟测试（不联网）
$env:QT_QPA_PLATFORM="offscreen"
.\.venv\Scripts\python.exe -c "from PySide6.QtWidgets import QApplication; from jmcomic_gui.config import AppConfig; from jmcomic_gui.ui.main_window import MainWindow; app=QApplication([]); w=MainWindow(AppConfig()); w.show(); app.processEvents(); print('ok')"
```

### 打包为 exe（给没有 Python 的电脑用）

两种产物，按「怎么拷」选：

| 方式 | 产物 | 拷到别的电脑 | 启动速度 | 适用 |
| --- | --- | --- | --- | --- |
| 文件夹版 | `dist\JMComicGUI\`（153.9 MB） | **整个文件夹**或 zip，缺 `_internal\` 就跑不起来 | 2~3 秒 | 日常用、放固定位置 |
| 单文件版 | `dist\JMComicGUI.exe`（65.8 MB） | **只拷这一个 exe** | 首次 5~15 秒（每次启动解包到临时目录） | U 盘/临时用、图省事 |

> 注意：文件夹版里的 `JMComicGUI.exe` 只是入口，单独拷走会报缺少 `_internal`。

```powershell
# 文件夹版（推荐）：产物在 dist\JMComicGUI\，并压成 zip
.\.venv\Scripts\python.exe build_exe.py

# 单文件版：只有一个 exe
.\.venv\Scripts\python.exe build_exe.py --onefile
```

脚本会自动装 PyInstaller、生成图标、打包并压缩成
`dist\JMComicGUI-0.1.0-windows-x64.zip`。

**拷到别的电脑**：把 zip 解压到任意目录（例如 `D:\JMComicGUI\`），双击
`JMComicGUI.exe` 即可，**不需要安装 Python**。也可以给 exe 建个桌面快捷方式。

**打包版的行为差异**

| 项 | 源码运行 | 打包 exe |
| --- | --- | --- |
| 检查 jmcomic 新版本 | 可用 | 可用（按钮变成「获取新版」只做提示） |
| 程序内一键升级 jmcomic | 可用 | 不可用，需下载新版压缩包整体替换 |
| 配置文件 | `%APPDATA%\jmcomic-gui\config.json` | 相同（换电脑后需要重新设置） |
| 日志 | `%APPDATA%\jmcomic-gui\logs\` | 相同 |

**部署后自检**（确认包没缺东西，不弹窗）：

```powershell
.\JMComicGUI.exe --self-test
# 结果同时写入 %APPDATA%\jmcomic-gui\logs\selftest.txt
# 退出码 0=正常 2=接口不兼容 3=界面构建失败 4=繁简转换（zhconv）异常
```

**注意**

- exe 未做代码签名，首次运行 Windows SmartScreen 可能提示「未知发布者」，点「更多信息 → 仍要运行」。
- 杀毒软件可能对 PyInstaller 打包的程序误报，属常见现象。
- `dist\`、`build\` 已在 `.gitignore` 中，产物不入库；分发时给 zip 即可。

## 常见问题

- **下载很慢/超时**：禁漫 CDN 不稳定，jmcomic 会自动重试与换域名；把线程数降到 4~8 通常更稳。
- **下载目录里有很多空文件夹**：长连载（如《秘密教學》360 话）的章节名在「相册列表」和「章节详情」里往往不一样（列表叫 `10`，详情叫 `秘密教學 10`），旧版本会先按列表名建目录、再按详情名存图，于是留下空目录。0.2.0 起已修正，只会建最终目录；历史遗留的空目录用 **文件 → 清理空文件夹** 一键删除（只删空的，有图片的目录不动）。
- **进度卡在 99% 不动**：99% 说明图片已经下完，正在跑导出（PDF/ZIP 合并上万张图可能要好几分钟）。0.2.3 起进度条会先到 100% 并显示「下载完成，正在导出/打包…」。
- **整本下载没有生成长图**：长图只支持章节任务。整本几百章、上万张图拼成一张会耗尽内存（旧版本会卡死），所以整本任务会自动跳过长图并在日志里提示。
- **鼠标滚轮一划过，重试次数/线程数就被改了**：0.2.2 起彻底禁用——不管有没有点过该框，滚轮都不会改值，只滚动设置页；改值请点开下拉或直接用键盘输入。
- **日志出现 `[zhconv.error] 繁简转换失败，未安装 zhconv`**：旧打包版没带 zhconv。0.2.1 起已内置，`设置 → 繁简转换` 在缺少依赖时会被禁用并给出提示，下载内容不受影响。源码运行补一句 `.\.venv\Scripts\python.exe -m pip install zhconv` 即可。
- **提示缺少 img2pdf**：`.\.venv\Scripts\python.exe -m pip install img2pdf`。
- **搜索分类不生效**：切换到「网页端 HTML」客户端。
- **想改下载命名**：修改「目录规则」，例如 `Bd / [Aid] Pname`；旧默认 `Bd / Pname` 会自动升级成 `Bd / Atitle / Pname`，本子目录名为 `漫画名-禁漫ID`。

## 致谢

- [hect0x7/JMComic-Crawler-Python](https://github.com/hect0x7/JMComic-Crawler-Python)：全部下载与接口能力
- PySide6 / Qt：界面框架

## License

MIT（仅覆盖本仓库的 GUI 代码）
