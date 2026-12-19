# -*- coding: utf-8 -*-
"""ThinkPad 黑色科技简约风 · 统一主题。

四项视觉基调：
1) 极暗细网格底纹（16px 一格的 1px 线，营造工程感）
2) 标题红色光晕
3) 思源黑体（Noto Sans SC），比雅黑更硬朗
4) 全部直角，无圆角

注意：Qt 的 QSS 不支持 font-family 逗号回退列表，只能写单一字体名。
"""

# ---- 设计 token ----
BG_DEEP = "#000000"
BG_PANEL = "#0b0b0b"
BG_CARD = "#121212"
BG_HOVER = "#171717"
BG_PRESS = "#222222"
BG_INPUT = "#0f0f0f"
BORDER = "#1c1c1c"
BORDER_LIGHT = "#303030"
TEXT = "#ededed"
TEXT_SEC = "#7a7a7a"
TEXT_DISABLED = "#464646"
ACCENT = "#E2231A"
ACCENT_HOVER = "#ff3b30"
RADIUS = "0px"

FONT = "Microsoft YaHei UI"    # 微软雅黑 UI（与 Windows / 聊天软件界面一致的清晰字体）
FONT_MONO = "Consolas"

GRID_STEP = 16                  # 网格间距
GRID_LINE = "#141414"           # 网格线颜色（极暗）

# ---- 皮肤风格（每种风格均包含深色/浅色两套配色，供日夜间模式切换）----
SKINS = {
    "thinkpad": {
        "label": "ThinkPad 黑红经典", "radius": 4, "style": "grid",
        "default_mode": "dark",
        "dark": {
            "bg_deep": "#040404", "bg_panel": "#0e0e0e", "bg_card": "#1c1c1c",
            "bg_hover": "#282828", "bg_press": "#343434", "bg_input": "#050505",
            "border": "#2c2c2c", "border_light": "#4a4a4a",
            "text": "#f2f2f2", "text_sec": "#8f8f8f", "text_disabled": "#565656",
            "accent": "#E2231A", "accent_hover": "#ff3b30", "grid_line": "#191919",
        },
        "light": {
            "bg_deep": "#e7e8ea", "bg_panel": "#f4f5f6", "bg_card": "#ffffff",
            "bg_hover": "#e8eaed", "bg_press": "#dde0e4", "bg_input": "#ffffff",
            "border": "#c8ccd1", "border_light": "#9aa1a9",
            "text": "#14171a", "text_sec": "#5f6871", "text_disabled": "#9aa2ab",
            "accent": "#D2261E", "accent_hover": "#B71C1C", "grid_line": "#e3e6e9",
        },
    },
    "apple": {
        "label": "Apple 极简", "radius": 8, "style": "glass",
        "default_mode": "light",
        "dark": {
            "bg_deep": "#000000", "bg_panel": "#1c1c1e", "bg_card": "#2c2c2e",
            "bg_hover": "#3a3a3c", "bg_press": "#48484a", "bg_input": "#141416",
            "border": "#3a3a3c", "border_light": "#5c5c5f",
            "text": "#f5f5f7", "text_sec": "#a1a1a6", "text_disabled": "#636366",
            "accent": "#0A84FF", "accent_hover": "#409CFF", "grid_line": "#28282a",
        },
        "light": {
            "bg_deep": "#dfe0e5", "bg_panel": "#f5f5f7", "bg_card": "#ffffff",
            "bg_hover": "#e9e9ee", "bg_press": "#dedee5", "bg_input": "#ffffff",
            "border": "#c6c6cd", "border_light": "#9f9fa8",
            "text": "#1d1d1f", "text_sec": "#6e6e73", "text_disabled": "#a1a1a6",
            "accent": "#007AFF", "accent_hover": "#3395ff", "grid_line": "#e4e4e9",
        },
    },
    "xiaomi": {
        "label": "小米 极客", "radius": 6, "style": "carbon",
        "default_mode": "dark",
        "dark": {
            "bg_deep": "#07080a", "bg_panel": "#13151a", "bg_card": "#23262e",
            "bg_hover": "#2e323d", "bg_press": "#383d4a", "bg_input": "#0b0c10",
            "border": "#3a4050", "border_light": "#55607a",
            "text": "#f7f8fa", "text_sec": "#98a0b0", "text_disabled": "#5c6373",
            "accent": "#FF6900", "accent_hover": "#ff8533", "grid_line": "#171a20",
        },
        "light": {
            "bg_deep": "#e9e6e2", "bg_panel": "#f6f4f2", "bg_card": "#ffffff",
            "bg_hover": "#edeae6", "bg_press": "#e2ded8", "bg_input": "#ffffff",
            "border": "#d5cfc7", "border_light": "#b0a79c",
            "text": "#1f1b17", "text_sec": "#6f665d", "text_disabled": "#a89f95",
            "accent": "#E85D04", "accent_hover": "#C94F00", "grid_line": "#e7e2dc",
        },
    },
    "huawei": {
        "label": "华为 星环", "radius": 5, "style": "aurora",
        "default_mode": "dark",
        "dark": {
            "bg_deep": "#04070c", "bg_panel": "#0b1420", "bg_card": "#162438",
            "bg_hover": "#1f3149", "bg_press": "#273d5b", "bg_input": "#060d16",
            "border": "#2b4563", "border_light": "#456892",
            "text": "#eef3fa", "text_sec": "#8ca0b8", "text_disabled": "#4f6278",
            "accent": "#3D8BFF", "accent_hover": "#6aa6ff", "grid_line": "#101d2e",
        },
        "light": {
            "bg_deep": "#dce4ee", "bg_panel": "#f3f7fc", "bg_card": "#ffffff",
            "bg_hover": "#e7eff9", "bg_press": "#dbe6f5", "bg_input": "#ffffff",
            "border": "#c2d1e2", "border_light": "#92abc8",
            "text": "#12202f", "text_sec": "#566b82", "text_disabled": "#97a9bc",
            "accent": "#2F6FD6", "accent_hover": "#1F58B8", "grid_line": "#e2eaf4",
        },
    },
    "sony": {
        "label": "Sony 墨银", "radius": 3, "style": "xperia",
        "default_mode": "dark",
        "dark": {
            "bg_deep": "#060707", "bg_panel": "#111314", "bg_card": "#1b1e21",
            "bg_hover": "#262b2f", "bg_press": "#32383d", "bg_input": "#0a0c0d",
            "border": "#2b3034", "border_light": "#4b5359",
            "text": "#f0f2f3", "text_sec": "#929aa0", "text_disabled": "#5a6166",
            "accent": "#7FB6C2", "accent_hover": "#9ECBD5", "grid_line": "#191c1e",
        },
        "light": {
            "bg_deep": "#dfe1e3", "bg_panel": "#f1f2f3", "bg_card": "#ffffff",
            "bg_hover": "#e5e7e9", "bg_press": "#d8dbde", "bg_input": "#ffffff",
            "border": "#c5c9cc", "border_light": "#989ea3",
            "text": "#15181a", "text_sec": "#5d6469", "text_disabled": "#9aa1a5",
            "accent": "#3F7F8C", "accent_hover": "#2E6773", "grid_line": "#e2e5e7",
        },
    },
    "xpeng": {
        "label": "小鹏未来", "radius": 10, "style": "xpeng",
        "default_mode": "dark",
        "dark": {
            "bg_deep": "#04080b", "bg_panel": "#0a1015", "bg_card": "#131d25",
            "bg_hover": "#1c2a35", "bg_press": "#253745", "bg_input": "#050a0e",
            "border": "#213340", "border_light": "#3c5869",
            "text": "#e9f4f6", "text_sec": "#86a0ad", "text_disabled": "#4c6470",
            "accent": "#2FD0C5", "accent_hover": "#5AE3D9", "grid_line": "#0e1b22",
        },
        "light": {
            "bg_deep": "#d3e0e3", "bg_panel": "#f0f6f7", "bg_card": "#ffffff",
            "bg_hover": "#e3eef0", "bg_press": "#d6e5e8", "bg_input": "#ffffff",
            "border": "#c0d4d8", "border_light": "#8fadb3",
            "text": "#0c1b20", "text_sec": "#506a72", "text_disabled": "#93aab1",
            "accent": "#0E9E97", "accent_hover": "#0B807A", "grid_line": "#e0ebed",
        },
    },
    "vivo": {
        "label": "vivo 暮光", "radius": 8, "style": "origin",
        "default_mode": "dark",
        "dark": {
            "bg_deep": "#05060d", "bg_panel": "#0d1020", "bg_card": "#181d33",
            "bg_hover": "#232a47", "bg_press": "#2d3659", "bg_input": "#080a15",
            "border": "#283252", "border_light": "#46538a",
            "text": "#f1f3ff", "text_sec": "#9ba4c8", "text_disabled": "#5d6589",
            "accent": "#7E7BFF", "accent_hover": "#9B98FF", "grid_line": "#141a2e",
        },
        "light": {
            "bg_deep": "#e5e4f2", "bg_panel": "#f5f4fb", "bg_card": "#ffffff",
            "bg_hover": "#ecebf7", "bg_press": "#e0dfef", "bg_input": "#ffffff",
            "border": "#cfcde3", "border_light": "#a8a4c7",
            "text": "#17162b", "text_sec": "#656287", "text_disabled": "#a5a2bd",
            "accent": "#615CE0", "accent_hover": "#4D48C8", "grid_line": "#e8e7f4",
        },
    },
}
CURRENT_SKIN = "thinkpad"
CURRENT_MODE = "dark"
IS_LIGHT = False
ROUNDED_ENABLED = False
SYSTEM_KEY = "system"

# 日/夜间模式默认时段（预置：07:00–19:00 日间浅色 / 19:00–次日 07:00 夜间深色）
DAY_NIGHT_DEFAULT = {
    "enabled": False,
    "day_start": "07:00",
    "day_end": "19:00",
    "night_start": "19:00",
    "night_end": "07:00",
}


def _parse_hhmm(value, fallback):
    try:
        parts = str(value).strip().split(":")
        h = int(parts[0]) % 24
        m = int(parts[1]) if len(parts) > 1 else 0
        return h * 60 + max(0, min(59, m))
    except Exception:
        return fallback


def in_time_window(t, start, end):
    """判断分钟数 t 是否在 [start, end) 内；支持跨零点窗口。"""
    if start == end:
        return False
    if start < end:
        return start <= t < end
    return t >= start or t < end


def day_night_period(day_night=None, now=None):
    """返回当前处于 'day' / 'night' / None。"""
    import datetime
    dn = day_night if isinstance(day_night, dict) else DAY_NIGHT_DEFAULT
    if now is None:
        now = datetime.datetime.now()
    t = now.hour * 60 + now.minute
    ds = _parse_hhmm(dn.get("day_start", "07:00"), 7 * 60)
    de = _parse_hhmm(dn.get("day_end", "19:00"), 19 * 60)
    ns = _parse_hhmm(dn.get("night_start", "19:00"), 19 * 60)
    ne = _parse_hhmm(dn.get("night_end", "07:00"), 7 * 60)
    if in_time_window(t, ds, de):
        return "day"
    if in_time_window(t, ns, ne):
        return "night"
    return None


def detect_system_light():
    """Windows 当前是否为浅色模式（读取注册表 AppsUseLightTheme）。"""
    try:
        import winreg
        with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            v, _ = winreg.QueryValueEx(k, "AppsUseLightTheme")
            return bool(int(v))
    except Exception:
        return False


SKIN_ALIASES = {"samsung": "xpeng"}


def normalize_skin(name):
    """兼容旧配置里的皮肤名（如三星已替换为小鹏未来）。"""
    return SKIN_ALIASES.get(name, name)


def base_skin_key(name):
    """把皮肤选项归一到具体风格 key（跟随系统先解析为 apple/thinkpad）。"""
    name = normalize_skin(name)
    if name == SYSTEM_KEY:
        return "apple" if detect_system_light() else "thinkpad"
    if name in SKINS:
        return name
    return "thinkpad"


def resolve_active_theme(name, day_night=None, now=None):
    """返回最终生效的 (皮肤风格key, 深浅模式 'light'/'dark')。

    日/夜间模式只切换「同一种皮肤风格」的浅色/深色版本：
    日间时段 → 浅色版本；夜间时段 → 深色版本。
    """
    key = base_skin_key(name)
    if isinstance(day_night, dict) and day_night.get("enabled"):
        period = day_night_period(day_night, now)
        if period == "day":
            return key, "light"
        if period == "night":
            return key, "dark"
    if name == SYSTEM_KEY:
        return key, ("light" if detect_system_light() else "dark")
    mode = SKINS.get(key, {}).get("default_mode", "dark")
    return key, mode


def skin_labels():
    return [(SYSTEM_KEY, "跟随系统")] + [(k, v["label"]) for k, v in SKINS.items()]


def set_skin(name, mode=None):
    """应用皮肤配色（修改本模块全局 token；mode 可指定 'light'/'dark'）。"""
    global CURRENT_SKIN, CURRENT_MODE, BG_DEEP, BG_PANEL, BG_CARD, BG_HOVER, BG_PRESS
    global BG_INPUT, BORDER, BORDER_LIGHT, TEXT, TEXT_SEC, TEXT_DISABLED
    global ACCENT, ACCENT_HOVER, GRID_LINE, RADIUS, STYLE_NAME, IS_LIGHT
    key, m = resolve_active_theme(name)
    if mode in ("light", "dark"):
        m = mode
    d = SKINS.get(key, SKINS["thinkpad"])
    pal = d.get(m) or d.get("dark") or d.get("light")
    CURRENT_SKIN = key
    CURRENT_MODE = m
    BG_DEEP = pal["bg_deep"]
    BG_PANEL = pal["bg_panel"]
    BG_CARD = pal["bg_card"]
    BG_HOVER = pal["bg_hover"]
    BG_PRESS = pal["bg_press"]
    BG_INPUT = pal["bg_input"]
    BORDER = pal["border"]
    BORDER_LIGHT = pal["border_light"]
    TEXT = pal["text"]
    TEXT_SEC = pal["text_sec"]
    TEXT_DISABLED = pal["text_disabled"]
    ACCENT = pal["accent"]
    ACCENT_HOVER = pal["accent_hover"]
    GRID_LINE = pal["grid_line"]
    STYLE_NAME = d.get("style", "grid")
    IS_LIGHT = (m == "light")
    _refresh_radius()


def set_rounded(flag):
    """圆角窗口开关（默认直角）。"""
    global ROUNDED_ENABLED
    ROUNDED_ENABLED = bool(flag)
    _refresh_radius()


def _refresh_radius():
    global RADIUS
    d = SKINS.get(CURRENT_SKIN, SKINS["thinkpad"])
    RADIUS = ("%dpx" % d.get("radius", 0)) if ROUNDED_ENABLED else "0px"


def build_qss():
    return f"""
* {{
    font-family: "{FONT}";
    font-size: 9pt;
    color: {TEXT};
}}
QWidget {{
    background: {BG_PANEL};
}}
QDialog, QMainWindow {{
    background: {BG_PANEL};
    border: 1px solid {BORDER};
}}
QLabel {{
    background: transparent;
    color: {TEXT};
}}
QLabel#sec {{ color: {TEXT_SEC}; }}
QPushButton {{
    background: {BG_CARD};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: {RADIUS};
    padding: 6px 14px;
}}
QPushButton:hover {{ background: {BG_HOVER}; border-color: {BORDER_LIGHT}; }}
QPushButton:pressed {{ background: {BG_PRESS}; }}
QPushButton:disabled {{ color: {TEXT_DISABLED}; border-color: {BORDER}; }}
QPushButton#primary {{
    background: {ACCENT};
    color: #ffffff;
    border: 1px solid {ACCENT};
}}
QPushButton#primary:hover {{ background: {ACCENT_HOVER}; border-color: {ACCENT_HOVER}; }}
QPushButton#ghost {{
    background: transparent;
    border: 1px solid {BORDER};
    color: {TEXT_SEC};
}}
QPushButton#ghost:hover {{ color: {TEXT}; border-color: {BORDER_LIGHT}; }}
QLineEdit, QSpinBox, QTimeEdit, QKeySequenceEdit, QTextEdit, QPlainTextEdit {{
    background: {BG_INPUT};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: {RADIUS};
    padding: 5px 8px;
    selection-background-color: {ACCENT};
    selection-color: #ffffff;
}}
QLineEdit:focus, QSpinBox:focus, QTimeEdit:focus, QTextEdit:focus, QPlainTextEdit:focus {{
    border: 1px solid {BORDER_LIGHT};
}}
QCheckBox {{
    color: {TEXT};
    spacing: 8px;
    background: transparent;
}}
QCheckBox::indicator {{
    width: 16px; height: 16px;
    border: none;
    background: transparent;
}}
QGroupBox {{
    background: {BG_CARD};
    color: {TEXT_SEC};
    border: 1px solid {BORDER};
    border-radius: {RADIUS};
    margin-top: 14px;
    padding-top: 8px;
    font-size: 8.5pt;
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 10px;
    padding: 0 4px;
    color: {TEXT_SEC};
}}
QListWidget {{
    background: {BG_INPUT};
    border: 1px solid {BORDER};
    border-radius: {RADIUS};
    color: {TEXT};
    padding: 2px;
    outline: none;
}}
QComboBox {{
    background: {BG_INPUT};
    color: {TEXT};
    border: 1px solid {BORDER_LIGHT};
    border-radius: {RADIUS};
    padding: 3px 24px 3px 8px;
}}
QComboBox::drop-down {{
    border: none; width: 22px; background: {BG_CARD};
    border-left: 1px solid {BORDER};
}}
QComboBox QAbstractItemView {{
    background: {BG_CARD}; color: {TEXT};
    border: 1px solid {BORDER};
    selection-background-color: {ACCENT};
    selection-color: #ffffff;
}}
QSpinBox, QTimeEdit {{
    background: {BG_INPUT}; color: {TEXT};
    border: 1px solid {BORDER_LIGHT};
    border-radius: {RADIUS};
}}
QListWidget::item {{ padding: 5px 8px; }}
QListWidget::item:selected {{ background: {BG_PRESS}; color: #fff; }}
QListWidget::item:hover {{ background: {BG_HOVER}; }}
QMenu {{
    background: {BG_PANEL};
    color: {TEXT};
    border: 1px solid {BORDER};
    border-radius: {RADIUS};
    padding: 4px 0;
}}
QMenu::item {{ padding: 6px 24px; }}
QMenu::item:selected {{ background: {BG_HOVER}; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 4px 8px; }}
QToolTip {{
    background: {BG_CARD};
    color: {TEXT};
    border: 1px solid {BORDER_LIGHT};
    padding: 4px 7px;
    font-family: "{FONT}";
    font-size: 8.5pt;
}}
QScrollBar:vertical {{
    background: {BG_INPUT}; width: 9px; margin: 0; border: none;
}}
QScrollBar::handle:vertical {{
    background: {BORDER_LIGHT}; min-height: 28px; margin: 2px 2px;
}}
QScrollBar::handle:vertical:hover {{ background: {TEXT_SEC}; }}
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
    height: 0; background: none; border: none;
}}
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{
    background: transparent;
}}
QScrollBar:horizontal {{
    background: {BG_INPUT}; height: 9px; margin: 0; border: none;
}}
QScrollBar::handle:horizontal {{
    background: {BORDER_LIGHT}; min-width: 28px; margin: 2px 2px;
}}
QScrollBar::handle:horizontal:hover {{ background: {TEXT_SEC}; }}
QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
    width: 0; background: none; border: none;
}}
QScrollBar::add-page:horizontal, QScrollBar::sub-page:horizontal {{
    background: transparent;
}}
QSlider::groove:horizontal {{
    background: {BORDER}; height: 2px;
}}
QSlider::sub-page:horizontal {{ background: {ACCENT}; }}
QSlider::handle:horizontal {{
    background: {TEXT}; width: 10px; height: 10px;
    margin: -4px 0;
}}
"""


def apply_theme(qapp, skin=None, rounded=None, mode=None):
    """应用皮肤、全局主题与字体。mode: 'light' / 'dark'。"""
    from PyQt5.QtGui import QFont, QFontDatabase
    global FONT
    if skin:
        set_skin(skin, mode)
    elif mode in ("light", "dark"):
        set_skin(CURRENT_SKIN, mode)
    if rounded is not None:
        set_rounded(rounded)
    # 优先使用系统自带的微软雅黑 UI，缺失时依次回退，保证中文清晰不毛糙
    try:
        fams = set(QFontDatabase().families())
        for cand in ("Microsoft YaHei UI", "Microsoft YaHei",
                     "Noto Sans SC", "Segoe UI"):
            if cand in fams:
                FONT = cand
                break
    except Exception:
        pass
    f = QFont(FONT, 9)
    qapp.setFont(f)
    qapp.setStyleSheet(build_qss())


STYLE_NAME = "grid"


def _rounded_path(rect, radius):
    from PyQt5.QtGui import QPainterPath
    path = QPainterPath()
    if radius and radius > 0:
        path.addRoundedRect(rect, radius, radius)
    else:
        path.addRect(rect)
    return path


def draw_panel(painter, rect, border_color=None):
    """按当前皮肤绘制面板（每种皮肤有独立的形状/纹理/光影渲染）。"""
    from PyQt5.QtGui import (QColor, QPen, QBrush, QLinearGradient,
                             QRadialGradient)
    from PyQt5.QtCore import QRectF, QPointF, Qt
    style = STYLE_NAME
    skin = SKINS.get(CURRENT_SKIN, SKINS["thinkpad"])
    radius = skin.get("radius", 0) if ROUNDED_ENABLED else 0
    # 先清成透明，避免半透明窗口叠加产生残影/白线
    painter.setCompositionMode(painter.CompositionMode_Source)
    painter.fillRect(rect, Qt.transparent)
    painter.setCompositionMode(painter.CompositionMode_SourceOver)
    r = QRectF(rect.adjusted(0, 0, -1, -1))
    painter.setRenderHint(painter.Antialiasing, bool(radius))
    path = _rounded_path(r, radius)

    if style == "grid":  # ThinkPad：工程网格 + 直角硬边
        painter.fillRect(rect, QColor(BG_PANEL))
        pen = QPen(QColor(GRID_LINE))
        pen.setWidth(1)
        painter.setPen(pen)
        gx = rect.left() + GRID_STEP
        while gx < rect.right():
            painter.drawLine(gx, rect.top() + 1, gx, rect.bottom() - 1)
            gx += GRID_STEP
        gy = rect.top() + GRID_STEP
        while gy < rect.bottom():
            painter.drawLine(rect.left() + 1, gy, rect.right() - 1, gy)
            gy += GRID_STEP
        # 工程图主网格（64px 稍亮/稍深，形成主次层次）
        painter.setPen(QPen(QColor("#d2d7dc" if IS_LIGHT else "#202020"), 1))
        gx = rect.left() + GRID_STEP * 4
        while gx < rect.right():
            painter.drawLine(gx, rect.top() + 1, gx, rect.bottom() - 1)
            gx += GRID_STEP * 4
        gy = rect.top() + GRID_STEP * 4
        while gy < rect.bottom():
            painter.drawLine(rect.left() + 1, gy, rect.right() - 1, gy)
            gy += GRID_STEP * 4
        # 右下角工程斜线区 + 左上/右下直角标记
        painter.save()
        painter.setClipRect(rect.adjusted(1, 1, -2, -2))
        painter.setPen(QPen(QColor(20, 23, 26, 22) if IS_LIGHT else QColor(255, 255, 255, 12), 1))
        bx = rect.right()
        by = rect.bottom()
        for i in range(6):
            off = 14 + i * 10
            painter.drawLine(bx - off, by - 4, bx - 4, by - off)
        painter.setPen(QPen(QColor(ACCENT_HOVER if IS_LIGHT else ACCENT), 1))
        painter.drawLine(rect.left() + 8, rect.bottom() - 8, rect.left() + 26, rect.bottom() - 8)
        painter.drawLine(rect.left() + 8, rect.bottom() - 8, rect.left() + 8, rect.bottom() - 26)
        # 中部注册十字
        cx, cy = rect.center().x(), rect.center().y()
        painter.setPen(QPen(QColor(20, 23, 26, 26) if IS_LIGHT else QColor(255, 255, 255, 18), 1))
        painter.drawLine(cx - 7, cy, cx + 7, cy)
        painter.drawLine(cx, cy - 7, cx, cy + 7)
        painter.restore()
        painter.setPen(QPen(QColor(border_color or BORDER), 2))
        painter.setBrush(Qt.NoBrush)
        painter.drawRect(rect.adjusted(1, 1, -2, -2))
        painter.setPen(QPen(QColor(ACCENT), 3))
        painter.drawLine(rect.left() + 12, rect.top() + 1,
                         rect.left() + 56, rect.top() + 1)
        return

    if style == "glass":  # Apple：玻璃卡片 + 斜向磨砂高光 + 顶部高光 + 底部内阴影
        grad = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomLeft()))
        if IS_LIGHT:
            grad.setColorAt(0.0, QColor("#ffffff"))
            grad.setColorAt(0.55, QColor("#f7f7fa"))
            grad.setColorAt(1.0, QColor("#eef0f4"))
        else:
            grad.setColorAt(0.0, QColor("#2e2e31"))
            grad.setColorAt(0.55, QColor("#252527"))
            grad.setColorAt(1.0, QColor("#1b1b1d"))
        painter.fillPath(path, QBrush(grad))
        painter.save()
        painter.setClipPath(path)
        # 斜向玻璃反射带
        sheen = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        if IS_LIGHT:
            sa = [70, 30, 0, 34, 0, 26]
        else:
            sa = [30, 14, 0, 16, 0, 10]
        for stop, a in zip((0.0, 0.28, 0.44, 0.72, 0.86, 1.0), sa):
            sheen.setColorAt(stop, QColor(255, 255, 255, a))
        painter.fillRect(r, QBrush(sheen))
        # 左上柔白泛光
        bloom = QRadialGradient(QPointF(r.left() + 18, r.top() + 2),
                                max(120, r.width() * 0.45))
        bloom.setColorAt(0.0, QColor(255, 255, 255, 150 if IS_LIGHT else 34))
        bloom.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(r, QBrush(bloom))
        painter.restore()
        # 顶部高光
        painter.setPen(QPen(QColor(255, 255, 255, 220 if IS_LIGHT else 90), 1))
        painter.drawLine(int(r.left() + radius), int(r.top() + 1.5),
                         int(r.right() - radius), int(r.top() + 1.5))
        # 底部内阴影
        painter.setPen(QPen(QColor(0, 0, 0, 26 if IS_LIGHT else 90), 2))
        painter.drawLine(int(r.left() + radius), int(r.bottom() - 2),
                         int(r.right() - radius), int(r.bottom() - 2))
        painter.setPen(QPen(QColor(border_color or ("#c6c6cd" if IS_LIGHT else "#444447")), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        return

    if style == "carbon":  # 小米：碳纤维斜纹 + 橙色能量条 + 圆角卡片
        grad = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        if IS_LIGHT:
            grad.setColorAt(0.0, QColor("#ffffff"))
            grad.setColorAt(0.5, QColor(BG_PANEL))
            grad.setColorAt(1.0, QColor("#ece8e3"))
        else:
            grad.setColorAt(0.0, QColor("#1c1f26"))
            grad.setColorAt(0.5, QColor(BG_PANEL))
            grad.setColorAt(1.0, QColor("#0a0b0e"))
        painter.save()
        painter.setClipPath(path)
        painter.fillRect(r, QBrush(grad))
        # 碳纤维斜纹编织：两个方向交错，形成斜向 twill 纹理
        step = 9
        x0 = int(r.left()) - int(r.height())
        while x0 < r.right():
            if IS_LIGHT:
                c1, c2 = QColor(110, 92, 74, 20), QColor(255, 255, 255, 130)
            else:
                c1, c2 = QColor(255, 255, 255, 18), QColor(0, 0, 0, 55)
            painter.setPen(QPen(c1, 1))
            painter.drawLine(x0, int(r.bottom()), x0 + int(r.height()), int(r.top()))
            painter.setPen(QPen(c2, 1))
            painter.drawLine(x0, int(r.top()), x0 + int(r.height()), int(r.bottom()))
            x0 += step
        # 右下橙色能量环弧
        painter.setBrush(Qt.NoBrush)
        cxr, cyr = r.right() + 6, r.bottom() + 14
        ring_base = 126 if IS_LIGHT else 62
        for i, rad in enumerate((58, 86, 114)):
            painter.setPen(QPen(QColor(232, 93, 4, ring_base - i * 26), 1))
            painter.drawEllipse(QPointF(cxr, cyr), rad, rad)
        # 橙色左上能量光晕
        rg = QRadialGradient(QPointF(r.left() + 26, r.top() + 8), max(120, r.width() * 0.45))
        rg.setColorAt(0.0, QColor(232, 93, 4, 44 if IS_LIGHT else 76))
        rg.setColorAt(0.5, QColor(255, 105, 0, 14 if IS_LIGHT else 20))
        rg.setColorAt(1.0, QColor(255, 105, 0, 0))
        painter.fillRect(r, QBrush(rg))
        # 顶部渐变橙线
        line = QLinearGradient(QPointF(r.left(), 0), QPointF(r.left() + 220, 0))
        line.setColorAt(0.0, QColor(232, 93, 4, 235))
        line.setColorAt(1.0, QColor(232, 93, 4, 0))
        painter.fillRect(QRectF(r.left(), r.top(), 220, 3), QBrush(line))
        # 左侧橙色能量细边
        led = QLinearGradient(QPointF(0, r.top()), QPointF(0, r.bottom()))
        led.setColorAt(0.0, QColor(232, 93, 4, 0))
        led.setColorAt(0.35, QColor(232, 93, 4, 150 if not IS_LIGHT else 110))
        led.setColorAt(0.7, QColor(255, 140, 40, 40))
        led.setColorAt(1.0, QColor(255, 105, 0, 0))
        painter.fillRect(QRectF(r.left(), r.top() + 6, 2, r.height() - 12), QBrush(led))
        painter.restore()
        painter.setRenderHint(painter.Antialiasing, True)
        painter.setPen(QPen(QColor(border_color or BORDER), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        return

    if style == "aurora":  # 华为：深空渐变 + 星环同心弧 + 蓝光描边
        grad = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        if IS_LIGHT:
            grad.setColorAt(0.0, QColor("#ffffff"))
            grad.setColorAt(0.5, QColor(BG_PANEL))
            grad.setColorAt(1.0, QColor("#e4effb"))
        else:
            grad.setColorAt(0.0, QColor("#13243a"))
            grad.setColorAt(0.5, QColor(BG_PANEL))
            grad.setColorAt(1.0, QColor("#050b14"))
        painter.fillPath(path, QBrush(grad))
        painter.save()
        painter.setClipPath(path)
        rg = QRadialGradient(QPointF(r.right() - 6, r.top() + 2),
                             max(r.width(), r.height()) * 0.85)
        rg.setColorAt(0.0, QColor(61, 139, 255, 58 if IS_LIGHT else 110))
        rg.setColorAt(0.35, QColor(61, 139, 255, 20 if IS_LIGHT else 34))
        rg.setColorAt(1.0, QColor(61, 139, 255, 0))
        painter.fillRect(r, QBrush(rg))
        # 斜向极光渐变带（两条交错光带，增加深空层次）
        ribbons = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        ribbons.setColorAt(0.0, QColor(70, 150, 255, 0))
        ribbons.setColorAt(0.18, QColor(70, 170, 255, 38 if IS_LIGHT else 30))
        ribbons.setColorAt(0.30, QColor(70, 150, 255, 0))
        ribbons.setColorAt(0.54, QColor(110, 120, 255, 34 if IS_LIGHT else 26))
        ribbons.setColorAt(0.66, QColor(110, 120, 255, 0))
        ribbons.setColorAt(0.86, QColor(60, 190, 220, 28 if IS_LIGHT else 20))
        ribbons.setColorAt(1.0, QColor(60, 190, 220, 0))
        painter.fillRect(r, QBrush(ribbons))
        # 左下青紫极光晕
        rg3 = QRadialGradient(QPointF(r.left() + 10, r.bottom()),
                              max(140, r.width() * 0.5))
        rg3.setColorAt(0.0, QColor(90, 130, 255, 38 if IS_LIGHT else 46))
        rg3.setColorAt(0.5, QColor(60, 170, 230, 14))
        rg3.setColorAt(1.0, QColor(60, 170, 230, 0))
        painter.fillRect(r, QBrush(rg3))
        painter.setBrush(Qt.NoBrush)
        ring_c = (47, 111, 214) if IS_LIGHT else (130, 185, 255)
        for i in range(5):
            pen = QPen(QColor(ring_c[0], ring_c[1], ring_c[2],
                              (78 - i * 11) if IS_LIGHT else (66 - i * 11)))
            pen.setWidth(1)
            painter.setPen(pen)
            cx = r.right() - 4
            cy = r.top() + 0
            rad = 26 + i * 19
            painter.drawEllipse(QPointF(cx, cy), rad, rad)
        # 散落星点
        painter.setPen(Qt.NoPen)
        stars = [(0.12, 0.34, 1.4), (0.26, 0.18, 1.1), (0.42, 0.52, 1.0),
                 (0.62, 0.24, 1.3), (0.78, 0.62, 1.0), (0.20, 0.74, 1.2)]
        for fx, fy, sr in stars:
            painter.setBrush(QColor(60, 110, 190, 120) if IS_LIGHT else QColor(190, 220, 255, 120))
            painter.drawEllipse(QPointF(r.left() + r.width() * fx,
                                        r.top() + r.height() * fy), sr, sr)
        # 底部蓝色极光线
        line = QLinearGradient(QPointF(r.left(), 0), QPointF(r.right(), 0))
        lc = QColor(47, 111, 214) if IS_LIGHT else QColor(61, 139, 255)
        line.setColorAt(0.0, QColor(lc.red(), lc.green(), lc.blue(), 0))
        line.setColorAt(0.45, QColor(lc.red(), lc.green(), lc.blue(), 200))
        line.setColorAt(1.0, QColor(lc.red(), lc.green(), lc.blue(), 0))
        painter.fillRect(QRectF(r.left() + 8, r.bottom() - 2, r.width() - 16, 2),
                         QBrush(line))
        painter.restore()
        painter.setRenderHint(painter.Antialiasing, True)
        painter.setPen(QPen(QColor(border_color or BORDER), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        return

    if style == "xperia":  # Sony：金属拉丝渐变 + 冷银/青灰描边 + 克制的光晕
        grad = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomLeft()))
        if IS_LIGHT:
            grad.setColorAt(0.0, QColor("#ffffff"))
            grad.setColorAt(0.42, QColor("#f4f5f6"))
            grad.setColorAt(1.0, QColor("#e7e9eb"))
        else:
            grad.setColorAt(0.0, QColor("#181b1e"))
            grad.setColorAt(0.42, QColor("#121517"))
            grad.setColorAt(1.0, QColor("#0c0e0f"))
        painter.save()
        painter.setClipPath(path)
        painter.fillRect(r, QBrush(grad))
        # 细腻横向拉丝金属纹 + 纵向微纹，形成金属拉丝质感
        for y in range(int(r.top()) + 2, int(r.bottom()), 2):
            a = (10 if (y // 2) % 2 == 0 else 4) if IS_LIGHT else (15 if (y // 2) % 2 == 0 else 6)
            lc = QColor(30, 36, 40, a) if IS_LIGHT else QColor(255, 255, 255, a)
            painter.setPen(QPen(lc, 1))
            painter.drawLine(int(r.left()) + 1, y, int(r.right()) - 1, y)
        for x in range(int(r.left()) + 4, int(r.right()), 6):
            painter.setPen(QPen(QColor(0, 0, 0, 8 if IS_LIGHT else 18), 1))
            painter.drawLine(x, int(r.top()) + 1, x, int(r.bottom()) - 1)
        # 斜向抛光高光带（金属反光）
        polish = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        polish.setColorAt(0.0, QColor(255, 255, 255, 0))
        polish.setColorAt(0.34, QColor(255, 255, 255, 0))
        polish.setColorAt(0.44, QColor(255, 255, 255, 90 if IS_LIGHT else 30))
        polish.setColorAt(0.52, QColor(255, 255, 255, 0))
        polish.setColorAt(0.74, QColor(255, 255, 255, 52 if IS_LIGHT else 18))
        polish.setColorAt(0.82, QColor(255, 255, 255, 0))
        painter.fillRect(r, QBrush(polish))
        # 右上冷银青光
        rg = QRadialGradient(QPointF(r.right() - 10, r.top() + 4),
                             max(r.width(), r.height()) * 0.7)
        rg.setColorAt(0.0, QColor(63, 127, 140, 38 if IS_LIGHT else 68))
        rg.setColorAt(0.38, QColor(63, 127, 140, 12 if IS_LIGHT else 18))
        rg.setColorAt(1.0, QColor(63, 127, 140, 0))
        painter.fillRect(r, QBrush(rg))
        # 顶部银线 + 左上短青灰强调线
        top = QLinearGradient(QPointF(r.left(), 0), QPointF(r.right(), 0))
        if IS_LIGHT:
            top.setColorAt(0.0, QColor(30, 40, 46, 70))
            top.setColorAt(0.5, QColor(30, 40, 46, 28))
            top.setColorAt(1.0, QColor(30, 40, 46, 0))
        else:
            top.setColorAt(0.0, QColor(210, 220, 226, 125))
            top.setColorAt(0.5, QColor(210, 220, 226, 55))
            top.setColorAt(1.0, QColor(210, 220, 226, 0))
        painter.fillRect(QRectF(r.left(), r.top() + 1, r.width(), 1), QBrush(top))
        acc = QLinearGradient(QPointF(r.left() + 10, 0), QPointF(r.left() + 86, 0))
        ac = (63, 127, 140) if IS_LIGHT else (127, 182, 194)
        acc.setColorAt(0.0, QColor(ac[0], ac[1], ac[2], 220))
        acc.setColorAt(1.0, QColor(ac[0], ac[1], ac[2], 0))
        painter.fillRect(QRectF(r.left() + 10, r.top() + 1, 76, 2), QBrush(acc))
        # 底部内阴影，压出金属边缘厚度
        bot = QLinearGradient(QPointF(r.left(), r.bottom() - 10),
                              QPointF(r.left(), r.bottom()))
        bot.setColorAt(0.0, QColor(0, 0, 0, 0))
        bot.setColorAt(1.0, QColor(0, 0, 0, 22 if IS_LIGHT else 90))
        painter.fillRect(QRectF(r.left(), r.bottom() - 10, r.width(), 10), QBrush(bot))
        # 右下角银色金属切角标记
        painter.setPen(QPen(QColor(40, 50, 56, 95) if IS_LIGHT else QColor(200, 210, 216, 130), 1))
        painter.drawLine(int(r.right() - 18), int(r.bottom() - 5),
                         int(r.right() - 5), int(r.bottom() - 5))
        painter.drawLine(int(r.right() - 5), int(r.bottom() - 18),
                         int(r.right() - 5), int(r.bottom() - 5))
        painter.restore()
        painter.setRenderHint(painter.Antialiasing, bool(radius))
        painter.setPen(QPen(QColor(border_color or ("#b9bec2" if IS_LIGHT else "#3b4247")), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        return

    if style == "xpeng":  # 小鹏未来：智能座舱 HUD 光切 + 六边形能量核 + 青玉/冰银双版本
        cyan = (14, 158, 151) if IS_LIGHT else (47, 208, 197)
        grad = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        if IS_LIGHT:
            grad.setColorAt(0.0, QColor("#ffffff"))
            grad.setColorAt(0.46, QColor(BG_PANEL))
            grad.setColorAt(1.0, QColor("#dfecee"))
        else:
            grad.setColorAt(0.0, QColor("#12252e"))
            grad.setColorAt(0.46, QColor(BG_PANEL))
            grad.setColorAt(1.0, QColor("#050a0e"))
        painter.save()
        painter.setClipPath(path)
        painter.fillRect(r, QBrush(grad))
        # HUD 细扫描线
        scan = QColor(14, 80, 84, 10) if IS_LIGHT else QColor(110, 230, 220, 9)
        painter.setPen(QPen(scan, 1))
        for y in range(int(r.top()) + 3, int(r.bottom()), 4):
            painter.drawLine(int(r.left()) + 1, y, int(r.right()) - 1, y)
        # 左上青玉能量光
        rg = QRadialGradient(QPointF(r.left() + r.width() * 0.14, r.top() + 2),
                             max(170, r.width() * 0.62))
        rg.setColorAt(0.0, QColor(cyan[0], cyan[1], cyan[2], 34 if IS_LIGHT else 72))
        rg.setColorAt(0.45, QColor(cyan[0], cyan[1], cyan[2], 10 if IS_LIGHT else 24))
        rg.setColorAt(1.0, QColor(cyan[0], cyan[1], cyan[2], 0))
        painter.fillRect(r, QBrush(rg))
        # 右下冷银/深青柔光
        rg2 = QRadialGradient(QPointF(r.right() - 6, r.bottom()),
                              max(150, r.width() * 0.5))
        if IS_LIGHT:
            rg2.setColorAt(0.0, QColor(70, 130, 140, 28))
            rg2.setColorAt(1.0, QColor(70, 130, 140, 0))
        else:
            rg2.setColorAt(0.0, QColor(60, 150, 170, 40))
            rg2.setColorAt(1.0, QColor(60, 150, 170, 0))
        painter.fillRect(r, QBrush(rg2))
        # 斜向光切（两道锐利未来感光带）
        cut = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        cut.setColorAt(0.0, QColor(255, 255, 255, 0))
        cut.setColorAt(0.26, QColor(255, 255, 255, 58 if IS_LIGHT else 16))
        cut.setColorAt(0.32, QColor(255, 255, 255, 0))
        cut.setColorAt(0.62, QColor(cyan[0], cyan[1], cyan[2], 18 if IS_LIGHT else 16))
        cut.setColorAt(0.70, QColor(cyan[0], cyan[1], cyan[2], 0))
        cut.setColorAt(1.0, QColor(cyan[0], cyan[1], cyan[2], 0))
        painter.fillRect(r, QBrush(cut))
        # 右侧 HUD 六边形能量核（双层轮廓）
        import math
        hx = r.right() - 62
        hy = r.top() + r.height() * 0.5
        for rad, alpha in ((38, 82 if IS_LIGHT else 92), (23, 48 if IS_LIGHT else 62)):
            pts = []
            for k in range(7):
                ang = -math.pi / 2 + k * math.pi / 3
                pts.append((hx + rad * 0.92 * math.cos(ang),
                            hy + rad * math.sin(ang)))
            painter.setPen(QPen(QColor(cyan[0], cyan[1], cyan[2], alpha), 1))
            painter.setBrush(Qt.NoBrush)
            for k in range(6):
                painter.drawLine(QPointF(*pts[k]), QPointF(*pts[k + 1]))
        # 六边形中心光点
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(cyan[0], cyan[1], cyan[2], 130 if IS_LIGHT else 170))
        painter.drawEllipse(QPointF(hx, hy), 3, 3)
        # 左侧科技折角箭头
        painter.setPen(QPen(QColor(cyan[0], cyan[1], cyan[2], 120 if IS_LIGHT else 105), 1))
        for i in range(4):
            ox = r.left() + 18 + i * 14
            painter.drawLine(ox, r.top() + 14, ox + 9, r.top() + 23)
            painter.drawLine(ox + 9, r.top() + 23, ox, r.top() + 32)
        # 顶部青玉光带 + 底部能量线
        top = QLinearGradient(QPointF(r.left(), 0), QPointF(r.right(), 0))
        top.setColorAt(0.0, QColor(cyan[0], cyan[1], cyan[2], 0))
        top.setColorAt(0.18, QColor(cyan[0], cyan[1], cyan[2], 230))
        top.setColorAt(0.62, QColor(cyan[0], cyan[1], cyan[2], 110))
        top.setColorAt(1.0, QColor(cyan[0], cyan[1], cyan[2], 0))
        painter.fillRect(QRectF(r.left(), r.top(), r.width(), 2), QBrush(top))
        bot = QLinearGradient(QPointF(r.left(), 0), QPointF(r.right(), 0))
        bot.setColorAt(0.0, QColor(cyan[0], cyan[1], cyan[2], 0))
        bot.setColorAt(0.5, QColor(cyan[0], cyan[1], cyan[2], 130 if IS_LIGHT else 160))
        bot.setColorAt(1.0, QColor(cyan[0], cyan[1], cyan[2], 0))
        painter.fillRect(QRectF(r.left() + 10, r.bottom() - 2, r.width() - 20, 1.5),
                         QBrush(bot))
        # 右上 / 左下 HUD 定位角标
        painter.setPen(QPen(QColor(cyan[0], cyan[1], cyan[2], 120), 1))
        painter.drawLine(int(r.right() - 20), int(r.bottom() - 7),
                         int(r.right() - 7), int(r.bottom() - 7))
        painter.drawLine(int(r.right() - 7), int(r.bottom() - 20),
                         int(r.right() - 7), int(r.bottom() - 7))
        painter.restore()
        painter.setRenderHint(painter.Antialiasing, bool(radius))
        painter.setPen(QPen(QColor(border_color or BORDER), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        return

    if style == "origin":  # vivo OriginOS：暮光紫蓝渐变 + 双色柔光 + 细光带
        grad = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        if IS_LIGHT:
            grad.setColorAt(0.0, QColor("#ffffff"))
            grad.setColorAt(0.45, QColor("#f5f4fc"))
            grad.setColorAt(1.0, QColor("#e9e8f7"))
        else:
            grad.setColorAt(0.0, QColor("#171e3b"))
            grad.setColorAt(0.45, QColor("#10142a"))
            grad.setColorAt(1.0, QColor("#090b16"))
        painter.save()
        painter.setClipPath(path)
        painter.fillRect(r, QBrush(grad))
        # 左上暮紫柔光
        rg = QRadialGradient(QPointF(r.left() + 30, r.top() + 6),
                             max(170, r.width() * 0.62))
        rg.setColorAt(0.0, QColor(97, 92, 224, 42 if IS_LIGHT else 68))
        rg.setColorAt(0.42, QColor(97, 92, 224, 14 if IS_LIGHT else 22))
        rg.setColorAt(1.0, QColor(97, 92, 224, 0))
        painter.fillRect(r, QBrush(rg))
        # 右下青蓝柔光
        rg2 = QRadialGradient(QPointF(r.right() - 4, r.bottom()),
                              max(150, r.width() * 0.5))
        rg2.setColorAt(0.0, QColor(76, 170, 220, 30 if IS_LIGHT else 38))
        rg2.setColorAt(0.5, QColor(76, 170, 220, 8 if IS_LIGHT else 10))
        rg2.setColorAt(1.0, QColor(76, 170, 220, 0))
        painter.fillRect(r, QBrush(rg2))
        # OriginOS 原子光环：右下角同心弧线
        painter.setBrush(Qt.NoBrush)
        cx, cy = r.right() + 8, r.bottom() + 12
        for i in range(4):
            painter.setPen(QPen(QColor(97, 92, 224, 76 - i * 15) if IS_LIGHT
                                else QColor(126, 140, 255, 64 - i * 13), 1))
            rad = 46 + i * 28
            painter.drawEllipse(QPointF(cx, cy), rad, rad)
        # 斜向宽光幕
        veil = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        veil.setColorAt(0.0, QColor(97, 92, 224, 0))
        veil.setColorAt(0.34, QColor(97, 92, 224, 26 if IS_LIGHT else 26))
        veil.setColorAt(0.52, QColor(108, 158, 255, 12 if IS_LIGHT else 10))
        veil.setColorAt(0.68, QColor(76, 170, 220, 0))
        veil.setColorAt(1.0, QColor(76, 170, 220, 0))
        painter.fillRect(r, QBrush(veil))
        # 顶部紫→青渐变细光带
        beam = QLinearGradient(QPointF(r.left() + 12, 0),
                               QPointF(r.right() - 12, 0))
        if IS_LIGHT:
            beam.setColorAt(0.0, QColor(97, 92, 224, 0))
            beam.setColorAt(0.28, QColor(97, 92, 224, 200))
            beam.setColorAt(0.68, QColor(80, 140, 230, 160))
            beam.setColorAt(1.0, QColor(76, 170, 220, 0))
        else:
            beam.setColorAt(0.0, QColor(126, 123, 255, 0))
            beam.setColorAt(0.28, QColor(126, 123, 255, 190))
            beam.setColorAt(0.68, QColor(108, 158, 255, 150))
            beam.setColorAt(1.0, QColor(76, 201, 240, 0))
        painter.fillRect(QRectF(r.left() + 12, r.top(), r.width() - 24, 2),
                         QBrush(beam))
        # 底部柔光收边
        bg2 = QLinearGradient(QPointF(r.left(), 0), QPointF(r.right(), 0))
        bg2.setColorAt(0.0, QColor(97, 92, 224, 0))
        bg2.setColorAt(0.5, QColor(97, 92, 224, 90 if IS_LIGHT else 56))
        bg2.setColorAt(1.0, QColor(76, 170, 220, 0))
        painter.fillRect(QRectF(r.left() + 10, r.bottom() - 1, r.width() - 20, 1),
                         QBrush(bg2))
        painter.restore()
        painter.setRenderHint(painter.Antialiasing, bool(radius))
        painter.setPen(QPen(QColor(border_color or ("#c3c0dd" if IS_LIGHT else "#303a63")), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        return

    painter.fillRect(rect, QColor(BG_PANEL))
    painter.setPen(QPen(QColor(border_color or BORDER), 1))
    painter.drawRect(rect.adjusted(0, 0, -1, -1))


def draw_bar(painter, rect):
    """工具条背景：随皮肤改变形状、描边、高光与底部能量线。"""
    from PyQt5.QtGui import (QColor, QPen, QBrush, QLinearGradient,
                             QRadialGradient)
    from PyQt5.QtCore import QRectF, Qt, QPointF
    style = STYLE_NAME
    skin = SKINS.get(CURRENT_SKIN, SKINS["thinkpad"])
    radius = skin.get("radius", 0) if ROUNDED_ENABLED else 0
    painter.setCompositionMode(painter.CompositionMode_Source)
    painter.fillRect(rect, Qt.transparent)
    painter.setCompositionMode(painter.CompositionMode_SourceOver)
    painter.setRenderHint(painter.Antialiasing, bool(radius))
    r = QRectF(rect.adjusted(0, 0, -1, -1))
    if style == "grid":
        painter.fillRect(rect, QColor(BG_PANEL))
        # 细微工程竖刻度，与面板网格呼应
        painter.setPen(QPen(QColor(20, 23, 26, 14) if IS_LIGHT else QColor(255, 255, 255, 10), 1))
        gx = rect.left() + 20
        while gx < rect.right():
            painter.drawLine(gx, rect.top() + 4, gx, rect.bottom() - 4)
            gx += 20
        painter.setPen(QPen(QColor(BORDER), 1))
        painter.drawRect(r)
        painter.setPen(QPen(QColor(ACCENT), 2))
        painter.drawLine(rect.left(), rect.top() + 1, rect.right(), rect.top() + 1)
        # 右下角工程斜纹装饰
        painter.setPen(QPen(QColor(20, 23, 26, 22) if IS_LIGHT else QColor(255, 255, 255, 18), 1))
        by = rect.bottom() - 3
        for i in range(4):
            off = 10 + i * 7
            painter.drawLine(rect.right() - off - 6, by, rect.right() - 6, by - off)
        return
    path = _rounded_path(r, min(radius + 4, rect.height() // 2) if radius else 0)
    if style == "glass":
        grad = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomLeft()))
        if IS_LIGHT:
            grad.setColorAt(0.0, QColor("#fbfbfd"))
            grad.setColorAt(1.0, QColor("#edeef3"))
        else:
            grad.setColorAt(0.0, QColor("#2f2f32"))
            grad.setColorAt(1.0, QColor("#1f1f21"))
        painter.save()
        painter.setClipPath(path)
        painter.fillRect(r, QBrush(grad))
        # 玻璃斜向反光
        sheen = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        if IS_LIGHT:
            sa = (110, 30, 0, 42, 0)
        else:
            sa = (32, 14, 0, 16, 0)
        for stop, a in zip((0.0, 0.30, 0.48, 0.76, 1.0), sa):
            sheen.setColorAt(stop, QColor(255, 255, 255, a))
        painter.fillRect(r, QBrush(sheen))
        # 左上柔白泛光
        bloom = QRadialGradient(QPointF(r.left() + 16, r.top()),
                                max(100, r.width() * 0.35))
        bloom.setColorAt(0.0, QColor(255, 255, 255, 170 if IS_LIGHT else 36))
        bloom.setColorAt(1.0, QColor(255, 255, 255, 0))
        painter.fillRect(r, QBrush(bloom))
        painter.restore()
        painter.setPen(QPen(QColor(255, 255, 255, 230 if IS_LIGHT else 90), 1))
        painter.drawLine(int(r.left() + radius), int(r.top() + 1),
                         int(r.right() - radius), int(r.top() + 1))
        painter.setPen(QPen(QColor(0, 0, 0, 22 if IS_LIGHT else 90), 1))
        painter.drawLine(int(r.left() + radius), int(r.bottom() - 1),
                         int(r.right() - radius), int(r.bottom() - 1))
        painter.setPen(QPen(QColor("#c6c6cd" if IS_LIGHT else "#444447"), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
    elif style == "carbon":
        grad = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomLeft()))
        if IS_LIGHT:
            grad.setColorAt(0.0, QColor("#ffffff"))
            grad.setColorAt(1.0, QColor("#efebe6"))
        else:
            grad.setColorAt(0.0, QColor("#1d2027"))
            grad.setColorAt(1.0, QColor("#121419"))
        painter.save()
        painter.setClipPath(path)
        painter.fillRect(r, QBrush(grad))
        # 碳纤维编织斜纹
        x0 = int(r.left()) - int(r.height())
        while x0 < r.right():
            if IS_LIGHT:
                c1, c2 = QColor(110, 92, 74, 18), QColor(255, 255, 255, 120)
            else:
                c1, c2 = QColor(255, 255, 255, 16), QColor(0, 0, 0, 48)
            painter.setPen(QPen(c1, 1))
            painter.drawLine(x0, int(r.bottom()), x0 + int(r.height()), int(r.top()))
            painter.setPen(QPen(c2, 1))
            painter.drawLine(x0, int(r.top()), x0 + int(r.height()), int(r.bottom()))
            x0 += 9
        # 右侧橙色能量光晕
        rg = QRadialGradient(QPointF(r.right() - 30, r.top() + r.height() * 0.4),
                             max(120, r.width() * 0.24))
        rg.setColorAt(0.0, QColor(232, 93, 4, 26 if IS_LIGHT else 34))
        rg.setColorAt(1.0, QColor(232, 93, 4, 0))
        painter.fillRect(r, QBrush(rg))
        painter.restore()
        line = QLinearGradient(QPointF(r.left(), 0), QPointF(r.left() + 180, 0))
        line.setColorAt(0.0, QColor(232, 93, 4, 240))
        line.setColorAt(1.0, QColor(232, 93, 4, 0))
        painter.fillRect(QRectF(r.left() + 4, r.bottom() - 2, 180, 2), QBrush(line))
        painter.setPen(QPen(QColor(BORDER), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
    elif style == "aurora":
        grad = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        if IS_LIGHT:
            grad.setColorAt(0.0, QColor("#ffffff"))
            grad.setColorAt(1.0, QColor("#e8f1fd"))
        else:
            grad.setColorAt(0.0, QColor("#152a44"))
            grad.setColorAt(1.0, QColor("#0b1626"))
        painter.save()
        painter.setClipPath(path)
        painter.fillRect(r, QBrush(grad))
        # 斜向极光带
        ribbons = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        ribbons.setColorAt(0.0, QColor(70, 170, 255, 0))
        ribbons.setColorAt(0.22, QColor(70, 170, 255, 42 if IS_LIGHT else 32))
        ribbons.setColorAt(0.34, QColor(70, 170, 255, 0))
        ribbons.setColorAt(0.62, QColor(110, 120, 255, 36 if IS_LIGHT else 28))
        ribbons.setColorAt(0.74, QColor(110, 120, 255, 0))
        ribbons.setColorAt(1.0, QColor(60, 200, 220, 0))
        painter.fillRect(r, QBrush(ribbons))
        # 右侧星环弧
        painter.setBrush(Qt.NoBrush)
        cx, cy = r.left() + 34, r.top() - 16
        for i in range(4):
            painter.setPen(QPen(QColor(47, 111, 214, 78 - i * 13) if IS_LIGHT
                                else QColor(130, 185, 255, 68 - i * 12), 1))
            rad = 26 + i * 17
            painter.drawEllipse(QPointF(cx, cy), rad, rad)
        # 星点
        painter.setPen(Qt.NoPen)
        painter.setBrush(QColor(60, 110, 190, 120) if IS_LIGHT else QColor(190, 220, 255, 110))
        for fx in (0.14, 0.28, 0.41, 0.57):
            painter.drawEllipse(QPointF(r.left() + r.width() * fx,
                                        r.top() + r.height() * (0.3 if int(fx * 100) % 2 else 0.68)),
                                        1, 1)
        painter.restore()
        bc = QColor(47, 111, 214) if IS_LIGHT else QColor(61, 139, 255)
        painter.setPen(QPen(QColor(bc.red(), bc.green(), bc.blue(), 150), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
        painter.setPen(QPen(QColor(bc.red(), bc.green(), bc.blue(), 170), 1))
        painter.drawLine(int(r.left() + radius), int(r.bottom() - 1),
                         int(r.right() - radius), int(r.bottom() - 1))
    elif style == "xperia":
        grad = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomLeft()))
        if IS_LIGHT:
            grad.setColorAt(0.0, QColor("#ffffff"))
            grad.setColorAt(0.5, QColor("#f2f3f4"))
            grad.setColorAt(1.0, QColor("#e5e7e9"))
        else:
            grad.setColorAt(0.0, QColor("#25292d"))
            grad.setColorAt(0.5, QColor("#181b1e"))
            grad.setColorAt(1.0, QColor("#111315"))
        painter.save()
        painter.setClipPath(path)
        painter.fillRect(r, QBrush(grad))
        # 拉丝纹理 + 纵向微纹
        for y in range(int(r.top()) + 2, int(r.bottom()), 2):
            a = (9 if (y // 2) % 2 == 0 else 4) if IS_LIGHT else (13 if (y // 2) % 2 == 0 else 5)
            lc = QColor(30, 36, 40, a) if IS_LIGHT else QColor(255, 255, 255, a)
            painter.setPen(QPen(lc, 1))
            painter.drawLine(int(r.left()) + 1, y, int(r.right()) - 1, y)
        for x in range(int(r.left()) + 4, int(r.right()), 8):
            painter.setPen(QPen(QColor(0, 0, 0, 7 if IS_LIGHT else 18), 1))
            painter.drawLine(x, int(r.top()) + 1, x, int(r.bottom()) - 1)
        # 金属斜向抛光高光
        polish = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        polish.setColorAt(0.0, QColor(255, 255, 255, 0))
        polish.setColorAt(0.34, QColor(255, 255, 255, 0))
        polish.setColorAt(0.44, QColor(255, 255, 255, 85 if IS_LIGHT else 30))
        polish.setColorAt(0.54, QColor(255, 255, 255, 0))
        painter.fillRect(r, QBrush(polish))
        # 右侧冷银青光
        rg = QRadialGradient(QPointF(r.right() - 12, r.top()),
                             max(120, r.width() * 0.42))
        rg.setColorAt(0.0, QColor(63, 127, 140, 30 if IS_LIGHT else 56))
        rg.setColorAt(1.0, QColor(63, 127, 140, 0))
        painter.fillRect(r, QBrush(rg))
        # 顶部银线
        top = QLinearGradient(QPointF(r.left(), 0), QPointF(r.right(), 0))
        if IS_LIGHT:
            top.setColorAt(0.0, QColor(30, 40, 46, 75))
            top.setColorAt(0.55, QColor(30, 40, 46, 28))
            top.setColorAt(1.0, QColor(30, 40, 46, 0))
        else:
            top.setColorAt(0.0, QColor(220, 230, 235, 130))
            top.setColorAt(0.55, QColor(220, 230, 235, 48))
            top.setColorAt(1.0, QColor(220, 230, 235, 0))
        painter.fillRect(QRectF(r.left(), r.top() + 1, r.width(), 1), QBrush(top))
        # 底部青灰能量线
        bot = QLinearGradient(QPointF(r.left(), 0), QPointF(r.right(), 0))
        ec = (63, 127, 140) if IS_LIGHT else (127, 182, 194)
        bot.setColorAt(0.0, QColor(ec[0], ec[1], ec[2], 0))
        bot.setColorAt(0.22, QColor(ec[0], ec[1], ec[2], 200 if IS_LIGHT else 170))
        bot.setColorAt(0.62, QColor(ec[0], ec[1], ec[2], 36))
        bot.setColorAt(1.0, QColor(ec[0], ec[1], ec[2], 0))
        painter.fillRect(QRectF(r.left(), r.bottom() - 1, r.width(), 1.5),
                         QBrush(bot))
        # 右下银色切角标记
        painter.setPen(QPen(QColor(40, 50, 56, 95) if IS_LIGHT else QColor(200, 210, 216, 120), 1))
        painter.drawLine(int(r.right() - 16), int(r.bottom() - 5),
                         int(r.right() - 5), int(r.bottom() - 5))
        painter.drawLine(int(r.right() - 5), int(r.bottom() - 16),
                         int(r.right() - 5), int(r.bottom() - 5))
        painter.restore()
        painter.setRenderHint(painter.Antialiasing, bool(radius))
        painter.setPen(QPen(QColor(BORDER if IS_LIGHT else "#3c4348"), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
    elif style == "xpeng":
        cyan = (14, 158, 151) if IS_LIGHT else (47, 208, 197)
        grad = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomLeft()))
        if IS_LIGHT:
            grad.setColorAt(0.0, QColor("#ffffff"))
            grad.setColorAt(1.0, QColor("#e4eff0"))
        else:
            grad.setColorAt(0.0, QColor("#152731"))
            grad.setColorAt(1.0, QColor("#0a1015"))
        painter.save()
        painter.setClipPath(path)
        painter.fillRect(r, QBrush(grad))
        # HUD 扫描线
        scan = QColor(14, 80, 84, 10) if IS_LIGHT else QColor(110, 230, 220, 9)
        painter.setPen(QPen(scan, 1))
        for y in range(int(r.top()) + 3, int(r.bottom()), 4):
            painter.drawLine(int(r.left()) + 1, y, int(r.right()) - 1, y)
        # 左侧青玉柔光
        rg = QRadialGradient(QPointF(r.left() + 24, r.top()),
                             max(120, r.width() * 0.42))
        rg.setColorAt(0.0, QColor(cyan[0], cyan[1], cyan[2], 30 if IS_LIGHT else 56))
        rg.setColorAt(1.0, QColor(cyan[0], cyan[1], cyan[2], 0))
        painter.fillRect(r, QBrush(rg))
        # 右侧科技折角箭头
        painter.setPen(QPen(QColor(cyan[0], cyan[1], cyan[2], 125 if IS_LIGHT else 105), 1))
        cy_mid = r.top() + r.height() * 0.5
        for i in range(3):
            ox = r.right() - 24 - i * 14
            painter.drawLine(ox, int(cy_mid - 9), ox + 9, int(cy_mid))
            painter.drawLine(ox + 9, int(cy_mid), ox, int(cy_mid + 9))
        # 斜向光切高光
        gl = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        gl.setColorAt(0.0, QColor(255, 255, 255, 0))
        gl.setColorAt(0.30, QColor(255, 255, 255, 90 if IS_LIGHT else 18))
        gl.setColorAt(0.42, QColor(255, 255, 255, 0))
        gl.setColorAt(0.66, QColor(cyan[0], cyan[1], cyan[2], 22 if IS_LIGHT else 18))
        gl.setColorAt(0.76, QColor(cyan[0], cyan[1], cyan[2], 0))
        gl.setColorAt(1.0, QColor(cyan[0], cyan[1], cyan[2], 0))
        painter.fillRect(r, QBrush(gl))
        # 顶部青玉线 + 底部能量线
        top = QLinearGradient(QPointF(r.left(), 0), QPointF(r.right(), 0))
        top.setColorAt(0.0, QColor(cyan[0], cyan[1], cyan[2], 0))
        top.setColorAt(0.18, QColor(cyan[0], cyan[1], cyan[2], 220))
        top.setColorAt(0.62, QColor(cyan[0], cyan[1], cyan[2], 90))
        top.setColorAt(1.0, QColor(cyan[0], cyan[1], cyan[2], 0))
        painter.fillRect(QRectF(r.left(), r.top(), r.width(), 1.5), QBrush(top))
        line = QLinearGradient(QPointF(r.left(), 0), QPointF(r.right(), 0))
        line.setColorAt(0.0, QColor(cyan[0], cyan[1], cyan[2], 0))
        line.setColorAt(0.35, QColor(cyan[0], cyan[1], cyan[2], 130 if IS_LIGHT else 190))
        line.setColorAt(0.75, QColor(cyan[0], cyan[1], cyan[2], 55 if IS_LIGHT else 90))
        line.setColorAt(1.0, QColor(cyan[0], cyan[1], cyan[2], 0))
        painter.fillRect(QRectF(r.left() + 4, r.bottom() - 1.5, r.width() - 8, 1.5),
                         QBrush(line))
        # 右下 HUD 定位角标
        painter.setPen(QPen(QColor(cyan[0], cyan[1], cyan[2], 120), 1))
        painter.drawLine(int(r.right() - 16), int(r.bottom() - 6),
                         int(r.right() - 6), int(r.bottom() - 6))
        painter.drawLine(int(r.right() - 6), int(r.bottom() - 16),
                         int(r.right() - 6), int(r.bottom() - 6))
        painter.restore()
        painter.setRenderHint(painter.Antialiasing, bool(radius))
        painter.setPen(QPen(QColor(BORDER), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
    elif style == "origin":
        grad = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        if IS_LIGHT:
            grad.setColorAt(0.0, QColor("#ffffff"))
            grad.setColorAt(0.5, QColor("#f3f2fb"))
            grad.setColorAt(1.0, QColor("#e5e4f5"))
        else:
            grad.setColorAt(0.0, QColor("#202751"))
            grad.setColorAt(0.5, QColor("#151a32"))
            grad.setColorAt(1.0, QColor("#0e1121"))
        painter.save()
        painter.setClipPath(path)
        painter.fillRect(r, QBrush(grad))
        rg = QRadialGradient(QPointF(r.left() + 24, r.top()),
                             max(110, r.width() * 0.4))
        rg.setColorAt(0.0, QColor(97, 92, 224, 40 if IS_LIGHT else 64))
        rg.setColorAt(1.0, QColor(97, 92, 224, 0))
        painter.fillRect(r, QBrush(rg))
        rg2 = QRadialGradient(QPointF(r.right() - 8, r.bottom()),
                              max(100, r.width() * 0.34))
        rg2.setColorAt(0.0, QColor(76, 170, 220, 28 if IS_LIGHT else 32))
        rg2.setColorAt(1.0, QColor(76, 170, 220, 0))
        painter.fillRect(r, QBrush(rg2))
        # 右侧原子光环弧线
        painter.setBrush(Qt.NoBrush)
        cx, cy = r.right() - 26, r.top() + 6
        for i in range(3):
            painter.setPen(QPen(QColor(97, 92, 224, 76 - i * 16) if IS_LIGHT
                                else QColor(126, 140, 255, 66 - i * 14), 1))
            rad = 22 + i * 19
            painter.drawEllipse(QPointF(cx, cy), rad, rad)
        # 斜向宽光幕
        veil = QLinearGradient(QPointF(r.topLeft()), QPointF(r.bottomRight()))
        veil.setColorAt(0.0, QColor(97, 92, 224, 0))
        veil.setColorAt(0.32, QColor(97, 92, 224, 28 if IS_LIGHT else 30))
        veil.setColorAt(0.50, QColor(108, 158, 255, 12 if IS_LIGHT else 10))
        veil.setColorAt(0.66, QColor(76, 170, 220, 0))
        veil.setColorAt(1.0, QColor(76, 170, 220, 0))
        painter.fillRect(r, QBrush(veil))
        beam = QLinearGradient(QPointF(r.left(), 0), QPointF(r.right(), 0))
        if IS_LIGHT:
            beam.setColorAt(0.0, QColor(97, 92, 224, 0))
            beam.setColorAt(0.3, QColor(97, 92, 224, 200))
            beam.setColorAt(0.7, QColor(80, 140, 230, 150))
            beam.setColorAt(1.0, QColor(76, 170, 220, 0))
        else:
            beam.setColorAt(0.0, QColor(126, 123, 255, 0))
            beam.setColorAt(0.3, QColor(126, 123, 255, 200))
            beam.setColorAt(0.7, QColor(108, 158, 255, 150))
            beam.setColorAt(1.0, QColor(76, 201, 240, 0))
        painter.fillRect(QRectF(r.left() + 4, r.bottom() - 1.5, r.width() - 8, 1.5),
                         QBrush(beam))
        painter.restore()
        painter.setRenderHint(painter.Antialiasing, bool(radius))
        painter.setPen(QPen(QColor(BORDER), 1))
        painter.setBrush(Qt.NoBrush)
        painter.drawPath(path)
    else:
        painter.fillRect(rect, QColor(BG_PANEL))


SNAP_DIST = 14


def _is_snappable(w):
    from PyQt5.QtCore import Qt
    if not w.isVisible():
        return False
    if (w.windowFlags() & Qt.WindowType_Mask) in (Qt.Popup, Qt.ToolTip):
        return False
    if w.objectName() in ("eye_overlay", "overlay"):
        return False
    if w.testAttribute(Qt.WA_TransparentForMouseEvents):
        return False
    return True


def screen_for(point):
    """取某全局坐标点所在屏幕（兼容 Qt 5.9，多屏/复制屏均适用）。"""
    from PyQt5.QtWidgets import QApplication
    app = QApplication.instance()
    if app is None:
        return None
    try:
        idx = app.desktop().screenNumber(point)
        screens = app.screens()
        if 0 <= idx < len(screens):
            return screens[idx]
    except Exception:
        pass
    return app.primaryScreen()


def snap_move(widget, pos):
    """把窗口目标位置吸附到所在屏幕边缘与其它可见窗口边缘，返回吸附后的 QPoint。"""
    from PyQt5.QtWidgets import QApplication
    from PyQt5.QtCore import QPoint
    app = QApplication.instance()
    if app is None:
        return pos
    w, h = widget.width(), widget.height()
    x, y = pos.x(), pos.y()
    scr = screen_for(QPoint(x + w // 2, y + h // 2)) or app.primaryScreen()
    xs, ys = [], []
    if scr is not None:
        g = scr.availableGeometry()
        xs += [g.left(), g.right() - w + 1]
        ys += [g.top(), g.bottom() - h + 1]
    for o in app.topLevelWidgets():
        if o is widget or not _is_snappable(o):
            continue
        g = o.frameGeometry()
        xs += [g.left(), g.left() - w, g.right() + 1, g.right() - w + 1]
        ys += [g.top(), g.top() - h, g.bottom() + 1, g.bottom() - h + 1]
    best = SNAP_DIST + 1
    nx = x
    for ex in xs:
        d = abs(x - ex)
        if d < best:
            best = d
            nx = ex
    if best <= SNAP_DIST:
        x = nx
    best = SNAP_DIST + 1
    ny = y
    for ey in ys:
        d = abs(y - ey)
        if d < best:
            best = d
            ny = ey
    if best <= SNAP_DIST:
        y = ny
    return QPoint(x, y)


def clamp_to_screen(widget, pos):
    """把窗口位置限制在目标屏幕可用区域内（多显示器安全）。"""
    from PyQt5.QtCore import QPoint
    scr = screen_for(QPoint(pos.x() + widget.width() // 2,
                            pos.y() + widget.height() // 2))
    if scr is None:
        return pos
    g = scr.availableGeometry()
    x = max(g.left(), min(pos.x(), g.right() - widget.width() + 1))
    y = max(g.top(), min(pos.y(), g.bottom() - widget.height() + 1))
    return QPoint(x, y)


RESIZE_EDGE = 6


def edge_at(widget, pos, margin=RESIZE_EDGE):
    """根据窗口本地坐标判断处于哪条可拉伸手柄上（l/r/t/b 组合）。"""
    x, y = pos.x(), pos.y()
    w, h = widget.width(), widget.height()
    horizontal = "l" if x <= margin else ("r" if x >= w - 1 - margin else "")
    vertical = "t" if y <= margin else ("b" if y >= h - 1 - margin else "")
    return horizontal + vertical


def cursor_for_edge(edge):
    from PyQt5.QtCore import Qt
    return {
        "l": Qt.SizeHorCursor, "r": Qt.SizeHorCursor,
        "t": Qt.SizeVerCursor, "b": Qt.SizeVerCursor,
        "lt": Qt.SizeFDiagCursor, "rb": Qt.SizeFDiagCursor,
        "rt": Qt.SizeBDiagCursor, "lb": Qt.SizeBDiagCursor,
    }.get(edge)


def begin_resize(widget, edge, global_pos):
    from PyQt5.QtCore import QPoint
    widget._resize_edge = edge
    widget._resize_start = QPoint(global_pos)
    widget._resize_geom = widget.geometry()


def apply_resize(widget, global_pos, min_w=180, min_h=70):
    from PyQt5.QtCore import QRect
    if not getattr(widget, "_resize_edge", None):
        return
    d = global_pos - widget._resize_start
    g = widget._resize_geom
    left, top, right, bottom = g.left(), g.top(), g.right(), g.bottom()
    edge = widget._resize_edge
    if "l" in edge:
        left = min(left + d.x(), right - min_w)
    if "r" in edge:
        right = max(right + d.x(), left + min_w)
    if "t" in edge:
        top = min(top + d.y(), bottom - min_h)
    if "b" in edge:
        bottom = max(bottom + d.y(), top + min_h)
    widget.setGeometry(QRect(left, top, right - left + 1, bottom - top + 1))


def end_resize(widget):
    widget._resize_edge = None
    cb = getattr(widget, "on_resized", None)
    if callable(cb):
        try:
            cb()
        except Exception:
            pass


class DragMixin:
    """无边框窗口拖动 + 边缘磁吸；resizable=True 时支持拖边缩放。"""

    resizable = False
    min_w = 200
    min_h = 70

    def mousePressEvent(self, e):
        from PyQt5.QtCore import Qt
        if e.button() == Qt.LeftButton:
            if self.resizable:
                edge = edge_at(self, e.pos())
                if edge:
                    begin_resize(self, edge, e.globalPos())
                    return
            self._drag_offset = e.globalPos() - self.pos()
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        from PyQt5.QtCore import Qt
        if getattr(self, "_resize_edge", None) is not None and \
                e.buttons() & Qt.LeftButton:
            apply_resize(self, e.globalPos(), self.min_w, self.min_h)
            return
        if getattr(self, "_drag_offset", None) is not None and \
                e.buttons() & Qt.LeftButton:
            raw = e.globalPos() - self._drag_offset
            self.move(snap_move(self, raw))
            return
        if self.resizable:
            cur = cursor_for_edge(edge_at(self, e.pos()))
            if cur is not None:
                self.setCursor(cur)
            else:
                self.unsetCursor()
        super().mouseMoveEvent(e)

    def mouseReleaseEvent(self, e):
        if getattr(self, "_resize_edge", None) is not None:
            end_resize(self)
            self.unsetCursor()
        self._drag_offset = None
        super().mouseReleaseEvent(e)


def make_tick_checkbox(parent=None):
    """带白色对勾的复选框（勾选态不再只是一个色块）。"""
    from PyQt5.QtWidgets import QCheckBox
    from PyQt5.QtCore import Qt, QRectF
    from PyQt5.QtGui import QPainter, QColor, QPen, QPainterPath
    from PyQt5.QtWidgets import QStyle, QStyleOptionButton

    class _TickCheckBox(QCheckBox):
        def paintEvent(self, e):
            super().paintEvent(e)
            opt = QStyleOptionButton()
            self.initStyleOption(opt)
            rect = self.style().subElementRect(
                QStyle.SE_CheckBoxIndicator, opt, self)
            if rect is None or rect.width() <= 0 or rect.height() <= 0:
                return
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing, True)
            r = QRectF(rect)
            r.adjust(0.5, 0.5, -0.5, -0.5)
            rr = 3.0 if ROUNDED_ENABLED else 2.0
            if self.isChecked():
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(ACCENT))
                p.drawRoundedRect(r, rr, rr)
                pen = QPen(QColor("#ffffff"), 2.0)
                pen.setCapStyle(Qt.RoundCap)
                pen.setJoinStyle(Qt.RoundJoin)
                p.setPen(pen)
                path = QPainterPath()
                path.moveTo(r.left() + r.width() * 0.22,
                            r.top() + r.height() * 0.52)
                path.lineTo(r.left() + r.width() * 0.43,
                            r.top() + r.height() * 0.73)
                path.lineTo(r.left() + r.width() * 0.78,
                            r.top() + r.height() * 0.28)
                p.drawPath(path)
            else:
                p.setPen(QPen(QColor(ACCENT if self.underMouse()
                                     else BORDER_LIGHT), 1))
                p.setBrush(QColor(BG_INPUT))
                p.drawRoundedRect(r, rr, rr)
            p.end()

    return _TickCheckBox(parent)
