# -*- coding: utf-8 -*-
"""快捷启动面板：常驻窗口，可拖动；支持批量多选添加程序/文件。"""
import os
from PyQt5.QtCore import Qt, QSize, QThread, QTimer, pyqtSignal
from PyQt5.QtWidgets import (QWidget, QGridLayout, QToolButton, QLabel,
                             QVBoxLayout, QHBoxLayout, QPushButton, QMenu,
                             QAction, QFileDialog, QInputDialog, QLineEdit,
                             QApplication, QDialog, QListWidget,
                             QListWidgetItem)

from utils import win_api
from utils import theme
from utils.icons import high_res_file_icon

COLS = 5
CELL_W = 76
CELL_H = 66
PAD = 14

# Windows 自带常用程序（按候选相对路径依次查找，存在才列出）
BUILTIN_SPECS = [
    ("计算器", ["System32/calc.exe"]),
    ("PowerShell", ["System32/WindowsPowerShell/v1.0/powershell.exe",
                    "powershell.exe"]),
    ("命令提示符", ["System32/cmd.exe"]),
    ("记事本", ["System32/notepad.exe"]),
    ("画图", ["System32/mspaint.exe"]),
    ("任务管理器", ["System32/Taskmgr.exe"]),
    ("控制面板", ["System32/control.exe"]),
    ("文件资源管理器", ["explorer.exe"]),
    ("注册表编辑器", ["regedit.exe"]),
    ("截图工具", ["System32/SnippingTool.exe"]),
]


def builtin_apps():
    """返回本机可用的 Windows 自带常用程序 [{name, path}]。"""
    import shutil
    windir = os.environ.get("WINDIR", r"C:\Windows")
    out = []
    for name, cands in BUILTIN_SPECS:
        for c in cands:
            if os.path.isabs(c):
                p = c
            else:
                p = os.path.normpath(os.path.join(windir, *c.split("/")))
            if os.path.exists(p):
                out.append({"name": name, "path": p})
                break
            w = shutil.which(c)
            if w:
                out.append({"name": name, "path": os.path.normpath(w)})
                break
    return out


# 开始菜单里属于 Windows 自带工具 / 非程序入口的目录
_SKIP_MENU_DIRS = {
    "accessibility", "accessories", "administrative tools", "system tools",
    "windows powershell", "windows kits", "startup", "链接",
    "windows 附件", "windows 系统", "windows 管理工具", "启动",
}
# 名称里包含这些关键词的多为说明 / 卸载 / 官网链接，不作为软件列出
_JUNK_WORDS = (
    "uninstall", "卸载", "readme", "help", "帮助", "manual", "手册",
    "release note", "release notes", "what's new", "最新版本", "新功能",
    "website", "web site", "官网", "官方网站", "意见反馈", "反馈",
    "license", "许可", "documentation", "module docs", "sample", "示例",
    "打字入门", "皮肤下载", "细胞词库", "更新日志",
)
# 个别直接放在开始菜单根目录的 Windows 自带组件
_WIN_BUILTIN_NAMES = {
    "windows media player", "immersive control panel", "wsl", "wsl settings",
    "internet explorer",
}

_INSTALLED_CACHE = None
_ICON_CACHE = {}
_SCAN_WORKERS = []
_ACTIVE_SCAN = None


def scan_installed_apps():
    """真正执行开始菜单扫描（可在后台线程调用，不读写界面）。"""
    seen = set()
    out = []
    for base in win_api.get_start_menu_dirs():
        for lnk in win_api.list_shortcuts(base):
            try:
                rel = os.path.relpath(lnk, base)
            except Exception:
                continue
            parts = rel.split(os.sep)
            if {p.lower() for p in parts[:-1]} & _SKIP_MENU_DIRS:
                continue
            name = os.path.splitext(parts[-1])[0].strip()
            if not name:
                continue
            low = name.lower()
            if low in _WIN_BUILTIN_NAMES or any(w in low for w in _JUNK_WORDS):
                continue
            if low in seen:
                continue
            seen.add(low)
            out.append({"name": name, "path": lnk})
    out.sort(key=lambda x: x["name"].lower())
    return out


class _InstalledScanWorker(QThread):
    """后台扫描已安装软件，避免点击“+”或打开选择窗口时界面卡顿。"""
    ok = pyqtSignal(object)

    def run(self):
        global _INSTALLED_CACHE
        try:
            apps = scan_installed_apps()
        except Exception:
            apps = []
        _INSTALLED_CACHE = apps
        self.ok.emit(apps)


def _start_scan_worker(on_done=None):
    """启动（或复用）后台扫描线程；完成后自动清理，不阻塞界面。"""
    global _ACTIVE_SCAN
    w = _ACTIVE_SCAN
    if w is not None:
        try:
            if w.isRunning():
                if on_done is not None:
                    w.ok.connect(on_done)
                return w
        except Exception:
            pass
    w = _InstalledScanWorker()
    _SCAN_WORKERS.append(w)
    _ACTIVE_SCAN = w
    if on_done is not None:
        w.ok.connect(on_done)

    def _done():
        global _ACTIVE_SCAN
        if _ACTIVE_SCAN is w:
            _ACTIVE_SCAN = None
        try:
            _SCAN_WORKERS.remove(w)
        except ValueError:
            pass
        w.deleteLater()

    w.finished.connect(_done)
    w.start()
    return w


def prewarm_installed_apps():
    """程序启动后在后台预扫描一次，后续打开添加窗口可立即显示。"""
    if _INSTALLED_CACHE is None:
        try:
            _start_scan_worker(None)
        except Exception:
            pass


def shutdown_scan_workers(timeout_ms=800):
    """退出程序前等待后台扫描线程结束，避免线程被销毁导致异常退出。"""
    for w in list(_SCAN_WORKERS):
        try:
            if w.isRunning():
                w.wait(timeout_ms)
        except Exception:
            pass


class AppPickerDialog(theme.DragMixin, QDialog):
    """已安装软件选择窗口：支持关键字搜索、多选，双击可直接添加。"""

    def __init__(self, parent=None, existing_paths=None, apps=None):
        super().__init__(parent)
        self.setWindowTitle("添加已安装软件")
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint |
                            Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(470, 540)
        self._existing = {os.path.normcase((p or "").strip())
                          for p in (existing_paths or [])}
        self._items = []
        self._scanning = False
        self._icon_queue = []
        self._icon_timer = QTimer(self)
        self._icon_timer.setInterval(0)
        self._icon_timer.timeout.connect(self._load_icon_batch)

        v = QVBoxLayout(self)
        v.setContentsMargins(16, 12, 16, 14)
        v.setSpacing(8)

        head = QHBoxLayout()
        head.setSpacing(8)
        bar = QWidget()
        bar.setFixedSize(2, 15)
        bar.setStyleSheet("background:%s;" % theme.ACCENT)
        bar.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        head.addWidget(bar)
        title = QLabel("添加已安装软件")
        title.setStyleSheet("font-size:12pt;font-weight:600;"
                            "background:transparent;")
        title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        head.addWidget(title)
        self.lb_count = QLabel("")
        self.lb_count.setStyleSheet("color:%s;font-size:8pt;"
                                    "background:transparent;" % theme.TEXT_SEC)
        self.lb_count.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        head.addWidget(self.lb_count)
        head.addStretch()
        close = QPushButton("✕")
        close.setFixedSize(26, 24)
        close.setCursor(Qt.PointingHandCursor)
        close.setToolTip("关闭")
        close.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:%s;"
            "border-radius:%s;font-size:11pt;padding:0;}"
            "QPushButton:hover{background:%s;color:%s;}"
            % (theme.TEXT_SEC, theme.RADIUS, theme.BG_HOVER, theme.TEXT))
        close.clicked.connect(self.reject)
        head.addWidget(close)
        v.addLayout(head)

        self.search = QLineEdit()
        self.search.setPlaceholderText("搜索软件名称（例如：微信、Chrome、WPS）…")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedHeight(32)
        self.search.textChanged.connect(self._filter)
        self.search.returnPressed.connect(self._accept_selected)
        v.addWidget(self.search)

        self.list = QListWidget()
        self.list.setIconSize(QSize(22, 22))
        self.list.setSelectionMode(QListWidget.ExtendedSelection)
        self.list.setUniformItemSizes(True)
        self.list.setFocusPolicy(Qt.StrongFocus)
        self.list.itemDoubleClicked.connect(self._on_double_click)
        self.list.setStyleSheet(
            "QListWidget{background:%s;border:1px solid %s;border-radius:%s;"
            "outline:none;color:%s;padding:4px;}"
            "QListWidget::item{padding:4px 8px;border:none;}"
            "QListWidget::item:hover{background:%s;}"
            "QListWidget::item:selected{background:%s;color:#fff;}"
            "QListWidget::item:disabled{color:%s;}"
            % (theme.BG_INPUT, theme.BORDER, theme.RADIUS, theme.TEXT,
               theme.BG_HOVER, theme.BG_PRESS, theme.TEXT_DISABLED))
        v.addWidget(self.list, 1)

        hint = QLabel("双击软件即可添加 · 按住 Ctrl / Shift 可多选 · 已添加的软件会自动置灰")
        hint.setStyleSheet("color:%s;font-size:8pt;background:transparent;"
                           % theme.TEXT_SEC)
        v.addWidget(hint)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch()
        cancel = QPushButton("取消")
        cancel.setObjectName("ghost")
        cancel.setFixedHeight(29)
        cancel.setMinimumWidth(68)
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        ok = QPushButton("添加")
        ok.setObjectName("primary")
        ok.setFixedHeight(29)
        ok.setMinimumWidth(74)
        ok.setCursor(Qt.PointingHandCursor)
        ok.clicked.connect(self._accept_selected)
        row.addWidget(cancel)
        row.addWidget(ok)
        v.addLayout(row)

        self._load(apps)

    def paintEvent(self, e):
        from PyQt5.QtGui import QPainter
        p = QPainter(self)
        theme.draw_panel(p, self.rect())

    def _load(self, apps):
        if apps is None:
            if _INSTALLED_CACHE is not None:
                apps = list(_INSTALLED_CACHE)
            else:
                # 后台扫描，窗口立即显示，不再阻塞界面
                self._scanning = True
                self.lb_count.setText("正在扫描已安装软件…")
                self.search.setEnabled(False)
                tip = QListWidgetItem("正在扫描已安装软件，请稍候…")
                tip.setFlags(Qt.NoItemFlags)
                self.list.addItem(tip)
                _start_scan_worker(self._on_scan_done)
                return
        self._populate(apps)

    def _on_scan_done(self, apps):
        try:
            if not self.isVisible():
                return
            self._populate(apps)
        except RuntimeError:
            pass

    def _populate(self, apps):
        self._icon_timer.stop()
        self._scanning = False
        self.search.setEnabled(True)
        self.list.clear()
        self._items = []
        self._icon_queue = []
        for app in apps or []:
            name = (app.get("name") or "").strip()
            path = (app.get("path") or "").strip()
            if not name or not path:
                continue
            added = os.path.normcase(path) in self._existing
            it = QListWidgetItem(name + ("（已添加）" if added else ""))
            it.setData(Qt.UserRole, path)
            it.setToolTip(path)
            it.setSizeHint(QSize(0, 34))
            if added:
                it.setFlags(it.flags() & ~Qt.ItemIsEnabled & ~Qt.ItemIsSelectable)
            self.list.addItem(it)
            self._items.append(it)
            self._icon_queue.append((it, path))
        self._filter(self.search.text())
        for idx, it in enumerate(self._items):
            if it.flags() & Qt.ItemIsEnabled:
                self.list.setCurrentRow(idx)
                break
        if self._icon_queue:
            self._icon_timer.start()
        self.search.setFocus()

    def _load_icon_batch(self):
        # 图标分批懒加载，避免一次性提取上百个图标造成卡顿
        try:
            if not self.isVisible():
                self._icon_timer.stop()
                return
            for _ in range(8):
                if not self._icon_queue:
                    self._icon_timer.stop()
                    return
                it, path = self._icon_queue.pop(0)
                key = os.path.normcase(path)
                icon = _ICON_CACHE.get(key)
                if icon is None:
                    try:
                        icon = high_res_file_icon(path, 22)
                    except Exception:
                        icon = None
                    if icon is not None:
                        _ICON_CACHE[key] = icon
                if icon is not None:
                    try:
                        it.setIcon(icon)
                    except RuntimeError:
                        return
        except RuntimeError:
            self._icon_timer.stop()

    def _filter(self, text):
        if self._scanning:
            return
        words = [w for w in (text or "").strip().lower().split() if w]
        visible = 0
        for it in self._items:
            hay = (it.text().lower() + " " +
                   str(it.data(Qt.UserRole) or "").lower())
            hidden = bool(words) and not all(w in hay for w in words)
            it.setHidden(hidden)
            if not hidden:
                visible += 1
        self.lb_count.setText("共 %d 个 · 匹配 %d 个"
                              % (len(self._items), visible))

    def selected_entries(self):
        out = []
        for it in self.list.selectedItems():
            if not (it.flags() & Qt.ItemIsEnabled):
                continue
            path = (it.data(Qt.UserRole) or "").strip()
            name = it.text().replace("（已添加）", "").strip()
            if path and name:
                out.append({"name": name, "path": path})
        return out

    def _on_double_click(self, item):
        if item is not None and (item.flags() & Qt.ItemIsEnabled):
            self.list.clearSelection()
            item.setSelected(True)
            self.accept()

    def _accept_selected(self):
        if not self.selected_entries():
            cur = self.list.currentItem()
            if cur is not None and not cur.isHidden() and \
                    (cur.flags() & Qt.ItemIsEnabled):
                cur.setSelected(True)
        if self.selected_entries():
            self.accept()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.reject()
        else:
            super().keyPressEvent(e)


def add_items_to_quick(config_obj, entries):
    """把 [{name, path}] 批量加入快捷启动配置（自动去重），返回新增数量。"""
    ql = config_obj.get("quick_launch")
    if not isinstance(ql, dict):
        ql = {}
        config_obj.set("quick_launch", ql)
    if not isinstance(ql.get("items"), list):
        ql["items"] = []
    exist = {os.path.normcase(it.get("path", "").strip())
             for it in ql["items"]}
    added = 0
    for e in entries:
        name = (e.get("name") or "").strip()
        path = (e.get("path") or "").strip()
        key = os.path.normcase(path)
        if not name or not path or key in exist:
            continue
        exist.add(key)
        ql["items"].append({"name": name, "path": path})
        added += 1
    if added:
        config_obj.save()
    return added


def _icon_for(path):
    return high_res_file_icon(path, 28)


class LaunchPanel(theme.DragMixin, QWidget):
    def __init__(self, config):
        super().__init__()
        self.config = config
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                            Qt.Tool)
        self.setObjectName("launch")
        self._items = []
        self._build()

    def paintEvent(self, e):
        from PyQt5.QtGui import QPainter
        p = QPainter(self)
        theme.draw_panel(p, self.rect())

    def _build(self):
        old = self.layout()
        if old is not None:
            QWidget().setLayout(old)

        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        head = QWidget()
        head.setFixedHeight(40)
        head.setStyleSheet("background:transparent;border:none;")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(PAD, 8, 8, 4)
        hl.setSpacing(0)
        bar = QWidget()
        bar.setFixedSize(2, 14)
        bar.setStyleSheet("background:%s;border:none;" % theme.ACCENT)
        hl.addWidget(bar)
        hl.addSpacing(9)
        t = QLabel("快捷启动")
        t.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        t.setStyleSheet("color:%s;font-size:11pt;font-weight:600;"
                        "background:transparent;" % theme.TEXT)
        hl.addWidget(t)
        hl.addStretch()
        add = QPushButton("+ 批量添加")
        add.setFixedHeight(22)
        add.setCursor(Qt.PointingHandCursor)
        add.setToolTip("添加已安装软件 / Windows 自带程序 / 本地文件 / 网址")
        add.setStyleSheet(
            "QPushButton{background:%s;color:#fff;border:1px solid %s;"
            "font-size:8pt;padding:0 8px;}"
            "QPushButton:hover{background:%s;}"
            % (theme.ACCENT, theme.ACCENT, theme.ACCENT_HOVER))
        add.clicked.connect(self._choose_add_mode)
        hl.addWidget(add)
        close = QPushButton("×")
        close.setFixedSize(24, 22)
        close.setCursor(Qt.PointingHandCursor)
        close.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:%s;font-size:13pt;}"
            "QPushButton:hover{color:%s;}" % (theme.TEXT_SEC, theme.TEXT))
        close.clicked.connect(self.hide)
        hl.addWidget(close)
        v.addWidget(head)

        ln = QWidget()
        ln.setFixedHeight(1)
        ln.setStyleSheet("background:%s;border:none;" % theme.BORDER)
        v.addWidget(ln)

        items = self.config.get("quick_launch", {}).get("items", []) or []
        n = len(items)

        if not items:
            empty = QLabel("还没有快捷方式\n点右上角「+ 批量添加」可从已安装软件中选择，或批量勾选程序/文件")
            empty.setWordWrap(True)
            empty.setStyleSheet("color:%s;font-size:9pt;background:transparent;"
                                "padding:14px 18px;" % theme.TEXT_SEC)
            v.addWidget(empty)

        host = QWidget()
        host.setStyleSheet("background:transparent;")
        grid = QGridLayout(host)
        grid.setContentsMargins(PAD, 6 if not items else PAD, PAD, 6)
        grid.setSpacing(6)

        for i, it in enumerate(items):
            btn = self._item_button(it.get("name", "?"), it.get("path", ""))
            btn.clicked.connect(lambda _, p=it.get("path"): self._launch(p))
            btn.setContextMenuPolicy(Qt.CustomContextMenu)
            btn.customContextMenuRequested.connect(
                lambda _, b=btn, idx=i: self._item_menu(b, idx))
            grid.addWidget(btn, i // COLS, i % COLS)
        v.addWidget(host)

        hint = QLabel("单击图标立即启动   ·   右键删除")
        hint.setFixedHeight(24)
        hint.setAlignment(Qt.AlignCenter)
        hint.setStyleSheet('color:%s;font-size:8pt;font-family:"%s";'
                           'background:transparent;'
                           % (theme.TEXT_SEC, theme.FONT))
        v.addWidget(hint)

        if not items:
            self.setFixedSize(340, 40 + 1 + 60 + 36 + 2)
        else:
            rows = (n + COLS - 1) // COLS
            w = COLS * CELL_W + (COLS - 1) * 6 + PAD * 2 + 2
            h = 40 + 1 + PAD + rows * CELL_H + (rows - 1) * 6 + 6 + 24 + 2
            self.setFixedSize(w, h)

    def _item_button(self, name, path):
        btn = QToolButton()
        btn.setText(name[:8])
        btn.setIcon(_icon_for(path))
        btn.setIconSize(QSize(28, 28))
        btn.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        btn.setFixedSize(CELL_W, CELL_H)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(
            "QToolButton{background:transparent;color:%s;border:1px solid %s;"
            "font-size:8pt;}"
            "QToolButton:hover{background:%s;border-color:%s;}"
            % (theme.TEXT, theme.BORDER, theme.BG_HOVER, theme.BORDER_LIGHT))
        return btn

    def _launch(self, path):
        if not win_api.launch(path):
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.warning(self, "启动失败", "无法打开：%s" % path)

    def _item_menu(self, btn, idx):
        m = QMenu()
        a = QAction("删除", self)
        a.triggered.connect(lambda: self._remove(idx))
        m.addAction(a)
        m.exec_(btn.mapToGlobal(btn.rect().bottomLeft()))

    def _remove(self, idx):
        items = self.config.get("quick_launch", {}).get("items", [])
        if 0 <= idx < len(items):
            items.pop(idx)
            self.config.save()
            self._build()

    def _choose_add_mode(self):
        m = QMenu()
        items = self.config.get("quick_launch", {}).get("items", []) or []
        exist = {os.path.normcase(it.get("path", "")) for it in items}

        # 已安装软件数量多，改为打开异步搜索选择窗口，避免构建巨型菜单卡顿
        a0 = QAction("选择已安装软件…", self)
        a0.triggered.connect(self._add_installed_picker)
        m.addAction(a0)

        bm = QMenu("Windows 自带常用程序", m)
        for app in builtin_apps():
            a = QAction(app["name"], bm)
            if os.path.normcase(app["path"]) in exist:
                a.setText(app["name"] + "（已添加）")
                a.setEnabled(False)
            else:
                a.triggered.connect(
                    lambda _, it=app: self._add_builtin(it))
            bm.addAction(a)
        m.addMenu(bm)
        m.addSeparator()
        a1 = QAction("批量选择程序/文件（可多选）…", self)
        a1.triggered.connect(self._add_files_batch)
        a2 = QAction("添加网址…", self)
        a2.triggered.connect(self._add_url)
        m.addAction(a1)
        m.addAction(a2)
        m.exec_(QApplication.desktop().cursor().pos())

    def _add_installed_picker(self):
        items = self.config.get("quick_launch", {}).get("items", []) or []
        existing = [it.get("path", "") for it in items]
        dlg = AppPickerDialog(self, existing_paths=existing)
        if dlg.exec_() != QDialog.Accepted:
            return
        entries = dlg.selected_entries()
        if not entries:
            return
        added = add_items_to_quick(self.config, entries)
        self._build()
        if added:
            self._toast("已添加 %d 个软件" % added)

    def _add_builtin(self, app):
        added = add_items_to_quick(self.config, [app])
        self._build()
        if added:
            self._toast("已添加「%s」" % app.get("name", ""))

    def _add_files_batch(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "批量选择程序或文件（按住 Ctrl 可勾选多个）", "",
            "程序与快捷方式 (*.exe *.lnk *.bat);;所有文件 (*.*)")
        if not paths:
            return
        entries = []
        for p in paths:
            name = os.path.splitext(os.path.basename(p))[0]
            entries.append({"name": name, "path": p})
        added = add_items_to_quick(self.config, entries)
        self._build()
        if added:
            self._toast("已添加 %d 个快捷方式" % added)

    def _add_url(self):
        url, ok = QInputDialog.getText(self, "添加网址", "网址：",
                                       QLineEdit.Normal, "https://")
        if ok and url.strip():
            ql = self.config.get("quick_launch", {})
            if not isinstance(ql.get("items"), list):
                ql["items"] = []
            u = url.strip()
            ql["items"].append({"name": u.replace("https://", "").split("/")[0][:10],
                                "path": u})
            self.config.save()
            self._build()

    def _toast(self, msg):
        self.setWindowTitle("快捷启动 - " + msg)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.hide()
        else:
            super().keyPressEvent(e)
