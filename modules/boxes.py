# -*- coding: utf-8 -*-
"""桌面分类格子：标签式主窗口（默认吸附在工具条下方）+ 可拖出的独立分类窗口。

- 标签可拖拽排序；按住标签拖出标签栏松开，该分类独立成一个窗口；
- 每个标签内自带「⇅」按钮，只控制本分类自己的排序 / 查看方式；
- 可框选显示哪些分类（标签右键或「分类 ▾」菜单，随时可全部恢复）；
- 不置顶（会被其他软件窗口盖住）、主窗口随工具条移动自动跟随。
"""
import os
import shutil
import time
from PyQt5.QtCore import (Qt, QSize, QFileInfo, QTimer, QEvent, QPoint, QRect,
                          QRectF)
from PyQt5.QtGui import QIcon, QPainter, QColor, QCursor, QPixmap
from PyQt5.QtWidgets import (QWidget, QLabel, QListWidget, QListWidgetItem,
                             QVBoxLayout, QHBoxLayout, QPushButton, QTabBar,
                             QFileIconProvider, QMenu, QAction, QApplication,
                             QSizeGrip, QTreeWidget, QTreeWidgetItem,
                             QStackedWidget, QHeaderView, QAbstractItemView,
                             QInputDialog, QMessageBox)

from utils import theme, win_api
import modules.organize as org


class _OpaqueView:
    """填充不透明底色，防止半透明窗口下背景纹理透过列表。"""
    def paintEvent(self, e):
        try:
            p = QPainter(self.viewport())
            p.fillRect(self.viewport().rect(), QColor(theme.BG_INPUT))
            p.end()
        except Exception:
            pass
        super().paintEvent(e)


class _FileList(_OpaqueView, QListWidget):
    """图标视图文件列表。"""


class _FileTree(_OpaqueView, QTreeWidget):
    """列表视图：名称 / 修改日期 / 类型 / 大小 详细字段，便于对比文件。"""


DEFAULT_W = 620
DEFAULT_H = 250
HEAD_H = 32
TAB_H = 36
MIN_W = 220
MIN_H = 110
ICON_CELL = QSize(68, 56)
LIST_ROW_H = 22
COL_NAME, COL_MTIME, COL_TYPE, COL_SIZE = 0, 1, 2, 3
COL_DEFAULT_W = (220, 132, 64, 84)   # 列表视图各列默认宽度，可拖动表头分隔线调整


def _human_size(n):
    try:
        n = float(n)
    except Exception:
        return ""
    if n < 1024:
        return "%d B" % int(n)
    for unit in ("KB", "MB", "GB", "TB"):
        n /= 1024.0
        if n < 1024 or unit == "TB":
            return "%.1f %s" % (n, unit)
    return "%.1f TB" % n


def _file_meta(path):
    """返回 (修改日期, 类型, 大小) 三个展示字段。"""
    try:
        st = os.stat(path)
        mtime = time.strftime("%Y-%m-%d %H:%M", time.localtime(st.st_mtime))
        if os.path.isdir(path):
            return mtime, "文件夹", "—"
        ext = os.path.splitext(path)[1].lower()
        kind = ext[1:].upper() if ext else "文件"
        return mtime, kind, _human_size(st.st_size)
    except Exception:
        return "", "", ""

SORT_MODES = [
    ("name", "按名称 A → Z"),
    ("mtime", "按修改时间 新 → 旧"),
    ("size", "按大小 大 → 小"),
    ("type", "按类型"),
]


def _file_icon(path):
    try:
        if path and os.path.exists(path):
            return QFileIconProvider().icon(QFileInfo(path))
    except Exception:
        pass
    return QIcon()


def _item_path(item):
    """兼容图标视图 QListWidgetItem 与列表视图 QTreeWidgetItem 的路径读取。"""
    if item is None:
        return None
    try:
        if isinstance(item, QTreeWidgetItem):
            return item.data(COL_NAME, Qt.UserRole)
        return item.data(Qt.UserRole)
    except Exception:
        return None


def _sort_key(mode):
    if mode == "mtime":
        return lambda p: (-os.path.getmtime(p), os.path.basename(p).lower())
    if mode == "size":
        def sz(p):
            try:
                return -os.path.getsize(p)
            except Exception:
                return 0
        return lambda p: (sz(p), os.path.basename(p).lower())
    if mode == "type":
        return lambda p: (os.path.splitext(p)[1].lower(), os.path.basename(p).lower())
    return lambda p: os.path.basename(p).lower()


class _Grip(QSizeGrip):
    def paintEvent(self, e):
        p = QPainter(self)
        p.setPen(QColor(theme.TEXT_SEC))
        w, h = self.width(), self.height()
        for i in range(3):
            p.drawLine(w - 3 - i * 4, h - 3, w - 3, h - 3 - i * 4)


class _ResizeHandle(QWidget):
    """窗口四边/四角的透明拖拽缩放条，支持任意方向调整宽高。"""

    CURSORS = {
        "top": Qt.SizeVerCursor, "bottom": Qt.SizeVerCursor,
        "left": Qt.SizeHorCursor, "right": Qt.SizeHorCursor,
        "top-left": Qt.SizeFDiagCursor, "bottom-right": Qt.SizeFDiagCursor,
        "top-right": Qt.SizeBDiagCursor, "bottom-left": Qt.SizeBDiagCursor,
    }

    def __init__(self, panel, edge):
        super().__init__(panel)
        self.panel = panel
        self.edge = edge
        self._active = False
        self._start_gp = None
        self._start_geo = None
        self.setCursor(self.CURSORS.get(edge, Qt.SizeFDiagCursor))
        self.setMouseTracking(True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setStyleSheet("background:transparent;border:none;")

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self._active = True
            self._start_gp = e.globalPos()
            self._start_geo = self.panel.geometry()
            self.panel._user_resizing = True
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseMoveEvent(self, e):
        if not self._active:
            return
        gp = e.globalPos()
        dx = gp.x() - self._start_gp.x()
        dy = gp.y() - self._start_gp.y()
        g = QRect(self._start_geo)
        if "left" in self.edge:
            new_left = g.left() + dx
            max_left = g.right() - MIN_W + 1
            g.setLeft(min(new_left, max_left))
        if "right" in self.edge:
            new_right = g.right() + dx
            min_right = g.left() + MIN_W - 1
            g.setRight(max(new_right, min_right))
        if "top" in self.edge:
            new_top = g.top() + dy
            max_top = g.bottom() - MIN_H + 1
            g.setTop(min(new_top, max_top))
        if "bottom" in self.edge:
            new_bottom = g.bottom() + dy
            min_bottom = g.top() + MIN_H - 1
            g.setBottom(max(new_bottom, min_bottom))
        self.panel.setGeometry(g)
        e.accept()

    def mouseReleaseEvent(self, e):
        if self._active and e.button() == Qt.LeftButton:
            self._active = False
            self.panel._user_resizing = False
            self.panel._size_timer.start(150)
            e.accept()
            return
        super().mouseReleaseEvent(e)


class BoxPanel(QWidget):
    def __init__(self, manager, only_cat=None, floating=False):
        super().__init__()
        self.manager = manager
        self.config = manager.config
        self._only = only_cat
        self._floating = bool(floating or only_cat)
        self._data = {}
        self._cats = []
        self._current = None
        self._sort_mode = "name"
        self._view_mode = "icon"
        self._suppress_size = False
        self._tab_btn_cats = []
        self._tab_press_idx = -1
        self._tab_press_cat = None
        self._tab_press_pos = None
        self._drag_off = None
        self._user_resizing = False
        self._restoring_cols = False
        self._size_timer = QTimer(self)
        self._size_timer.setSingleShot(True)
        self._size_timer.timeout.connect(self._save_size)
        self._col_timer = QTimer(self)
        self._col_timer.setSingleShot(True)
        self._col_timer.timeout.connect(self._save_col_widths)

        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Tool)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMinimumSize(MIN_W, MIN_H)
        self.setObjectName("boxpanel")
        self._build()
        self._apply_size_from_cfg()
        self._place_handles()

    def _shared_edges(self):
        """返回与其它可见抽屉窗口紧贴的边（left/top），用于合并相邻边框。"""
        edges = set()
        try:
            my = self.mapToGlobal(QPoint(0, 0))
            mx, myy, mw, mh = my.x(), my.y(), self.width(), self.height()
            panels = [self.manager.panel] + list(self.manager.floats.values())
            for o in panels:
                if o is self or o is None or not o.isVisible():
                    continue
                op = o.mapToGlobal(QPoint(0, 0))
                ox, oy, ow, oh = op.x(), op.y(), o.width(), o.height()
                overlap_y = min(myy + mh, oy + oh) - max(myy, oy)
                overlap_x = min(mx + mw, ox + ow) - max(mx, ox)
                # 左侧紧贴：由左侧邻居保留右边框，本窗口隐藏左边框
                if abs((ox + ow) - mx) <= 1 and overlap_y > 24:
                    edges.add("left")
                # 上方紧贴：由上方邻居保留下边框，本窗口隐藏上边框
                if abs((oy + oh) - myy) <= 1 and overlap_x > 24:
                    edges.add("top")
        except Exception:
            pass
        return frozenset(edges)

    def _panel_pixmap(self, edges):
        """缓存面板底图；贴合边用内侧像素覆盖，去掉相邻窗口的双重边框。"""
        w, h = self.width(), self.height()
        try:
            dpr = max(1.0, float(self.devicePixelRatioF()))
        except Exception:
            dpr = 1.0
        key = (w, h, round(dpr, 2), theme.CURRENT_SKIN, theme.CURRENT_MODE,
               bool(theme.ROUNDED_ENABLED), tuple(sorted(edges)))
        pm = getattr(self, "_bg_cache", None)
        if pm is not None and getattr(self, "_bg_cache_key", None) == key:
            return pm
        # 按屏幕缩放绘制物理像素底图，避免高 DPI 下细边框发虚
        pw = max(1, int(round(w * dpr)))
        ph = max(1, int(round(h * dpr)))
        pm = QPixmap(pw, ph)
        pm.setDevicePixelRatio(dpr)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        theme.draw_panel(p, QRect(0, 0, w, h))
        p.end()
        strip = 4
        strip_px = max(1, int(round(strip * dpr)))
        painter = QPainter(pm)
        if "left" in edges and pw > strip_px * 2:
            src = pm.copy(strip_px, 0, strip_px, ph)
            src.setDevicePixelRatio(dpr)
            painter.drawPixmap(QRectF(0, 0, strip, h), src,
                               QRectF(0, 0, strip, h))
        if "top" in edges and ph > strip_px * 2:
            src = pm.copy(0, strip_px, pw, strip_px)
            src.setDevicePixelRatio(dpr)
            painter.drawPixmap(QRectF(0, 0, w, strip), src,
                               QRectF(0, 0, w, strip))
        painter.end()
        self._bg_cache = pm
        self._bg_cache_key = key
        return pm

    def paintEvent(self, e):
        p = QPainter(self)
        p.drawPixmap(0, 0, self._panel_pixmap(self._shared_edges()))
        p.end()

    # ---------- 构建界面 ----------
    def _build(self):
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        # 顶部栏
        head = QWidget()
        self._head = head
        head.setFixedHeight(HEAD_H)
        head.setStyleSheet("background:transparent;border:none;")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(12, 4, 8, 2)
        hl.setSpacing(4)
        bar = QWidget()
        bar.setFixedSize(2, 13)
        bar.setStyleSheet("background:%s;" % theme.ACCENT)
        bar.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(bar)
        title_txt = "桌面抽屉" if not self._floating else "【%s】抽屉" % self._only
        self._title_full = title_txt
        title = QLabel(title_txt)
        self.title_lbl = title
        title.setStyleSheet("color:%s;font-size:9pt;font-weight:600;"
                            "background:transparent;" % theme.TEXT)
        title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(title)
        self.lb_total = QLabel("")
        self.lb_total.setStyleSheet("color:%s;font-size:7.5pt;"
                                    "background:transparent;" % theme.TEXT_SEC)
        self.lb_total.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(self.lb_total)
        hl.addStretch()

        self._head_btns = []

        def hbtn(text, tip, cb):
            b = QPushButton(text)
            self._head_btns.append(b)
            b.setFixedHeight(20)
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(
                "QPushButton{background:transparent;border:1px solid transparent;"
                "border-radius:%s;color:%s;font-size:8pt;padding:0 6px;}"
                "QPushButton:hover{background:%s;border-color:%s;color:%s;}"
                % (theme.RADIUS, theme.TEXT_SEC, theme.BG_HOVER,
                   theme.BORDER_LIGHT, theme.TEXT))
            b.clicked.connect(cb)
            return b

        if self._floating:
            hl.addWidget(hbtn("收回", "收回到主抽屉窗口（合并为标签）",
                              lambda: self.manager.attach_category(self._only)))
        else:
            self.btn_filter = hbtn("分类 ▾", "选择显示哪些分类 / 恢复关闭的抽屉",
                                   self.show_filter_menu)
            hl.addWidget(self.btn_filter)
        hl.addWidget(hbtn("刷新", "重新扫描桌面文件", self.manager.refresh))
        v.addWidget(head)

        # 标签栏（每个标签内嵌该分类独立的排序/查看按钮）
        tabrow = QWidget()
        self._tabrow = tabrow
        tabrow.setStyleSheet("background:transparent;border:none;")
        th = QHBoxLayout(tabrow)
        th.setContentsMargins(8, 0, 8, 0)
        th.setSpacing(0)
        self.tabs = QTabBar()
        self.tabs.setFixedHeight(TAB_H)
        self.tabs.setExpanding(False)
        self.tabs.setDrawBase(False)
        self.tabs.setMovable(not self._floating)   # 主窗口标签支持拖拽排序
        self.tabs.setElideMode(Qt.ElideNone)
        self.tabs.setUsesScrollButtons(True)
        self.tabs.setStyleSheet(
            "QTabBar{background:transparent;}"
            "QTabBar::tab{background:transparent;color:%s;border:none;"
            "border-bottom:2px solid transparent;padding:4px 4px 4px 8px;"
            "font-size:8.5pt;}"
            "QTabBar::tab:hover{color:%s;}"
            "QTabBar::tab:selected{color:%s;border-bottom:2px solid %s;}"
            % (theme.TEXT_SEC, theme.TEXT, theme.TEXT, theme.ACCENT))
        self.tabs.setToolTip("拖动标签可排序；按住标签拖出标签栏松开，即可独立成窗口")
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.tabs.tabMoved.connect(self._on_tab_moved)
        self.tabs.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tabs.customContextMenuRequested.connect(self._tab_menu)
        self.tabs.installEventFilter(self)
        th.addWidget(self.tabs)
        th.addStretch(1)
        v.addWidget(tabrow)

        lnwrap = QWidget()
        self._lnwrap = lnwrap
        lnwrap.setStyleSheet("background:transparent;border:none;")
        ll = QHBoxLayout(lnwrap)
        ll.setContentsMargins(8, 0, 8, 0)
        ll.setSpacing(0)
        ln = QWidget()
        ln.setFixedHeight(1)
        ln.setStyleSheet("background:%s;" % theme.BORDER)
        ll.addWidget(ln)
        v.addWidget(lnwrap)
        if self._floating:
            # 独立分类窗口标题已表明分类与数量，隐藏单分类标签栏及分隔线
            self._tabrow.hide()
            self._lnwrap.hide()

        # 列表区域：四周留出内边距，避免图标紧贴窗口顶部/边缘
        body = QWidget()
        body.setStyleSheet("background:transparent;border:none;")
        bl = QVBoxLayout(body)
        bl.setContentsMargins(10, 8, 10, 10)
        bl.setSpacing(0)
        self._body_layout = bl

        self.stack = QStackedWidget()
        self.stack.setStyleSheet("QStackedWidget{background:transparent;"
                                 "border:none;}")

        # 图标视图
        self.list = _FileList()
        self.list.setIconSize(QSize(16, 16))
        self.list.setSpacing(0)
        self.list.setUniformItemSizes(True)
        self.list.setMovement(QListWidget.Static)
        self.list.setResizeMode(QListWidget.Adjust)
        self.list.setFocusPolicy(Qt.WheelFocus)
        self.list.itemDoubleClicked.connect(self._open)
        self.list.setContextMenuPolicy(Qt.CustomContextMenu)
        self.list.customContextMenuRequested.connect(self._list_menu)
        self.list.setStyleSheet(
            "QListWidget{background:%s;border:1px solid %s;border-radius:%s;"
            "outline:none;color:%s;padding:4px;}"
            "QListWidget::item{color:%s;padding:0 3px;border:none;}"
            "QListWidget::item:hover{background:%s;}"
            "QListWidget::item:selected{background:%s;}"
            % (theme.BG_INPUT, theme.BORDER, theme.RADIUS, theme.TEXT, theme.TEXT,
               theme.BG_HOVER, theme.BG_PRESS))
        self.stack.addWidget(self.list)

        # 列表视图：名称 / 修改日期 / 类型 / 大小
        self.tree = _FileTree()
        self.tree.setColumnCount(4)
        self.tree.setHeaderLabels(["名称", "修改日期", "类型", "大小"])
        self.tree.setRootIsDecorated(False)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tree.setFocusPolicy(Qt.WheelFocus)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self._tree_menu)
        self.tree.itemDoubleClicked.connect(self._open)
        self.tree.setStyleSheet(
            "QTreeWidget{background:%s;border:1px solid %s;border-radius:%s;"
            "outline:none;color:%s;padding:2px;}"
            "QTreeWidget::item{color:%s;padding:0 2px;border:none;}"
            "QTreeWidget::item:hover{background:%s;}"
            "QTreeWidget::item:selected{background:%s;}"
            "QHeaderView{background:%s;border:none;}"
            "QHeaderView::section{background:%s;color:%s;border:none;"
            "border-bottom:1px solid %s;padding:2px 4px;font-size:8pt;"
            "font-weight:600;}"
            % (theme.BG_INPUT, theme.BORDER, theme.RADIUS, theme.TEXT, theme.TEXT,
               theme.BG_HOVER, theme.BG_PRESS, theme.BG_INPUT, theme.BG_INPUT,
               theme.TEXT_SEC, theme.BORDER))
        hdr = self.tree.header()
        hdr.setStretchLastSection(False)
        hdr.setMinimumSectionSize(36)
        # 全部列设为 Interactive：可拖动表头分隔线自由调整每列宽度
        hdr.setSectionResizeMode(QHeaderView.Interactive)
        hdr.setSectionsClickable(True)
        hdr.setSortIndicatorShown(True)
        hdr.setToolTip("拖动表头列分隔线可调整列宽")
        hdr.sectionClicked.connect(self._on_header_clicked)
        hdr.sectionResized.connect(self._on_section_resized)
        self._hdr = hdr
        self._apply_col_widths()
        self.stack.addWidget(self.tree)

        bl.addWidget(self.stack)
        v.addWidget(body, 1)

        self.grip = _Grip(self)
        self.grip.setFixedSize(12, 12)
        self.grip.setToolTip("拖动调整抽屉窗口大小")
        self.grip.installEventFilter(self)
        for w in (head, self.list.viewport(), self.tree.viewport()):
            w.installEventFilter(self)

        # 四边/四角透明缩放手柄（主窗口与独立分类窗口通用）
        self._handles = {}
        for edge in ("top", "bottom", "left", "right",
                     "top-left", "top-right", "bottom-left", "bottom-right"):
            h = _ResizeHandle(self, edge)
            self._handles[edge] = h
            h.show()

    def _place_handles(self):
        """把八方向缩放手柄贴合到窗口四边/四角，并保持在最上层。"""
        if not getattr(self, "_handles", None):
            return
        w, h = self.width(), self.height()
        edge_px = 6
        corner = 12
        geos = {
            "top": (edge_px, 0, w - edge_px * 2, edge_px),
            "bottom": (edge_px, h - edge_px, w - edge_px * 2, edge_px),
            "left": (0, edge_px, edge_px, h - edge_px * 2),
            "right": (w - edge_px, edge_px, edge_px, h - edge_px * 2),
            "top-left": (0, 0, corner, corner),
            "top-right": (w - corner, 0, corner, corner),
            "bottom-left": (0, h - corner, corner, corner),
            "bottom-right": (w - corner, h - corner, corner, corner),
        }
        for edge, (x, y, ww, hh) in geos.items():
            hd = self._handles.get(edge)
            if hd is None:
                continue
            hd.setGeometry(int(x), int(y), max(1, int(ww)), max(1, int(hh)))
            hd.raise_()

    def showEvent(self, e):
        super().showEvent(e)
        self._place_handles()
        self._update_responsive()
        QTimer.singleShot(0, self._place_handles)

    def _update_responsive(self):
        """窄宽度下的自适应：省略标题、隐藏次要列、收紧边距。"""
        w = self.width()
        compact = w < 330
        try:
            self.lb_total.setVisible(not compact)
        except Exception:
            pass
        try:
            btns = sum(b.sizeHint().width() for b in self._head_btns)
            total_w = 0 if compact else self.lb_total.sizeHint().width() + 4
            avail = w - 20 - 2 - 16 - btns - total_w
            self.title_lbl.setText(self.title_lbl.fontMetrics().elidedText(
                self._title_full, Qt.ElideRight, max(18, avail)))
        except Exception:
            pass
        try:
            self.tree.setColumnHidden(COL_TYPE, w < 380)
        except Exception:
            pass
        try:
            left = 6 if w < 300 else 10
            top = 6 if w < 240 else 8
            self._body_layout.setContentsMargins(left, top, left, 8)
        except Exception:
            pass

    def _install_tab_btn(self, idx, cat):
        btn = QPushButton("▾", self.tabs)
        btn.setFixedSize(18, 18)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setToolTip("排序 / 查看方式")
        btn.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:%s;"
            "font-size:9pt;padding:0;}"
            "QPushButton:hover{background:%s;color:%s;border-radius:%s;}"
            % (theme.TEXT_SEC, theme.BG_HOVER, theme.TEXT, theme.RADIUS))
        btn.clicked.connect(lambda _, c=cat, b=btn: self._sort_menu(c, b))
        self.tabs.setTabButton(idx, QTabBar.RightSide, btn)

    # ---------- 缩放/位置 ----------
    def _apply_size_from_cfg(self):
        self._suppress_size = True
        try:
            cfg = self.config.get("boxes", {})
            if self._floating:
                self.resize(DEFAULT_W, DEFAULT_H)
                return
            sz = cfg.get("panel")
            if isinstance(sz, list) and len(sz) == 2:
                self.resize(max(MIN_W, int(sz[0])), max(MIN_H, int(sz[1])))
            else:
                self.resize(DEFAULT_W, DEFAULT_H)
        finally:
            self._suppress_size = False

    def apply_default_width(self, width):
        """未手动调整过宽度时，主格子窗口宽度跟随顶部工具条保持一致。"""
        if self._floating or not width or width < MIN_W:
            return
        cfg = self.config.get("boxes") or {}
        if cfg.get("panel_custom"):
            return
        if self.width() == int(width):
            return
        self._size_timer.stop()
        self._suppress_size = True
        try:
            self.resize(int(width), self.height())
        finally:
            self._suppress_size = False

    def moveEvent(self, e):
        super().moveEvent(e)
        if self._floating:
            self._size_timer.start(500)
        self._notify_sibling_panels()

    def _notify_sibling_panels(self):
        try:
            self.manager.refresh_panel_edges()
        except Exception:
            pass

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._notify_sibling_panels()
        try:
            self.grip.move(self.width() - self.grip.width() - 3,
                           self.height() - self.grip.height() - 3)
            self.grip.raise_()
        except Exception:
            pass
        self._place_handles()
        self._update_responsive()
        if not self._suppress_size and (self._floating or self._user_resizing):
            self._size_timer.start(400)

    def _save_size(self):
        cfg = self.config.get("boxes")
        if not isinstance(cfg, dict):
            return
        if self._floating and self._only:
            fg = cfg.get("float_geom")
            if not isinstance(fg, dict):
                fg = {}
                cfg["float_geom"] = fg
            g = self.geometry()
            fg[self._only] = [g.x(), g.y(), g.width(), g.height()]
        else:
            cfg["panel"] = [self.width(), self.height()]
            cfg["panel_custom"] = True
        self.config.save()

    # ---------- 列表列宽（可拖动，自动记忆） ----------
    def _apply_col_widths(self):
        self._restoring_cols = True
        try:
            cfg = self.config.get("boxes") or {}
            saved = cfg.get("col_widths")
            if isinstance(saved, (list, tuple)) and len(saved) == 4:
                widths = [max(36, int(w)) for w in saved]
            else:
                widths = list(COL_DEFAULT_W)
            for i, w in enumerate(widths):
                self.tree.setColumnWidth(i, w)
        except Exception:
            pass
        finally:
            self._restoring_cols = False

    def _on_section_resized(self, *_):
        if not self._restoring_cols:
            self._col_timer.start(400)

    def _save_col_widths(self):
        cfg = self.config.get("boxes")
        if not isinstance(cfg, dict):
            return
        widths = [max(36, int(self.tree.columnWidth(i))) for i in range(4)]
        if cfg.get("col_widths") == widths:
            return
        cfg["col_widths"] = widths
        # 静默保存，避免触发工具条重建
        self.config.save(notify=False)

    def eventFilter(self, obj, ev):
        t = ev.type()
        # 右下角缩放手柄：标记为用户手动调整尺寸
        if obj is getattr(self, "grip", None):
            if t == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
                self._user_resizing = True
            elif t == QEvent.MouseButtonRelease and ev.button() == Qt.LeftButton:
                self._user_resizing = False
                self._size_timer.start(200)
            return super().eventFilter(obj, ev)
        # 标签栏：按住标签拖出标签栏后松开 → 独立成窗口
        if obj is self.tabs:
            if t == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
                idx = self.tabs.tabAt(ev.pos())
                if 0 <= idx < len(self._cats):
                    self._tab_press_idx = idx
                    self._tab_press_cat = self._cats[idx]
                    self._tab_press_pos = ev.pos()
                else:
                    self._tab_press_idx = -1
                    self._tab_press_cat = None
                return super().eventFilter(obj, ev)
            if t == QEvent.MouseButtonRelease and ev.button() == Qt.LeftButton:
                cat = self._tab_press_cat
                idx = self._tab_press_idx
                moved = (self._tab_press_pos is not None and
                         (ev.pos() - self._tab_press_pos).manhattanLength() >= 16)
                p = ev.pos()
                outside = (p.y() < -4 or p.y() > self.tabs.height() + 4 or
                           p.x() < -4 or p.x() > self.tabs.width() + 4)
                self._tab_press_idx = -1
                self._tab_press_cat = None
                self._tab_press_pos = None
                if (not self._floating) and moved and outside and \
                        cat and idx >= 0:
                    gp = ev.globalPos()
                    QTimer.singleShot(
                        0, lambda c=cat, g=gp: self.manager.detach_category(c, g))
                return super().eventFilter(obj, ev)
            return super().eventFilter(obj, ev)

        if t in (QEvent.MouseButtonPress, QEvent.MouseMove,
                 QEvent.MouseButtonRelease):
            gp = ev.globalPos()
            # 主抽屉窗口与独立分类窗口：按住顶栏空白处均可拖动并磁吸
            if obj is self._head:
                if t == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
                    edge = theme.edge_at(self, self.mapFromGlobal(gp))
                    if edge:
                        theme.begin_resize(self, edge, gp)
                        return True
                    self._drag_off = gp - self.pos()
                    return True
                if t == QEvent.MouseMove and self._drag_off is not None and \
                        (ev.buttons() & Qt.LeftButton):
                    raw = gp - self._drag_off
                    target = theme.snap_move(self, raw)
                    self.move(theme.clamp_to_screen(self, target))
                    return True
                if t == QEvent.MouseButtonRelease:
                    if getattr(self, "_resize_edge", None):
                        theme.end_resize(self)
                        return True
                    if self._drag_off is not None:
                        self._drag_off = None
                        if self._floating:
                            self._size_timer.start(200)
                        else:
                            self.manager.save_panel_pos()
                        return True
            lp = self.mapFromGlobal(gp)
            if t == QEvent.MouseButtonPress:
                if ev.button() == Qt.LeftButton:
                    edge = theme.edge_at(self, lp)
                    if edge:
                        theme.begin_resize(self, edge, gp)
                        return True
            elif t == QEvent.MouseMove:
                if getattr(self, "_resize_edge", None):
                    theme.apply_resize(self, gp, MIN_W, MIN_H)
                    return True
            elif t == QEvent.MouseButtonRelease:
                if getattr(self, "_resize_edge", None):
                    theme.end_resize(self)
                    return True
        return super().eventFilter(obj, ev)

    def on_resized(self):
        self._size_timer.start(300)

    # ---------- 数据/标签 ----------
    def set_data(self, data):
        """data 为 {分类: [文件路径]}；排序与查看方式按分类各自独立读取。"""
        self._data = data
        cfg = self.config.get("boxes") or {}
        hidden = set(cfg.get("closed", []) or [])
        total = sum(len(v) for v in data.values())
        if self._floating:
            cats = [self._only] if self._only else []
            n = len(data.get(self._only, []))
            self.lb_total.setText("  ·  %d 项" % n)
            prev = self._only
        else:
            self.lb_total.setText("  ·  共 %d 项" % total)
            detached = set(cfg.get("detached", []) or [])
            cats = [c for c in org.CAT_NAMES
                    if data.get(c) and c not in hidden and c not in detached]
            order = cfg.get("tab_order") or []
            if isinstance(order, list) and order:
                cats.sort(key=lambda c: order.index(c) if c in order
                          else len(order))
            prev = self._current
            if prev not in cats:
                saved = cfg.get("tab")
                prev = saved if saved in cats else (cats[0] if cats else None)
        self._cats = cats

        same = (self.tabs.count() == len(cats) and
                all(self.tabs.tabText(i).split("  ")[0] == cats[i]
                    for i in range(len(cats))))
        self.tabs.blockSignals(True)
        if not same:
            while self.tabs.count() > 0:
                self.tabs.removeTab(0)
            self._tab_btn_cats = []
            for c in cats:
                txt = "%s  %d" % (c, len(data.get(c, [])))
                i = self.tabs.addTab(txt)
                self._install_tab_btn(i, c)
                self._tab_btn_cats.append(c)
        else:
            for i, c in enumerate(cats):
                txt = "%s  %d" % (c, len(data.get(c, [])))
                if self.tabs.tabText(i) != txt:
                    self.tabs.setTabText(i, txt)
                if (i >= len(self._tab_btn_cats) or
                        self._tab_btn_cats[i] != c or
                        self.tabs.tabButton(i, QTabBar.RightSide) is None):
                    self._install_tab_btn(i, c)
                    if i < len(self._tab_btn_cats):
                        self._tab_btn_cats[i] = c
                    else:
                        self._tab_btn_cats.append(c)
        if cats:
            idx = cats.index(prev) if prev in cats else 0
            self.tabs.setCurrentIndex(idx)
            self._current = cats[idx]
        else:
            self._current = None
        self.tabs.blockSignals(False)
        self._show_current()
        if not cats:
            self.list.clear()
            self.tree.clear()
            self.lb_total.setText("  ·  桌面已经很整洁")

    def _on_tab_changed(self, idx):
        if 0 <= idx < len(self._cats):
            self._current = self._cats[idx]
            if not self._floating:
                cfg = self.config.get("boxes")
                if isinstance(cfg, dict):
                    cfg["tab"] = self._current
                    self.config.save()
        self._show_current()

    def _on_tab_moved(self, from_idx, to_idx):
        """拖拽调整标签顺序后保存。"""
        if self._floating:
            return
        if not (0 <= from_idx < len(self._cats) and
                0 <= to_idx < len(self._cats)):
            return
        cat = self._cats.pop(from_idx)
        self._cats.insert(to_idx, cat)
        if len(self._tab_btn_cats) == len(self._cats):
            b = self._tab_btn_cats.pop(from_idx)
            self._tab_btn_cats.insert(to_idx, b)
        cfg = self.config.get("boxes")
        if isinstance(cfg, dict):
            cfg["tab_order"] = list(self._cats)
            idx = self.tabs.currentIndex()
            if 0 <= idx < len(self._cats):
                self._current = self._cats[idx]
                cfg["tab"] = self._current
            self.config.save()

    def _tab_menu(self, pos):
        idx = self.tabs.tabAt(pos)
        m = QMenu(self)
        if 0 <= idx < len(self._cats):
            cat = self._cats[idx]
            if self._floating:
                a = QAction("收回主抽屉窗口", m)
                a.triggered.connect(
                    lambda: self.manager.attach_category(cat))
                m.addAction(a)
            else:
                a = QAction("拖出为独立窗口", m)
                a.triggered.connect(
                    lambda: self.manager.detach_category(cat, QCursor.pos()))
                m.addAction(a)
                a = QAction("隐藏「%s」标签" % cat, m)
                a.triggered.connect(lambda: self._hide_cat(cat))
                m.addAction(a)
        if not self._floating:
            a2 = QAction("全部显示（恢复已关闭的抽屉）", m)
            a2.triggered.connect(self.manager.show_all_categories)
            m.addAction(a2)
        m.exec_(self.tabs.mapToGlobal(pos))

    def _hide_cat(self, cat):
        closed = self.config.get("boxes").setdefault("closed", [])
        if cat not in closed:
            closed.append(cat)
        self.config.save()
        self.manager.refresh()

    def show_filter_menu(self):
        if not hasattr(self, "btn_filter"):
            return
        m = QMenu(self)
        cfg = self.config.get("boxes", {})
        hidden = set(cfg.get("closed", []) or [])
        detached = set(cfg.get("detached", []) or [])
        for c in org.CAT_NAMES:
            n = len(self._data.get(c, []))
            if c in detached:
                a = QAction("收回「%s」独立窗口（%d）" % (c, n), m)
                a.triggered.connect(
                    lambda _, cat=c: self.manager.attach_category(cat))
                m.addAction(a)
                continue
            a = QAction("%s（%d）" % (c, n), m)
            a.setCheckable(True)
            a.setChecked(c not in hidden)
            a.triggered.connect(lambda _, cat=c: self._toggle_cat(cat))
            m.addAction(a)
        m.addSeparator()
        a = QAction("全部显示（恢复已关闭的抽屉）", m)
        a.triggered.connect(self.manager.show_all_categories)
        m.addAction(a)
        if self.config.get("boxes", {}).get("detached"):
            a = QAction("收回全部独立窗口", m)
            a.triggered.connect(self.manager.attach_all)
            m.addAction(a)
        m.exec_(self.btn_filter.mapToGlobal(self.btn_filter.rect().bottomLeft()))

    def _toggle_cat(self, cat):
        closed = self.config.get("boxes").setdefault("closed", [])
        if cat in closed:
            closed.remove(cat)
        else:
            closed.append(cat)
        self.config.save()
        self.manager.refresh()

    def _sort_menu(self, cat, anchor=None):
        if not cat:
            return
        cur_sort = self.manager.get_sort(cat)
        cur_view = self.manager.get_view(cat)
        m = QMenu(self)
        for key, label in SORT_MODES:
            a = QAction(label, m)
            a.setCheckable(True)
            a.setChecked(key == cur_sort)
            a.triggered.connect(
                lambda _, k=key, c=cat: self.manager.set_sort(c, k))
            m.addAction(a)
        m.addSeparator()
        for key, label in (("icon", "查看：图标"), ("list", "查看：列表")):
            a = QAction(label, m)
            a.setCheckable(True)
            a.setChecked(key == cur_view)
            a.triggered.connect(
                lambda _, k=key, c=cat: self.manager.set_view(c, k))
            m.addAction(a)
        if anchor is not None:
            pos = anchor.mapToGlobal(QPoint(0, anchor.height() + 2))
        else:
            pos = QCursor.pos()
        m.exec_(pos)

    def show_sort_menu(self):
        self._sort_menu(self._current or self._only or "", None)

    # ---------- 列表渲染 ----------
    def _on_header_clicked(self, col):
        mode = {COL_NAME: "name", COL_MTIME: "mtime",
                COL_TYPE: "type", COL_SIZE: "size"}.get(col)
        if mode and self._current:
            self.manager.set_sort(self._current, mode)

    def _show_current(self):
        self.list.clear()
        self.tree.clear()
        if not self._current:
            self._update_responsive()
            return
        cat = self._current
        self._sort_mode = self.manager.get_sort(cat)
        self._view_mode = self.manager.get_view(cat)
        items = list(self._data.get(cat, []))
        try:
            items = sorted(items, key=_sort_key(self._sort_mode))
        except Exception:
            pass
        if self._view_mode == "list":
            self.stack.setCurrentWidget(self.tree)
            col = {"name": COL_NAME, "mtime": COL_MTIME,
                   "type": COL_TYPE, "size": COL_SIZE}.get(self._sort_mode,
                                                           COL_NAME)
            order = (Qt.DescendingOrder
                     if self._sort_mode in ("mtime", "size")
                     else Qt.AscendingOrder)
            try:
                # 只更新指示箭头，避免触发额外的排序刷新
                hdr = self.tree.header()
                hdr.blockSignals(True)
                hdr.setSortIndicator(col, order)
                hdr.blockSignals(False)
            except Exception:
                pass
            for path in items:
                name = os.path.basename(path)
                mtime, kind, size = _file_meta(path)
                it = QTreeWidgetItem([name, mtime, kind, size])
                it.setIcon(COL_NAME, _file_icon(path))
                it.setData(COL_NAME, Qt.UserRole, path)
                it.setToolTip(COL_NAME, path)
                it.setTextAlignment(COL_SIZE, Qt.AlignRight | Qt.AlignVCenter)
                it.setSizeHint(COL_NAME, QSize(0, LIST_ROW_H))
                self.tree.addTopLevelItem(it)
        else:
            self.stack.setCurrentWidget(self.list)
            self.list.setViewMode(QListWidget.IconMode)
            self.list.setGridSize(ICON_CELL)
            self.list.setIconSize(QSize(24, 24))
            self.list.setWordWrap(True)
            self.list.setSpacing(0)
            for path in items:
                name = os.path.basename(path)
                it = QListWidgetItem(_file_icon(path), name)
                it.setData(Qt.UserRole, path)
                it.setToolTip(path)
                self.list.addItem(it)
        self._update_responsive()

    # ---------- 操作 ----------
    def _open(self, item, column=0):
        path = _item_path(item)
        if not path:
            return
        if not win_api.launch(path):
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.warning(self, "无法打开",
                                "无法打开该项目：\n%s" % path)

    def _move_out(self, path):
        desktop = win_api.get_desktop_dirs()[0]
        dst = org.unique_path(os.path.join(desktop, os.path.basename(path)))
        try:
            shutil.move(path, dst)
        except Exception:
            pass
        self.manager.refresh()

    def _list_menu(self, pos):
        self._menu(self.list.itemAt(pos),
                   self.list.viewport().mapToGlobal(pos))

    def _tree_menu(self, pos):
        self._menu(self.tree.itemAt(pos),
                   self.tree.viewport().mapToGlobal(pos))

    EDITABLE_EXTS = {
        ".txt", ".md", ".markdown", ".json", ".html", ".htm", ".bat",
        ".cmd", ".ini", ".cfg", ".log", ".csv", ".xml", ".yml", ".yaml",
        ".py", ".js", ".css", ".sql", ".sh", ".ps1",
    }

    def _rename_item(self, path):
        old_name = os.path.basename(path)
        folder = os.path.dirname(path)
        new_name, ok = QInputDialog.getText(self, "重命名", "新名称：",
                                            text=old_name)
        if not ok:
            return
        new_name = new_name.strip()
        if not new_name or new_name == old_name:
            return
        if any(ch in new_name for ch in '/\\:*?"<>|'):
            QMessageBox.warning(self, "名称无效",
                                "名称不能包含 \\ / : * ? \" < > |")
            return
        if os.path.isfile(path) and not os.path.splitext(new_name)[1] \
                and os.path.splitext(old_name)[1]:
            new_name += os.path.splitext(old_name)[1]
        dst = os.path.join(folder, new_name)
        if os.path.exists(dst) and os.path.normcase(
                os.path.abspath(dst)) != os.path.normcase(os.path.abspath(path)):
            QMessageBox.warning(self, "重命名失败", "目标已存在：\n%s" % new_name)
            return
        try:
            os.rename(path, dst)
        except Exception as e:
            QMessageBox.warning(self, "重命名失败", str(e))
            return
        self.manager.refresh()

    def _delete_item(self, path):
        name = os.path.basename(path)
        is_dir = os.path.isdir(path)
        ret = QMessageBox.question(
            self, "删除", "确定删除%s「%s」吗？\n删除后无法恢复。" %
            ("文件夹" if is_dir else "文件", name),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ret != QMessageBox.Yes:
            return
        try:
            if is_dir:
                shutil.rmtree(path)
            else:
                os.remove(path)
        except Exception as e:
            QMessageBox.warning(self, "删除失败", str(e))
            return
        self.manager.refresh()

    def _edit_in_notes(self, path):
        app = getattr(self.manager, "app", None)
        if app is not None and hasattr(app, "edit_file_in_notes"):
            app.edit_file_in_notes(path)
        else:
            win_api.launch(path)

    def _menu(self, it, gpos):
        m = QMenu(self)
        path = _item_path(it)
        if path:
            a1 = QAction("打开", m)
            a1.triggered.connect(lambda: win_api.launch(path))
            m.addAction(a1)
            if os.path.isfile(path) and os.path.splitext(
                    path)[1].lower() in self.EDITABLE_EXTS:
                a_edit = QAction("用笔记编辑…", m)
                a_edit.triggered.connect(lambda: self._edit_in_notes(path))
                m.addAction(a_edit)
            a_rename = QAction("重命名…", m)
            a_rename.triggered.connect(lambda: self._rename_item(path))
            a_delete = QAction("删除…", m)
            a_delete.triggered.connect(lambda: self._delete_item(path))
            a2 = QAction("打开所在文件夹", m)
            a2.triggered.connect(lambda: win_api.launch(os.path.dirname(path)))
            a3 = QAction("移出抽屉（放回桌面）", m)
            a3.triggered.connect(lambda: self._move_out(path))
            m.addAction(a_rename)
            m.addAction(a2)
            m.addSeparator()
            m.addAction(a3)
            m.addAction(a_delete)
            m.addSeparator()
        if self._current:
            a4 = QAction("排序 / 查看方式…", m)
            a4.triggered.connect(self.show_sort_menu)
            m.addAction(a4)
        a5 = QAction("刷新", m)
        a5.triggered.connect(self.manager.refresh)
        m.addAction(a5)
        m.exec_(gpos)


class BoxManager:
    def __init__(self, config, app=None):
        self.config = config
        self.app = app
        self.dock = None
        self._dock_visible = True
        self.floats = {}          # 独立出来的分类窗口 {分类: BoxPanel}
        self._pending_pos = {}    # 拖出时鼠标落点
        if not isinstance(self.config.get("boxes"), dict):
            self.config.set("boxes", {})
        cfg = self.config.get("boxes")
        cfg.setdefault("enabled", True)
        cfg.setdefault("closed", [])
        cfg.setdefault("sort", "name")
        cfg.setdefault("view", "icon")
        if not isinstance(cfg.get("sort_map"), dict):
            cfg["sort_map"] = {}
        if not isinstance(cfg.get("view_map"), dict):
            cfg["view_map"] = {}
        cfg.setdefault("tab", None)
        cfg.setdefault("panel", None)
        cfg.setdefault("panel_custom", False)
        cfg.setdefault("panel_pos", None)
        cfg.setdefault("panel_pos_custom", False)
        if not isinstance(cfg.get("detached"), list):
            cfg["detached"] = []
        if not isinstance(cfg.get("float_geom"), dict):
            cfg["float_geom"] = {}
        self.panel = BoxPanel(self)

    def _cfg(self):
        return self.config.get("boxes")

    def get_sort(self, cat):
        cfg = self._cfg()
        m = cfg.get("sort_map") or {}
        return m.get(cat) or cfg.get("sort", "name")

    def get_view(self, cat):
        cfg = self._cfg()
        m = cfg.get("view_map") or {}
        return m.get(cat) or cfg.get("view", "icon")

    def set_dock(self, dock):
        self.dock = dock
        if dock is not None:
            self.panel.apply_default_width(dock.width())

    def is_enabled(self):
        return bool(self.config.get("boxes").get("enabled"))

    def set_dock_visible(self, vis):
        self._dock_visible = bool(vis)
        if not self._dock_visible:
            self.panel.hide()
            for f in self.floats.values():
                f.hide()
        elif self.is_enabled():
            self.refresh()

    def set_enabled(self, on):
        self.config.get("boxes")["enabled"] = on
        self.config.save()
        if on:
            self.refresh()
        else:
            self.panel.hide()
            for f in self.floats.values():
                f.hide()

    def set_sort(self, cat, mode):
        """仅设置指定分类的排序方式（各分类互相独立）。"""
        cfg = self._cfg()
        m = cfg.setdefault("sort_map", {})
        m[cat or ""] = mode
        self.config.save()
        self.refresh()

    def set_view(self, cat, view):
        """仅设置指定分类的查看方式（各分类互相独立）。"""
        cfg = self._cfg()
        m = cfg.setdefault("view_map", {})
        m[cat or ""] = view
        self.config.save()
        self.refresh()

    def show_all_categories(self):
        self.config.get("boxes")["closed"] = []
        self.config.save()
        self.refresh()

    def hide_all(self):
        self.panel.hide()
        for f in self.floats.values():
            f.hide()

    # ---------- 拖出 / 收回独立分类窗口 ----------
    def detach_category(self, cat, global_pos=None):
        if cat not in org.CAT_NAMES:
            return
        cfg = self._cfg()
        det = cfg.setdefault("detached", [])
        if cat not in det:
            det.append(cat)
        closed = cfg.get("closed") or []
        if cat in closed:
            closed.remove(cat)
        self.config.save()
        if global_pos is not None:
            self._pending_pos[cat] = QPoint(global_pos)
        self.refresh()

    def attach_category(self, cat):
        cfg = self._cfg()
        det = cfg.get("detached") or []
        if cat in det:
            det.remove(cat)
        self.config.save()
        f = self.floats.pop(cat, None)
        if f is not None:
            f.hide()
            f.deleteLater()
        self.refresh()

    def attach_all(self):
        cfg = self._cfg()
        cfg["detached"] = []
        self.config.save()
        for f in list(self.floats.values()):
            f.hide()
            f.deleteLater()
        self.floats.clear()
        self.refresh()

    def _place_float(self, cat, f):
        cfg = self._cfg()
        gmap = cfg.get("float_geom")
        if not isinstance(gmap, dict):
            gmap = {}
            cfg["float_geom"] = gmap
        geom = gmap.get(cat)
        gp = self._pending_pos.pop(cat, None)
        if gp is not None:
            w = self.dock.width() if (self.dock and
                                      self.dock.width() >= MIN_W) else 520
            h = 280
            f._suppress_size = True
            f.resize(w, h)
            f._suppress_size = False
            pos = theme.clamp_to_screen(f, QPoint(gp.x() - 60, gp.y() - 18))
            f.move(pos)
            gmap[cat] = [f.x(), f.y(), f.width(), f.height()]
        elif isinstance(geom, list) and len(geom) == 4:
            f._suppress_size = True
            f.resize(max(MIN_W, int(geom[2])), max(MIN_H, int(geom[3])))
            f._suppress_size = False
            pos = theme.clamp_to_screen(f, QPoint(int(geom[0]), int(geom[1])))
            f.move(pos)
        else:
            w = self.dock.width() if (self.dock and
                                      self.dock.width() >= MIN_W) else DEFAULT_W
            f._suppress_size = True
            f.resize(w, 280)
            f._suppress_size = False
            if self.dock:
                pos = QPoint(self.dock.x() + 24,
                             self.dock.y() + self.dock.height() + 24)
            else:
                pos = QPoint(120, 120)
            f.move(theme.clamp_to_screen(f, pos))

    def _ensure_floats(self):
        cfg = self._cfg()
        det = [c for c in (cfg.get("detached") or []) if c in org.CAT_NAMES]
        for cat in list(self.floats):
            if cat not in det:
                f = self.floats.pop(cat)
                f.hide()
                f.deleteLater()
        for cat in det:
            if cat not in self.floats:
                self.floats[cat] = BoxPanel(self, only_cat=cat, floating=True)

    def organize_now(self):
        return org.organize_now()

    def restore_to_desktop(self):
        return org.restore_to_desktop()

    def save_panel_pos(self):
        """记录用户手动拖动后的主抽屉位置（静默保存，避免工具条重建闪动）。"""
        cfg = self._cfg()
        g = self.panel.geometry()
        cfg["panel_pos"] = [g.x(), g.y()]
        cfg["panel_pos_custom"] = True
        self.config.save(notify=False)

    def follow_dock(self):
        d = self.dock
        if d is None or not d.isVisible():
            return
        # 未手动调整宽度时，格子主窗口默认与顶部工具条等宽
        self.panel.apply_default_width(d.width())
        cfg = self._cfg()
        if cfg.get("panel_pos_custom") and isinstance(cfg.get("panel_pos"), list) \
                and len(cfg["panel_pos"]) == 2:
            # 用户手动放置过主抽屉：保持其位置，仅做屏幕范围保护
            try:
                pos = QPoint(int(cfg["panel_pos"][0]), int(cfg["panel_pos"][1]))
                pos = theme.clamp_to_screen(self.panel, pos)
                if self.panel.pos() != pos:
                    self.panel.move(pos)
            except Exception:
                pass
            return
        scr = theme.screen_for(d.frameGeometry().center()) \
            or QApplication.primaryScreen()
        g = scr.availableGeometry()
        w, h = self.panel.width(), self.panel.height()
        if w > g.width() - 8:
            w = max(MIN_W, g.width() - 8)
            self.panel._suppress_size = True
            self.panel.resize(w, h)
            self.panel._suppress_size = False
        x = d.x()
        y = d.y() + d.height() + 4
        x = max(g.left() + 4, min(x, g.right() - w - 3))
        if y + h > g.bottom():
            y = max(g.top() + 4, g.bottom() - h - 3)
        self.panel.move(x, y)

    def refresh(self):
        if not self.is_enabled():
            self.panel.hide()
            for f in self.floats.values():
                f.hide()
            return
        data = org.scan_desktop()
        self._ensure_floats()
        self.panel.set_data(data)
        visible = self._dock_visible and (self.dock is None or
                                          self.dock.isVisible())
        for cat, f in list(self.floats.items()):
            f.set_data(data)
            if visible:
                if not f.isVisible():
                    self._place_float(cat, f)
                    f.show()
            else:
                f.hide()
        if visible:
            if not self.panel.isVisible():
                self.panel.show()
            self.follow_dock()
        self.refresh_panel_edges()

    def refresh_panel_edges(self):
        """窗口位置/显隐变化后刷新所有抽屉窗口，重新计算相邻合并边框。"""
        for p in [self.panel] + list(self.floats.values()):
            if p is not None:
                p.update()

    def reset_layout(self):
        cfg = self.config.get("boxes")
        cfg["closed"] = []
        cfg["panel"] = None
        cfg["panel_custom"] = False
        cfg["panel_pos"] = None
        cfg["panel_pos_custom"] = False
        cfg["tab"] = None
        cfg["detached"] = []
        self.config.save()
        for f in list(self.floats.values()):
            f.hide()
            f.deleteLater()
        self.floats.clear()
        self.panel._apply_size_from_cfg()
        if self.dock is not None:
            self.panel.apply_default_width(self.dock.width())
        self.refresh()
