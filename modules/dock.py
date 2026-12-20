# -*- coding: utf-8 -*-
"""桌面管家 · 常驻工具条（唯一主界面）。

顶部常驻、可拖动、边缘磁吸；集中放所有功能和快捷启动图标。
点击「整理」直接把桌面未归类文件归类进对应桌面格子。
"""
import datetime
import os
import time
from PyQt5.QtCore import (Qt, QSize, QPoint, QRect, QEvent, QTimer,
                          QPointF, QRectF, QMimeData, QThread, pyqtSignal)
from PyQt5.QtGui import QPainter, QColor, QPen, QDrag, QCursor
from PyQt5.QtWidgets import (QWidget, QLabel, QPushButton, QHBoxLayout,
                             QVBoxLayout, QGridLayout, QMenu, QAction,
                             QToolButton, QApplication, QDialog, QInputDialog)

from utils import theme, win_api, weather, icons
from modules.calendar_ui import LunarCalendarDialog, _fmt_info
from utils.icons import high_res_file_icon
from modules.quick_launch import (builtin_apps, AppPickerDialog,
                                  prewarm_installed_apps)

BAR_H = 38

# 可自定义添加到工具条的推荐功能（默认只保留「整理」「抽屉」两个核心功能）
FEATURES = [
    {"id": "search", "label": "搜索", "desc": "全局搜索应用与文件"},
    {"id": "screenshot", "label": "截图", "desc": "区域截图"},
    {"id": "ai", "label": "AI 助手", "desc": "与已配置的大模型对话"},
    {"id": "mail", "label": "邮箱", "desc": "收件箱 / 阅读 / 写邮件"},
    {"id": "notes", "label": "笔记", "desc": "随手记 / 文本编辑器"},
    {"id": "eye", "label": "护眼", "desc": "护眼模式开关"},
    {"id": "rest", "label": "休息", "desc": "定时休息提醒开关"},
]
FEATURE_MAP = {f["id"]: f for f in FEATURES}

QUICK_COLS = 8      # 每行最多排列的常用软件图标数量，超出自动换行
QUICK_BTN = 26      # 图标按钮边长（逻辑像素）
QUICK_ICON = 21     # 图标逻辑尺寸（自动按屏幕 DPI 生成高分物理像素图标）
QUICK_GAP = 2


def _icon_for(path, size=QUICK_ICON):
    """高分辨率图标 + 平滑缩放 + 适配高 DPI，避免小尺寸显示发虚/毛刺。"""
    return high_res_file_icon(path, size)


class _MinusBadge(QPushButton):
    """应用图标右上角的圆形「−」删除角标（矢量绘制，清晰居中）。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hover = False
        self.setFixedSize(9, 9)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip("删除此快捷方式")
        self.setStyleSheet("QPushButton{background:transparent;border:none;}")

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        r = QRectF(0.7, 0.7, self.width() - 1.4, self.height() - 1.4)
        p.setPen(QPen(QColor(theme.BG_PANEL), 1.0))
        p.setBrush(QColor(theme.ACCENT_HOVER if self._hover else theme.ACCENT))
        p.drawEllipse(r)
        pen = QPen(QColor("#ffffff"), 1.1, Qt.SolidLine, Qt.RoundCap)
        p.setPen(pen)
        cy = self.height() / 2.0
        p.drawLine(QPointF(self.width() * 0.27, cy),
                   QPointF(self.width() * 0.73, cy))
        p.end()


class _QuickCell(QWidget):
    """常用应用图标单元：鼠标悬浮时右上角出现「−」，点击即可直接删除。"""

    def __init__(self, dock, item, idx, cell_size, icon_size, parent=None):
        super().__init__(parent)
        self.dock = dock
        self.item = item
        self.idx = idx
        self._hover = False
        self.setFixedSize(cell_size, cell_size)
        self.setMouseTracking(True)
        self.setStyleSheet("background:transparent;border:none;")

        self.btn = QToolButton(self)
        self.btn.setGeometry(0, 0, cell_size, cell_size)
        self.btn.setIcon(_icon_for(item.get("path", ""), icon_size))
        self.btn.setIconSize(QSize(icon_size, icon_size))
        self.btn.setCursor(Qt.PointingHandCursor)
        self.btn.setToolTip(item.get("name", "") +
                            "\n单击启动 · 拖拽图标可调整顺序 · 悬停右上角「−」或右键可删除")
        self.btn.setStyleSheet(
            "QToolButton{background:transparent;border:1px solid transparent;"
            "border-radius:%s;}"
            "QToolButton:hover{background:%s;border-color:%s;}"
            % (theme.RADIUS, theme.BG_HOVER, theme.BORDER_LIGHT))
        self._press_pos = None
        self._dragging = False
        self._suppress_click = False
        self.btn.clicked.connect(self._launch)
        self.btn.setContextMenuPolicy(Qt.CustomContextMenu)
        self.btn.customContextMenuRequested.connect(
            lambda *_: dock._quick_menu(self.btn, self.idx))

        self.badge = _MinusBadge(self)
        self.badge.move(cell_size - self.badge.width(),
                        max(0, (cell_size - icon_size) // 2 - 1))
        self.badge.clicked.connect(lambda: dock._remove_quick(self.idx))
        self.badge.hide()

        for w in (self, self.btn, self.badge):
            w.installEventFilter(self)

    def _show_badge(self, show):
        if show:
            self.badge.show()
            self.badge.raise_()
        else:
            self.badge.hide()

    def _sync_hover(self):
        try:
            inside = (self.underMouse() or self.btn.underMouse() or
                      self.badge.underMouse())
        except Exception:
            inside = False
        self._show_badge(inside)

    def _launch(self):
        if self._suppress_click:
            return
        win_api.launch(self.item.get("path", ""))

    def _start_drag(self):
        self._dragging = True
        self._suppress_click = True
        self._show_badge(False)
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData("application/x-dm-quick-index",
                     str(self.idx).encode("ascii"))
        drag.setMimeData(mime)
        ico = _icon_for(self.item.get("path", ""), 28)
        pm = ico.pixmap(QSize(28, 28))
        if pm.isNull():
            pm = self.grab()
            pm.setDevicePixelRatio(1.0)
            drag.setHotSpot(QPoint(self.width() // 2, self.height() // 2))
        else:
            drag.setHotSpot(QPoint(pm.width() // 2, pm.height() // 2))
        drag.setPixmap(pm)
        drag.exec_(Qt.MoveAction)
        self._press_pos = None
        self._dragging = False
        # 拖拽结束后短时间内忽略 clicked，避免松手时误启动应用
        QTimer.singleShot(220, lambda: setattr(self, "_suppress_click", False))

    def eventFilter(self, obj, ev):
        t = ev.type()
        if t == QEvent.Enter:
            self._show_badge(True)
        elif t == QEvent.Leave:
            QTimer.singleShot(40, self._sync_hover)
        elif obj is self.btn:
            if t == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
                self._press_pos = ev.pos()
                self._dragging = False
            elif (t == QEvent.MouseMove and self._press_pos is not None
                  and (ev.buttons() & Qt.LeftButton)):
                if (not self._dragging and
                        (ev.pos() - self._press_pos).manhattanLength() >=
                        QApplication.startDragDistance()):
                    self._start_drag()
                    return True
            elif t == QEvent.MouseButtonRelease:
                self._press_pos = None
                if self._dragging:
                    self._dragging = False
                    return True
        return super().eventFilter(obj, ev)

    def enterEvent(self, e):
        self._show_badge(True)
        super().enterEvent(e)

    def leaveEvent(self, e):
        QTimer.singleShot(40, self._sync_hover)
        super().leaveEvent(e)


class _QuickHost(QWidget):
    """常用应用容器：接收拖拽并显示插入位置指示线。"""

    MIME = "application/x-dm-quick-index"

    def __init__(self, dock):
        super().__init__()
        self.dock = dock
        self._drop_idx = None
        self.setAcceptDrops(True)
        self.setStyleSheet("background:transparent;")

    def _cells(self):
        return getattr(self.dock, "_quick_cells", []) or []

    def _index_at(self, pos):
        cells = self._cells()
        if not cells:
            return 0
        best = None
        best_d = None
        for c in cells:
            geo = c.geometry()
            dx = pos.x() - geo.center().x()
            dy = pos.y() - geo.center().y()
            d = dx * dx + dy * dy
            if best_d is None or d < best_d:
                best_d = d
                best = c
        if best is None:
            return 0
        return best.idx + (1 if pos.x() > best.geometry().center().x() else 0)

    def _external_paths(self, e):
        md = e.mimeData()
        if not md.hasUrls():
            return []
        paths = []
        for u in md.urls():
            if u.isLocalFile():
                p = u.toLocalFile()
                if os.path.isfile(p):
                    paths.append(p)
        return paths

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(self.MIME):
            e.setDropAction(Qt.MoveAction)
            e.accept()
            self._drop_idx = self._index_at(e.pos())
            self.update()
        elif self._external_paths(e):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragMoveEvent(self, e):
        if e.mimeData().hasFormat(self.MIME):
            e.setDropAction(Qt.MoveAction)
            e.accept()
            idx = self._index_at(e.pos())
            if idx != self._drop_idx:
                self._drop_idx = idx
                self.update()
        elif self._external_paths(e):
            e.acceptProposedAction()
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        self._drop_idx = None
        self.update()
        super().dragLeaveEvent(e)

    def dropEvent(self, e):
        if e.mimeData().hasFormat(self.MIME):
            try:
                src = int(bytes(e.mimeData().data(self.MIME)).decode("ascii"))
            except Exception:
                self._drop_idx = None
                self.update()
                e.ignore()
                return
            target = self._index_at(e.pos())
            self._drop_idx = None
            self.update()
            e.setDropAction(Qt.MoveAction)
            e.accept()
            self.dock._reorder_quick(src, target)
            return
        paths = self._external_paths(e)
        if paths:
            entries = [{"name": os.path.splitext(os.path.basename(p))[0],
                        "path": p} for p in paths]
            e.acceptProposedAction()
            self.dock.app.add_quick_entries(entries)
            return
        e.ignore()

    def paintEvent(self, e):
        super().paintEvent(e)
        if self._drop_idx is None:
            return
        cells = self._cells()
        if not cells:
            return
        idx = max(0, min(self._drop_idx, len(cells)))
        if idx < len(cells):
            c = cells[idx]
            x = c.geometry().left() - 1
            top, bot = c.geometry().top(), c.geometry().bottom()
        else:
            c = cells[-1]
            x = c.geometry().right() + 2
            top, bot = c.geometry().top(), c.geometry().bottom()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(QPen(QColor(theme.ACCENT), 2, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(x, top + 1, x, bot - 1)
        p.end()


class _WeatherWorker(QThread):
    ok = pyqtSignal(dict)
    fail = pyqtSignal(str)

    def __init__(self, city=""):
        super().__init__()
        self.city = city or ""

    def run(self):
        try:
            self.ok.emit(weather.fetch_weather(self.city))
        except Exception as e:
            self.fail.emit(str(e))


class _DateButton(QWidget):
    """工具条日期区：上方公历（较大），下方农历（较小），点击打开万年历。"""
    clicked = pyqtSignal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._hover = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(30)
        self.setToolTip("万年历 · 点击查看月历")
        v = QVBoxLayout(self)
        v.setContentsMargins(4, 0, 4, 0)
        v.setSpacing(0)
        self.lb_solar = QLabel("")
        self.lb_lunar = QLabel("")
        for lb in (self.lb_solar, self.lb_lunar):
            lb.setAlignment(Qt.AlignCenter)
            lb.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.lb_solar.setFixedHeight(16)
        self.lb_lunar.setFixedHeight(13)
        self.lb_solar.setStyleSheet(
            "color:%s;font-family:'%s';font-size:8.5pt;font-weight:600;"
            "background:transparent;" % (theme.TEXT, theme.FONT_MONO))
        self.lb_lunar.setStyleSheet(
            "color:%s;font-family:'%s';font-size:7pt;"
            "background:transparent;" % (theme.TEXT_SEC, theme.FONT))
        v.addWidget(self.lb_solar)
        v.addWidget(self.lb_lunar)

    def enterEvent(self, e):
        self._hover = True
        self.update()
        super().enterEvent(e)

    def leaveEvent(self, e):
        self._hover = False
        self.update()
        super().leaveEvent(e)

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.pos()):
            self.clicked.emit()
            e.accept()
            return
        super().mouseReleaseEvent(e)

    def paintEvent(self, e):
        if self._hover:
            p = QPainter(self)
            p.fillRect(self.rect(), QColor(theme.BG_HOVER))
            p.end()


class DesktopDock(theme.DragMixin, QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self._alerts = set()
        self._calendar_dlg = None
        self._auto_hidden = False
        self._normal_pos = None
        self._outside_since = None
        self._suppress_pos_sync = False
        self._auto_timer = QTimer(self)
        self._auto_timer.setInterval(120)
        self._auto_timer.timeout.connect(self._poll_auto_hide)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                            Qt.Tool)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("dock")
        self._build()
        prewarm_installed_apps()
        try:
            app.config.changed.connect(self._on_config_changed)
        except Exception:
            pass

    def paintEvent(self, e):
        from PyQt5.QtGui import QPainter
        p = QPainter(self)
        theme.draw_bar(p, self.rect())

    def _btn(self, text, tip, cb, checkable=False, checked=False):
        b = QPushButton(text)
        b.setFixedHeight(24)
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        if checkable:
            b.setCheckable(True)
            b.setChecked(checked)
            b.setStyleSheet(
                "QPushButton{background:%s;color:%s;border:1px solid %s;"
                "border-radius:%s;font-size:8pt;padding:0 8px;}"
                "QPushButton:hover{background:%s;border-color:%s;}"
                "QPushButton:checked{background:%s;color:#fff;border:1px solid %s;}"
                % (theme.BG_CARD, theme.TEXT, theme.BORDER, theme.RADIUS,
                   theme.BG_HOVER, theme.BORDER_LIGHT, theme.ACCENT,
                   theme.ACCENT))
        else:
            b.setStyleSheet(
                "QPushButton{background:%s;color:%s;border:1px solid %s;"
                "border-radius:%s;font-size:8pt;padding:0 8px;}"
                "QPushButton:hover{background:%s;border-color:%s;}"
                % (theme.BG_CARD, theme.TEXT, theme.BORDER, theme.RADIUS,
                   theme.BG_HOVER, theme.BORDER_LIGHT))
        b.clicked.connect(cb)
        return b

    def _primary(self, text, tip, cb):
        b = QPushButton(text)
        b.setFixedHeight(24)
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.setStyleSheet(
            "QPushButton{background:%s;color:#fff;border:1px solid %s;"
            "border-radius:%s;font-size:8pt;font-weight:600;padding:0 12px;}"
            "QPushButton:hover{background:%s;}"
            % (theme.ACCENT, theme.ACCENT, theme.RADIUS, theme.ACCENT_HOVER))
        b.clicked.connect(cb)
        return b

    def _core_toggle(self, text, tip, cb, checked=False):
        """核心功能开关：比可配置功能更醒目（实线边框 + 加粗）。"""
        b = QPushButton(text)
        b.setFixedHeight(24)
        b.setCheckable(True)
        b.setChecked(checked)
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        b.setStyleSheet(
            "QPushButton{background:%s;color:%s;border:1px solid %s;"
            "border-radius:%s;font-size:8pt;font-weight:600;padding:0 11px;}"
            "QPushButton:hover{border-color:%s;background:%s;}"
            "QPushButton:checked{background:%s;color:#fff;border:1px solid %s;}"
            % (theme.BG_CARD, theme.TEXT, theme.ACCENT, theme.RADIUS,
               theme.ACCENT, theme.BG_HOVER, theme.ACCENT, theme.ACCENT))
        b.clicked.connect(cb)
        return b

    def _feature_btn(self, text, tip, checkable=False, checked=False):
        """可配置的推荐功能：内嵌功能区中的扁平标签按钮，与核心按钮区分。"""
        b = QPushButton(text)
        b.setFixedHeight(22)
        b.setToolTip(tip)
        b.setCursor(Qt.PointingHandCursor)
        if checkable:
            b.setCheckable(True)
            b.setChecked(checked)
        b.setStyleSheet(
            "QPushButton{background:transparent;color:%s;border:none;"
            "border-bottom:2px solid transparent;border-radius:%s;"
            "font-size:8pt;padding:0 9px;}"
            "QPushButton:hover{background:%s;color:%s;"
            "border-bottom:2px solid %s;}"
            "QPushButton:checked{background:%s;color:#fff;"
            "border-bottom:2px solid %s;}"
            "QPushButton[alert=\"true\"],"
            "QPushButton[alert=\"true\"]:hover,"
            "QPushButton[alert=\"true\"]:checked{"
            "border-bottom:2px solid #e5484d;}"
            % (theme.TEXT_SEC, theme.RADIUS, theme.BG_HOVER, theme.TEXT,
               theme.ACCENT, theme.ACCENT, theme.ACCENT))
        return b

    def _build(self):
        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 4, 8, 4)
        lay.setSpacing(4)

        # 软件 Logo（替代文字品牌名）
        logo = QLabel()
        logo.setFixedSize(24, 24)
        logo.setAlignment(Qt.AlignCenter)
        logo.setPixmap(icons.app_icon().pixmap(22, 22))
        logo.setToolTip("桌面管家（右键可设置贴顶自动隐藏 / 锁定）")
        logo.setStyleSheet("background:transparent;")
        logo.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lay.addWidget(logo)
        lay.addSpacing(4)

        # 日期 / 农历紧随 Logo 之后展示
        self.btn_date = _DateButton()
        self.btn_date.clicked.connect(self.show_calendar)
        lay.addWidget(self.btn_date)
        self._update_date_label()
        self._date_timer = QTimer(self)
        self._date_timer.setInterval(30000)
        self._date_timer.timeout.connect(self._update_date_label)
        self._date_timer.start()

        sep_date = QWidget()
        sep_date.setFixedSize(1, 18)
        sep_date.setStyleSheet("background:%s;" % theme.BORDER)
        lay.addSpacing(4)
        lay.addWidget(sep_date)
        lay.addSpacing(4)

        cfg = self.app.config
        lay.addWidget(self._primary("整理", "把桌面未归类文件归类进对应桌面抽屉",
                                    self.app.organize_desktop))
        self.btn_boxes = self._core_toggle(
            "抽屉", "显示/隐藏桌面分类抽屉（核心功能）",
            self.app.toggle_boxes, checked=self.app.boxes.is_enabled())
        lay.addWidget(self.btn_boxes)

        sep_core = QWidget()
        sep_core.setFixedSize(1, 18)
        sep_core.setStyleSheet("background:%s;" % theme.BORDER)
        lay.addSpacing(3)
        lay.addWidget(sep_core)
        lay.addSpacing(3)

        # 可配置的推荐功能区域：深色凹槽容器 + 扁平标签按钮，与实心/强调核心按钮区分
        self.feature_host = QWidget()
        self.feature_host.setObjectName("featureBox")
        self.feature_host.setAttribute(Qt.WA_StyledBackground, True)
        self.feature_host.setFixedHeight(24)
        self.feature_host.setStyleSheet(
            "QWidget#featureBox{background:%s;border:1px solid %s;}"
            % (theme.BG_DEEP, theme.BORDER))
        self.feature_lay = QHBoxLayout(self.feature_host)
        self.feature_lay.setContentsMargins(2, 0, 2, 0)
        self.feature_lay.setSpacing(0)
        lay.addWidget(self.feature_host)
        self._feature_btns = {}
        self.btn_features = QPushButton("＋ 功能")
        self.btn_features.setFixedHeight(24)
        self.btn_features.setCursor(Qt.PointingHandCursor)
        self.btn_features.setToolTip(
            "添加 / 移除工具条上的推荐功能（搜索、截图、AI 助手、邮箱等）")
        self.btn_features.setStyleSheet(
            "QPushButton{background:%s;color:%s;border:1px solid %s;"
            "border-radius:%s;font-size:8pt;padding:0 9px;}"
            "QPushButton:hover{background:%s;color:%s;border-color:%s;}"
            % (theme.BG_CARD, theme.TEXT_SEC, theme.BORDER, theme.RADIUS,
               theme.BG_HOVER, theme.ACCENT, theme.ACCENT))
        self.btn_features.clicked.connect(self._features_menu)
        lay.addWidget(self.btn_features)
        self._rebuild_features()

        more = self._btn("更多▾", "更多操作", self._more_menu)
        lay.addWidget(more)

        sep = QWidget()
        sep.setFixedSize(1, 18)
        sep.setStyleSheet("background:%s;" % theme.BORDER)
        lay.addSpacing(4)
        lay.addWidget(sep)
        lay.addSpacing(4)

        self._quick_host = _QuickHost(self)
        self._quick_host.setContextMenuPolicy(Qt.CustomContextMenu)
        self._quick_host.customContextMenuRequested.connect(
            lambda _pos: self._quick_add_menu(self._quick_host))
        self._qlay = QGridLayout(self._quick_host)
        self._qlay.setContentsMargins(0, 0, 0, 0)
        self._qlay.setHorizontalSpacing(QUICK_GAP)
        self._qlay.setVerticalSpacing(QUICK_GAP)
        lay.addWidget(self._quick_host)
        self.btn_plus = self._btn(
            "+", "添加常用程序（Windows 自带程序 / 已安装软件 / 浏览文件）",
            lambda: self._quick_add_menu(self.btn_plus))
        lay.addWidget(self.btn_plus)
        self._fill_quick()
        self._build_info_bar(lay)

        sep2 = QWidget()
        sep2.setFixedSize(1, 18)
        sep2.setStyleSheet("background:%s;" % theme.BORDER)
        lay.addSpacing(4)
        lay.addWidget(sep2)
        lay.addSpacing(4)

        lay.addWidget(self._btn("设置", "打开设置", self.app.open_settings))

        self._update_bar_height()
        self.adjustSize()

    def _update_bar_height(self):
        """工具条高度随常用软件行数自适应（多行时自动变高）。"""
        rows = getattr(self, "_quick_rows_count", 1)
        quick_h = rows * QUICK_BTN + (rows - 1) * QUICK_GAP
        self.setFixedHeight(max(BAR_H, quick_h + 8))

    def sync_toggles(self):
        self.btn_boxes.setChecked(self.app.boxes.is_enabled())
        eye_btn = getattr(self, "_feature_btns", {}).get("eye")
        if eye_btn is not None:
            eye_btn.setChecked(
                bool(self.app.config.get("eye_care", {}).get("enabled", False)))
        rest_btn = getattr(self, "_feature_btns", {}).get("rest")
        if rest_btn is not None:
            rr = self.app.config.get("rest_reminder", {}) or {}
            on = bool(rr.get("enabled", False))
            rest_btn.setChecked(on)
            if on:
                rest_btn.setToolTip(
                    "定时休息提醒已开启（每 %d 分钟弹窗提醒休息）；点击关闭"
                    % int(rr.get("interval_min", 45)))
            else:
                rest_btn.setToolTip(
                    "定时休息提醒：点击开启，按设定间隔弹窗提醒你休息眼睛和肩颈")

    # ------------------------------------------------------------ 推荐功能
    def _enabled_features(self):
        raw = self.app.config.get("dock_features", []) or []
        if not isinstance(raw, list):
            return []
        seen = set()
        result = []
        for fid in raw:
            if fid in FEATURE_MAP and fid not in seen:
                seen.add(fid)
                result.append(fid)
        # 按 FEATURES 定义顺序展示，避免每次重建顺序不同
        return [f["id"] for f in FEATURES if f["id"] in seen]

    def _rebuild_features(self):
        if not hasattr(self, "feature_lay"):
            return
        while self.feature_lay.count():
            item = self.feature_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.hide()
                w.deleteLater()
        self._feature_btns = {}
        enabled = self._enabled_features()
        for fid in enabled:
            f = FEATURE_MAP[fid]
            tip = "%s\n（推荐功能 · 右键可移出工具条）" % f["desc"]
            btn = self._feature_btn(f["label"], tip)
            if fid == "search":
                btn.clicked.connect(self.app.popup_search)
            elif fid == "screenshot":
                btn.clicked.connect(self.app.take_screenshot)
            elif fid == "ai":
                btn.clicked.connect(self.app.open_ai_chat)
            elif fid == "mail":
                btn.clicked.connect(self.app.open_mail)
            elif fid == "notes":
                btn.clicked.connect(self.app.open_editor)
            elif fid == "eye":
                btn.setCheckable(True)
                btn.setChecked(bool(self.app.config.get("eye_care", {}).get(
                    "enabled", False)))
                btn.clicked.connect(
                    lambda _=False, b=btn: self.app.set_eye(b.isChecked()))
            elif fid == "rest":
                btn.setCheckable(True)
                rr = self.app.config.get("rest_reminder", {}) or {}
                btn.setChecked(bool(rr.get("enabled", False)))
                btn.clicked.connect(
                    lambda _=False, b=btn: self.app.set_rest(b.isChecked()))
            btn.setContextMenuPolicy(Qt.CustomContextMenu)
            btn.customContextMenuRequested.connect(
                lambda pos, b=btn, x=fid: self._feature_ctx_menu(b, x))
            if fid in self._alerts:
                btn.setProperty("alert", True)
            self.feature_lay.addWidget(btn)
            self._feature_btns[fid] = btn
        self.feature_host.setVisible(bool(enabled))
        if hasattr(self, "btn_features"):
            self.btn_features.setToolTip(
                "已添加 %d 个推荐功能；点击添加 / 移除（搜索、截图、AI 助手、邮箱等）"
                % len(enabled) if enabled else
                "添加工具条推荐功能（搜索、截图、AI 助手、邮箱等）")

    def _feature_ctx_menu(self, btn, fid):
        f = FEATURE_MAP.get(fid, {})
        m = QMenu(self)
        a = QAction("移出工具条：%s" % f.get("label", fid), m)
        a.triggered.connect(lambda: self._set_feature(fid, False))
        m.addAction(a)
        m.exec_(btn.mapToGlobal(QPoint(0, btn.height() + 2)))

    def _set_feature(self, fid, enabled):
        current = self._enabled_features()
        if enabled and fid not in current:
            current.append(fid)
        elif not enabled and fid in current:
            current.remove(fid)
        ordered = [f["id"] for f in FEATURES if f["id"] in current]
        self.app.config.set("dock_features", ordered)
        self.app.config.save()

    def _features_menu(self):
        m = QMenu(self)
        a = QAction("推荐功能（勾选后显示在工具条上）", m)
        a.setEnabled(False)
        m.addAction(a)
        m.addSeparator()
        active = set(self._enabled_features())
        for f in FEATURES:
            act = QAction("%s — %s" % (f["label"], f["desc"]), m)
            act.setCheckable(True)
            act.setChecked(f["id"] in active)
            act.triggered.connect(
                lambda checked=False, fid=f["id"]: self._set_feature(fid, checked))
            m.addAction(act)
        m.addSeparator()
        tip = QAction("提示：也可以右键工具条上的功能按钮将其移出", m)
        tip.setEnabled(False)
        m.addAction(tip)
        m.exec_(self.btn_features.mapToGlobal(
            QPoint(0, self.btn_features.height() + 2)))

    def set_feature_alert(self, fid, on=True):
        """动态信息提示：在对应功能按钮下方显示红色下划线。"""
        if on:
            self._alerts.add(fid)
        else:
            self._alerts.discard(fid)
        btn = getattr(self, "_feature_btns", {}).get(fid)
        if btn is not None:
            btn.setProperty("alert", bool(on))
            try:
                btn.style().unpolish(btn)
                btn.style().polish(btn)
                btn.update()
            except Exception:
                pass

    # ------------------------------------------------------------ 万年历 / 天气
    def _build_info_bar(self, lay):
        sep_i = QWidget()
        sep_i.setFixedSize(1, 18)
        sep_i.setStyleSheet("background:%s;" % theme.BORDER)
        lay.addSpacing(3)
        lay.addWidget(sep_i)
        lay.addSpacing(2)

        flat_qss = (
            "QPushButton{background:transparent;color:%s;border:none;"
            "padding:0 4px;font-size:8pt;}"
            "QPushButton:hover{color:%s;background:%s;}"
            % (theme.TEXT_SEC, theme.TEXT, theme.BG_HOVER))

        self.btn_weather = QPushButton("天气 …")
        self.btn_weather.setFixedHeight(24)
        self.btn_weather.setCursor(Qt.PointingHandCursor)
        self.btn_weather.setToolTip("点击刷新天气或设置城市")
        self.btn_weather.setStyleSheet(flat_qss)
        self.btn_weather.clicked.connect(self._weather_menu)
        lay.addWidget(self.btn_weather)

        self._weather_timer = QTimer(self)
        self._weather_timer.timeout.connect(self.refresh_weather)
        self._reset_weather_timer()
        self._weather_timer.start()
        self.refresh_weather()

    def _update_date_label(self):
        d = datetime.date.today()
        wds = "一二三四五六日"
        self.btn_date.lb_solar.setText("%04d-%02d-%02d 周%s" % (
            d.year, d.month, d.day, wds[d.weekday()]))
        lunar_txt = ""
        try:
            info = _fmt_info(d)
            lm = (info.get("lunar_month") or "").strip()
            ld = (info.get("lunar_day") or "").strip()
            if lm or ld:
                lunar_txt = "农历%s%s" % (lm, ld)
        except Exception:
            lunar_txt = ""
        self.btn_date.lb_lunar.setText(lunar_txt)
        self.btn_date.adjustSize()
        try:
            self.adjustSize()
        except Exception:
            pass

    def show_calendar(self):
        if self._calendar_dlg is None:
            self._calendar_dlg = LunarCalendarDialog(self)
        dlg = self._calendar_dlg
        dlg.reset_today()
        pos = self.btn_date.mapToGlobal(QPoint(0, self.btn_date.height() + 4))
        dlg.move(theme.clamp_to_screen(dlg, pos))
        dlg.show()
        dlg.raise_()
        dlg.activateWindow()

    def _weather_city(self):
        cfg = self.app.config.get("weather")
        if isinstance(cfg, dict):
            return str(cfg.get("city") or "").strip()
        return ""

    def _reset_weather_timer(self):
        cfg = self.app.config.get("weather") or {}
        try:
            mins = float(cfg.get("refresh_min", 30) or 30)
        except Exception:
            mins = 30.0
        mins = max(5.0, min(mins, 240.0))
        self._weather_timer.setInterval(int(mins * 60 * 1000))

    def refresh_weather(self, force=False):
        city = self._weather_city()
        cfg = self.app.config.get("weather") or {}
        try:
            mins = max(5.0, min(float(cfg.get("refresh_min", 30) or 30), 240.0))
        except Exception:
            mins = 30.0
        cached = weather.get_cached(city, max_age=max(60, int(mins * 60) - 5))
        if cached and not force:
            self._show_weather_data(cached)
            return
        prev = getattr(self.app, "_weather_worker", None)
        if prev is not None:
            try:
                if prev.isRunning():
                    return
            except Exception:
                pass
        self.btn_weather.setText("天气 …")
        worker = _WeatherWorker(city)
        self.app._weather_worker = worker

        def clear(worker=worker):
            try:
                if getattr(self.app, "_weather_worker", None) is worker:
                    self.app._weather_worker = None
                worker.deleteLater()
            except Exception:
                pass

        worker.ok.connect(lambda data, c=city: self._on_weather_ok(c, data))
        worker.fail.connect(self._on_weather_fail)
        worker.finished.connect(clear)
        worker.start()

    def _on_weather_ok(self, city, data):
        if city == self._weather_city():
            self._show_weather_data(data)

    def _show_weather_data(self, data):
        city = data.get("city") or ""
        desc = data.get("desc") or ""
        try:
            temp = int(data.get("temp", 0))
            feels = int(data.get("feels", temp))
        except Exception:
            temp, feels = 0, 0
        hum = data.get("humidity") or "-"
        text = ("%s %s %d°" % (city, desc, temp)).strip()
        self.btn_weather.setText(text)
        self.btn_weather.setToolTip(
            "%s · %s %d°C（体感 %d°C，湿度 %s%%）\n点击刷新天气或设置城市"
            % (city or "当前", desc, temp, feels, hum))

    def _on_weather_fail(self, msg):
        cur = self.btn_weather.text().strip()
        if cur in ("", "天气 …", "天气 --"):
            self.btn_weather.setText("天气 --")
        self.btn_weather.setToolTip("天气获取失败：%s\n点击重试或设置城市" % msg)

    def _weather_menu(self):
        m = QMenu(self)
        a = QAction("刷新天气", m)
        a.triggered.connect(lambda: self.refresh_weather(force=True))
        m.addAction(a)
        cur = self._weather_city() or "自动定位"
        a = QAction("设置城市…（当前：%s）" % cur, m)
        a.triggered.connect(self._set_weather_city)
        m.addAction(a)
        m.exec_(self.btn_weather.mapToGlobal(
            QPoint(0, self.btn_weather.height() + 2)))

    def _set_weather_city(self):
        cur = self._weather_city()
        city, ok = QInputDialog.getText(
            self, "天气城市", "输入城市名（留空表示自动定位）：", text=cur)
        if not ok:
            return
        cfg = self.app.config.get("weather")
        if not isinstance(cfg, dict):
            cfg = {}
        cfg["city"] = city.strip()
        self.app.config.set("weather", cfg)
        self.app.config.save()
        self.refresh_weather(force=True)

    def _more_menu(self):
        m = QMenu(self)
        a = QAction("还原抽屉文件到桌面", m)
        a.triggered.connect(self.app.restore_from_boxes)
        m.addAction(a)
        a = QAction("恢复已关闭的抽屉（标签）", m)
        a.triggered.connect(self.app.show_all_categories)
        m.addAction(a)
        a = QAction("重置抽屉布局", m)
        a.triggered.connect(self.app.reset_boxes)
        m.addAction(a)
        m.addSeparator()
        sm = QMenu("定时关机", m)
        for label, mins in (("15 分钟后", 15), ("30 分钟后", 30),
                            ("1 小时后", 60), ("2 小时后", 120)):
            sa = QAction(label, sm)
            sa.triggered.connect(lambda _, ms=mins: self.app.shutdown(ms))
            sm.addAction(sa)
        sa = QAction("取消定时关机", sm)
        sa.triggered.connect(lambda: self.app.shutdown(0))
        sm.addAction(sa)
        m.addMenu(sm)
        m.addSeparator()
        a = QAction("隐藏工具条（托盘左键可再显示）", m)
        a.triggered.connect(self._hide_bar)
        m.addAction(a)
        a = QAction("退出桌面管家", m)
        a.triggered.connect(self.app.quit)
        m.addAction(a)
        m.exec_(self.mapToGlobal(QPoint(0, self.height())))

    def _hide_bar(self):
        self.app.toggle_dock()

    def _fill_quick(self):
        while self._qlay.count():
            it = self._qlay.takeAt(0)
            w = it.widget()
            if w:
                # 先隐藏再删除；不要 setParent(None)，否则可见子控件会短暂变成
                # 顶层小窗口弹出并闪烁
                w.hide()
                w.deleteLater()
        self._quick_empty_btn = None
        items = self.app.config.get("quick_launch", {}).get("items", []) or []
        n = len(items)
        self._quick_rows_count = max(1, (n + QUICK_COLS - 1) // QUICK_COLS)
        self._quick_cells = []
        if hasattr(self, "btn_plus"):
            self.btn_plus.setVisible(n > 0)
        if n == 0:
            hint = QPushButton("＋ 常用软件")
            hint.setFixedHeight(24)
            hint.setCursor(Qt.PointingHandCursor)
            hint.setToolTip("点击或右键添加常用软件，也可直接拖入程序")
            hint.setStyleSheet(
                "QPushButton{background:transparent;color:%s;border:1px solid %s;"
                "border-radius:%s;font-size:8pt;padding:0 10px;}"
                "QPushButton:hover{color:%s;border-color:%s;background:%s;}"
                % (theme.TEXT_SEC, theme.BORDER, theme.RADIUS,
                   theme.ACCENT, theme.ACCENT, theme.BG_HOVER))
            hint.clicked.connect(lambda: self._quick_add_menu(hint))
            self._qlay.addWidget(hint, 0, 0)
            self._quick_empty_btn = hint
            return
        for i, it in enumerate(items):
            cell = _QuickCell(self, it, i, QUICK_BTN, QUICK_ICON)
            self._qlay.addWidget(cell, i // QUICK_COLS, i % QUICK_COLS)
            self._quick_cells.append(cell)

    def _quick_menu(self, btn, idx):
        m = QMenu()
        a = QAction("删除此快捷方式", self)
        a.triggered.connect(lambda: self._remove_quick(idx))
        m.addAction(a)
        m.addSeparator()
        a = QAction("添加常用程序…", self)
        a.triggered.connect(lambda: self._quick_add_menu(btn))
        m.addAction(a)
        m.exec_(btn.mapToGlobal(btn.rect().bottomLeft()))

    def _reorder_quick(self, src, target):
        """拖拽调整常用应用顺序：把 src 移到 target 插入位置前。"""
        ql = self.app.config.get("quick_launch")
        if not isinstance(ql, dict):
            return
        items = ql.get("items")
        if not isinstance(items, list) or not (0 <= src < len(items)):
            return
        if target > src:
            target -= 1
        target = max(0, min(target, len(items) - 1))
        if target == src:
            return
        it = items.pop(src)
        items.insert(target, it)
        self.app.config.save()

    def _remove_quick(self, idx):
        ql = self.app.config.get("quick_launch")
        if not isinstance(ql, dict):
            return
        items = ql.get("items")
        if isinstance(items, list) and 0 <= idx < len(items):
            items.pop(idx)
            # config.save() 会触发 changed 信号，由 _on_config_changed 统一重建并吸附，
            # 不再重复刷新，也不弹托盘通知，避免小窗口弹出和闪屏
            self.app.config.save()

    def _on_config_changed(self):
        if hasattr(self, "_qlay"):
            self._rebuild_features()
            self._fill_quick()
            self._update_bar_height()
            self.adjustSize()
            if not self._auto_hidden:
                try:
                    pos = theme.clamp_to_screen(self, self.pos())
                    if pos != self.pos():
                        self.move(pos)
                except Exception:
                    pass
                try:
                    self.app.on_dock_moved()
                except Exception:
                    pass
            self.sync_toggles()
            self.sync_auto_hide_config()

    def _quick_add_menu(self, anchor=None):
        """添加常用程序：已安装软件 / Windows 自带程序 / 浏览文件。"""
        if anchor is None or not hasattr(anchor, "mapToGlobal"):
            anchor = self._quick_host if hasattr(self, "_quick_host") else self
        m = QMenu(self)
        items = (self.app.config.get("quick_launch", {}) or {}).get(
            "items", []) or []
        exist = {os.path.normcase(it.get("path", "")) for it in items}

        # Windows 自带程序放首位，子菜单较小，避免悬停弹出的大列表遮挡鼠标
        bm = QMenu("Windows 自带程序", m)
        for app in builtin_apps():
            a = QAction(app["name"], bm)
            if os.path.normcase(app["path"]) in exist:
                a.setText(app["name"] + "（已添加）")
                a.setEnabled(False)
            else:
                a.triggered.connect(
                    lambda _, it=app: self.app.add_quick_entries([it]))
            bm.addAction(a)
        m.addMenu(bm)

        # 已安装软件改为搜索选择对话框，避免超长级联菜单挡住鼠标
        a = QAction("选择已安装软件…", m)
        a.triggered.connect(self._quick_add_installed)
        m.addAction(a)
        m.addSeparator()
        a = QAction("浏览程序/快捷方式文件…", m)
        a.triggered.connect(self.app.quick_add_batch)
        m.addAction(a)
        m.exec_(anchor.mapToGlobal(QPoint(0, anchor.height() + 2)))

    def _quick_add_installed(self):
        items = (self.app.config.get("quick_launch", {}) or {}).get(
            "items", []) or []
        existing = [it.get("path", "") for it in items]
        dlg = AppPickerDialog(self, existing_paths=existing)
        if dlg.exec_() == QDialog.Accepted:
            entries = dlg.selected_entries()
            if entries:
                self.app.add_quick_entries(entries)

    # ---- 贴顶自动隐藏 / 锁定 ----
    def _auto_hide_cfg(self):
        return bool(self.app.config.get("dock_auto_hide", False))

    def _dock_locked(self):
        return bool(self.app.config.get("dock_locked", False))

    def auto_hide_active(self):
        return self._auto_hide_cfg() and not self._dock_locked()

    def is_auto_hidden(self):
        return self._auto_hidden

    def normal_pos(self):
        if self._auto_hidden and self._normal_pos is not None:
            return QPoint(self._normal_pos)
        return self.pos()

    def _screen_geom(self):
        p = self._normal_pos if (self._auto_hidden and self._normal_pos is not None) \
            else self.pos()
        scr = theme.screen_for(QPoint(
            p.x() + self.width() // 2,
            p.y() + max(1, self.height() // 2)))
        if scr is None:
            scr = QApplication.primaryScreen()
        return scr.availableGeometry() if scr is not None else None

    def _is_at_screen_top(self):
        g = self._screen_geom()
        if g is None:
            return False
        return abs(self.normal_pos().y() - g.top()) <= 4

    def sync_auto_hide_config(self):
        if not self.auto_hide_active():
            self._auto_timer.stop()
            self._outside_since = None
            if self._auto_hidden:
                self.reveal_auto_hide()
            return
        # 启用自动隐藏时，若工具条已靠近屏幕顶部则吸附到顶端
        if not self._auto_hidden and self.isVisible():
            g = self._screen_geom()
            if g is not None and 0 < abs(self.y() - g.top()) <= 16:
                self.move(self.x(), g.top())
                try:
                    self.app.on_dock_moved()
                except Exception:
                    pass
        if self.isVisible() and not self._auto_timer.isActive():
            self._auto_timer.start()

    def reveal_auto_hide(self):
        if not self._auto_hidden:
            return
        target = self._normal_pos if self._normal_pos is not None \
            else QPoint(self.x(), self.y())
        self._auto_hidden = False
        self._normal_pos = None
        self._outside_since = None
        self._suppress_pos_sync = True
        try:
            self.move(target)
            self.raise_()
        finally:
            self._suppress_pos_sync = False

    def _hide_auto(self):
        if self._auto_hidden or not self.auto_hide_active():
            return
        if not self._is_at_screen_top():
            return
        g = self._screen_geom()
        if g is None:
            return
        self._normal_pos = QPoint(self.pos())
        self._auto_hidden = True
        self._outside_since = None
        self._suppress_pos_sync = True
        try:
            self.move(self._normal_pos.x(),
                      g.top() - self.height() + 4)
        finally:
            self._suppress_pos_sync = False

    def _poll_auto_hide(self):
        if not self.auto_hide_active() or not self.isVisible():
            return
        if not self._is_at_screen_top():
            if self._auto_hidden:
                self.reveal_auto_hide()
            self._outside_since = None
            return
        cursor = QCursor.pos()
        g = self._screen_geom()
        if self._auto_hidden:
            if g is not None:
                strip = QRect(self.x() - 24, g.top(),
                              self.width() + 48, 5)
                if strip.contains(cursor):
                    self.reveal_auto_hide()
            return
        rect = QRect(self.mapToGlobal(QPoint(0, 0)), self.size())
        blocked = (QApplication.activePopupWidget() is not None or
                   QApplication.activeModalWidget() is not None or
                   QApplication.mouseButtons() != Qt.NoButton or
                   getattr(self, "_drag_offset", None) is not None)
        if blocked or rect.contains(cursor):
            self._outside_since = None
            return
        now = time.monotonic()
        if self._outside_since is None:
            self._outside_since = now
        elif now - self._outside_since >= 0.45:
            self._hide_auto()

    def enterEvent(self, e):
        if self._auto_hidden:
            self.reveal_auto_hide()
        super().enterEvent(e)

    def showEvent(self, e):
        super().showEvent(e)
        if self.auto_hide_active():
            self._auto_timer.start()

    def hideEvent(self, e):
        self._auto_timer.stop()
        self._outside_since = None
        super().hideEvent(e)

    def contextMenuEvent(self, e):
        m = QMenu(self)
        a1 = QAction("贴靠屏幕顶端时自动隐藏", m)
        a1.setCheckable(True)
        a1.setChecked(self._auto_hide_cfg())
        a1.triggered.connect(lambda checked: self.app.set_dock_auto_hide(checked))
        m.addAction(a1)
        a2 = QAction("锁定工具条（固定显示）", m)
        a2.setCheckable(True)
        a2.setChecked(self._dock_locked())
        a2.triggered.connect(lambda checked: self.app.set_dock_locked(checked))
        m.addAction(a2)
        m.addSeparator()
        a3 = QAction("设置…", m)
        a3.triggered.connect(self.app.open_settings)
        m.addAction(a3)
        m.exec_(e.globalPos())
        e.accept()

    def show_dock(self):
        self.adjustSize()
        app = QApplication.instance()
        saved = self.app.config.get("dock_pos")
        if isinstance(saved, (list, tuple)) and len(saved) == 2:
            target = QPoint(int(saved[0]), int(saved[1]))
        else:
            scr = app.primaryScreen()
            g = scr.availableGeometry()
            target = QPoint(g.center().x() - self.width() // 2, g.top() + 8)
        self.move(theme.snap_move(self, theme.clamp_to_screen(self, target)))
        self.show()
        self.raise_()
        self.sync_auto_hide_config()

    def moveEvent(self, e):
        super().moveEvent(e)
        if self._suppress_pos_sync:
            return
        try:
            self.app.config.data["dock_pos"] = [self.x(), self.y()]
        except Exception:
            pass
        try:
            self.app.on_dock_moved()
        except Exception:
            pass

    def closeEvent(self, e):
        try:
            self.app.config.save()
        except Exception:
            pass
        e.ignore()
        self.hide()
