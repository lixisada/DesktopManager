# -*- coding: utf-8 -*-
"""桌面管家 · 常驻工具条（唯一主界面）。

顶部常驻、可拖动、边缘磁吸；集中放所有功能和快捷启动图标。
点击「整理」直接把桌面未归类文件归类进对应桌面格子。
"""
import os
from PyQt5.QtCore import (Qt, QSize, QPoint, QEvent, QTimer,
                          QPointF, QRectF, QMimeData)
from PyQt5.QtGui import QPainter, QColor, QPen, QDrag
from PyQt5.QtWidgets import (QWidget, QLabel, QPushButton, QHBoxLayout,
                             QGridLayout, QMenu, QAction, QToolButton,
                             QApplication, QDialog)

from utils import theme, win_api
from utils.icons import high_res_file_icon
from modules.quick_launch import builtin_apps, installed_apps, AppPickerDialog

BAR_H = 38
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

    def dragEnterEvent(self, e):
        if e.mimeData().hasFormat(self.MIME):
            e.setDropAction(Qt.MoveAction)
            e.accept()
            self._drop_idx = self._index_at(e.pos())
            self.update()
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
        else:
            e.ignore()

    def dragLeaveEvent(self, e):
        self._drop_idx = None
        self.update()
        super().dragLeaveEvent(e)

    def dropEvent(self, e):
        if not e.mimeData().hasFormat(self.MIME):
            e.ignore()
            return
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


class DesktopDock(theme.DragMixin, QWidget):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                            Qt.Tool)
        self.setAttribute(Qt.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("dock")
        self._build()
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
            "border-radius:%s;font-size:8pt;padding:0 10px;}"
            "QPushButton:hover{background:%s;}"
            % (theme.ACCENT, theme.ACCENT, theme.RADIUS, theme.ACCENT_HOVER))
        b.clicked.connect(cb)
        return b

    def _build(self):
        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 4, 8, 4)
        lay.setSpacing(4)

        dot = QWidget()
        dot.setFixedSize(10, 2)
        dot.setStyleSheet("background:%s;" % theme.ACCENT)
        lay.addWidget(dot)
        lay.addSpacing(2)
        brand = QLabel("桌面管家")
        brand.setStyleSheet("color:%s;font-size:9pt;font-weight:600;"
                            "background:transparent;" % theme.TEXT)
        brand.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        lay.addWidget(brand)
        lay.addSpacing(6)

        cfg = self.app.config
        lay.addWidget(self._primary("整理", "把桌面未归类文件归类进对应桌面抽屉",
                                    self.app.organize_desktop))
        self.btn_boxes = self._btn("抽屉", "显示/隐藏桌面分类抽屉", self.app.toggle_boxes,
                                   checkable=True,
                                   checked=self.app.boxes.is_enabled())
        lay.addWidget(self.btn_boxes)
        lay.addWidget(self._btn("搜索", "全局搜索", self.app.popup_search))
        lay.addWidget(self._btn("截图", "区域截图", self.app.take_screenshot))
        lay.addWidget(self._btn("笔记", "随手记 / 文本编辑器（支持 JSON/HTML/BAT/Markdown）",
                                self.app.open_editor))
        lay.addWidget(self._btn("AI", "AI 助手：与已配置的大模型对话",
                                self.app.open_ai_chat))
        lay.addWidget(self._btn("邮箱", "邮箱：收件箱 / 查看邮件 / 写邮件",
                                self.app.open_mail))
        self.btn_eye = self._btn("护眼", "护眼模式开关",
                                 lambda: self.app.set_eye(self.btn_eye.isChecked()),
                                 checkable=True,
                                 checked=cfg.get("eye_care", {}).get("enabled", False))
        lay.addWidget(self.btn_eye)
        self.btn_rest = self._btn(
            "休息", "定时休息提醒：开启后按设定间隔弹窗提醒你休息眼睛和肩颈",
            lambda: self.app.set_rest(self.btn_rest.isChecked()),
            checkable=True,
            checked=cfg.get("rest_reminder", {}).get("enabled", False))
        lay.addWidget(self.btn_rest)
        more = self._btn("更多▾", "更多操作", self._more_menu)
        lay.addWidget(more)

        sep = QWidget()
        sep.setFixedSize(1, 18)
        sep.setStyleSheet("background:%s;" % theme.BORDER)
        lay.addSpacing(4)
        lay.addWidget(sep)
        lay.addSpacing(4)

        self._quick_host = _QuickHost(self)
        self._qlay = QGridLayout(self._quick_host)
        self._qlay.setContentsMargins(0, 0, 0, 0)
        self._qlay.setHorizontalSpacing(QUICK_GAP)
        self._qlay.setVerticalSpacing(QUICK_GAP)
        lay.addWidget(self._quick_host)
        self._fill_quick()

        self.btn_plus = self._btn(
            "+", "添加常用程序（已安装软件 / Windows 自带程序 / 浏览文件）",
            self._quick_add_menu)
        lay.addWidget(self.btn_plus)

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
        self.btn_eye.setChecked(
            bool(self.app.config.get("eye_care", {}).get("enabled", False)))
        rr = self.app.config.get("rest_reminder", {}) or {}
        on = bool(rr.get("enabled", False))
        self.btn_rest.setChecked(on)
        if on:
            self.btn_rest.setToolTip(
                "定时休息提醒已开启（每 %d 分钟弹窗提醒休息）；点击关闭"
                % int(rr.get("interval_min", 45)))
        else:
            self.btn_rest.setToolTip(
                "定时休息提醒：点击开启，按设定间隔弹窗提醒你休息眼睛和肩颈")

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
        items = self.app.config.get("quick_launch", {}).get("items", []) or []
        n = len(items)
        self._quick_rows_count = max(1, (n + QUICK_COLS - 1) // QUICK_COLS)
        self._quick_cells = []
        for i, it in enumerate(items):
            cell = _QuickCell(self, it, i, QUICK_BTN, QUICK_ICON)
            self._qlay.addWidget(cell, i // QUICK_COLS, i % QUICK_COLS)
            self._quick_cells.append(cell)

    def _quick_menu(self, btn, idx):
        m = QMenu()
        a = QAction("删除此快捷方式", self)
        a.triggered.connect(lambda: self._remove_quick(idx))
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
            self._fill_quick()
            self._update_bar_height()
            self.adjustSize()
            self.sync_toggles()
            try:
                self.app.on_dock_moved()
            except Exception:
                pass

    def _quick_add_menu(self):
        """「+」：快捷添加已安装软件 / Windows 自带程序，或浏览文件添加。"""
        m = QMenu(self)
        items = (self.app.config.get("quick_launch", {}) or {}).get(
            "items", []) or []
        exist = {os.path.normcase(it.get("path", "")) for it in items}

        # 已安装软件（自动扫描开始菜单，排除 Windows 自带工具）
        im = QMenu("已安装软件", m)
        a = QAction("搜索已安装软件…", im)
        a.triggered.connect(self._quick_add_installed)
        im.addAction(a)
        im.addSeparator()
        apps = installed_apps()
        if not apps:
            a = QAction("未检测到已安装软件", im)
            a.setEnabled(False)
            im.addAction(a)
        for app in apps:
            a = QAction(app["name"], im)
            if os.path.normcase(app["path"]) in exist:
                a.setText(app["name"] + "（已添加）")
                a.setEnabled(False)
            else:
                a.triggered.connect(
                    lambda _, it=app: self.app.add_quick_entries([it]))
            im.addAction(a)
        m.addMenu(im)

        # Windows 自带常用程序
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

        m.addSeparator()
        a = QAction("浏览程序/快捷方式文件…", m)
        a.triggered.connect(self.app.quick_add_batch)
        m.addAction(a)
        m.exec_(self.btn_plus.mapToGlobal(
            QPoint(0, self.btn_plus.height() + 2)))

    def _quick_add_installed(self):
        items = (self.app.config.get("quick_launch", {}) or {}).get(
            "items", []) or []
        existing = [it.get("path", "") for it in items]
        dlg = AppPickerDialog(self, existing_paths=existing)
        if dlg.exec_() == QDialog.Accepted:
            entries = dlg.selected_entries()
            if entries:
                self.app.add_quick_entries(entries)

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

    def moveEvent(self, e):
        super().moveEvent(e)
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
