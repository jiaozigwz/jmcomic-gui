"""应用常量与下拉选项定义。"""

APP_NAME = "JMComic GUI"
APP_ID = "jmcomic-gui"
APP_VERSION = "0.2.0"
APP_DESC = "JMComic 的图形界面客户端"

# (显示文本, jmcomic 参数值)
CATEGORIES = [
    ("全部", "0"),
    ("同人", "doujin"),
    ("单本", "single"),
    ("短篇", "short"),
    ("其他", "another"),
    ("韩漫", "hanman"),
    ("美漫", "meiman"),
    ("Cosplay", "doujin_cosplay"),
    ("3D", "3D"),
]

ORDERS = [
    ("最新", "mr"),
    ("观看最多", "mv"),
    ("图片最多", "mp"),
    ("点赞最多", "tf"),
]

TIME_RANGES = [
    ("全部时间", ""),
    ("今天", "t"),
    ("本周", "w"),
    ("本月", "m"),
]

IMAGE_SUFFIXES = [
    ("保持原格式", ""),
    ("转换为 PNG", ".png"),
    ("转换为 JPG", ".jpg"),
    ("转换为 WEBP", ".webp"),
]

CLIENT_IMPLS = [
    ("移动端 API（推荐）", "api"),
    ("网页端 HTML", "html"),
]

ZH_NORMALIZATIONS = [
    ("不转换", ""),
    ("统一为简体", "zh-cn"),
    ("统一为繁体", "zh-tw"),
]

KIND_LABELS = {
    "auto": "自动",
    "album": "本子",
    "photo": "章节",
}

STATUS_WAITING = "等待中"
STATUS_RUNNING = "下载中"
STATUS_DONE = "已完成"
STATUS_FAILED = "失败"
STATUS_CANCELLED = "已取消"

DISCLAIMER = (
    "本工具仅提供对 jmcomic 开源库的图形化封装，不包含任何内容资源。\n"
    "请确保你已成年，并遵守所在地法律法规；请勿用于商业用途或大规模抓取。"
)
