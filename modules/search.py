# -*- coding: utf-8 -*-
"""全局搜索：可切换「全部 / 应用 / 文件」范围，实时匹配并回车打开。

- 应用：已安装软件、系统命令、工具条快捷启动项；
- 文件：桌面、桌面格子、文档、下载、图片、桌面管家记录；
- 每条结果右侧标明「应用 / 文件」，底部显示各范围命中数量。
"""
import os
import time
from PyQt5.QtCore import Qt, QTimer, QSize
from PyQt5.QtWidgets import (QWidget, QLineEdit, QListWidget, QListWidgetItem,
                             QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
                             QSizePolicy)

from utils import win_api
from utils import theme
from utils.icons import high_res_file_pixmap

W = 620
MARGIN_X = 12
MARGIN_TOP = 10
MARGIN_BOTTOM = 10
HEADER_H = 24
INPUT_H = 36
ROW_H = 34
HINT_H = 18
SPACING = 8
LIST_PAD = 10

SCOPE_LABEL = {"all": "全部（应用 + 文件）", "app": "应用", "file": "文件"}
SCOPE_PLACEHOLDER = {
    "all": "搜索应用或文件名称…",
    "app": "搜索已安装应用或系统命令…",
    "file": "搜索桌面、文档、下载中的文件…",
}

SYSTEM_CMDS = [
    {"name": "设置", "path": "ms-settings:", "type": "cmd"},
    {"name": "控制面板", "path": "control.exe", "type": "cmd"},
    {"name": "任务管理器", "path": "taskmgr.exe", "type": "cmd"},
    {"name": "命令提示符", "path": "cmd.exe", "type": "cmd"},
    {"name": "PowerShell", "path": "powershell.exe", "type": "cmd"},
    {"name": "计算器", "path": "calc.exe", "type": "cmd"},
    {"name": "记事本", "path": "notepad.exe", "type": "cmd"},
    {"name": "画图", "path": "mspaint.exe", "type": "cmd"},
    {"name": "注册表编辑器", "path": "regedit.exe", "type": "cmd"},
]

SKIP_DIRS = {
    "node_modules", ".git", "__pycache__", ".idea", ".vscode",
    "$recycle.bin", "system volume information", "appdata",
    "site-packages", ".venv", "venv",
}


def _smooth_icon(path, size=20):
    """取文件/程序的高分辨率图标（按屏幕 DPI 生成，清晰无毛刺）。"""
    return high_res_file_pixmap(path, size)


class SearchWindow(theme.DragMixin, QWidget):
    def __init__(self, config):
        super().__init__()
        self.config = config
        # 注意：不能加 WindowDoesNotAcceptFocus，否则输入框无法键入
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                            Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("search")

        self._scope = "all"
        self._apps = []
        self._files = []
        self._apps_loaded = False
        self._files_time = 0.0

        v = QVBoxLayout(self)
        v.setContentsMargins(MARGIN_X, MARGIN_TOP, MARGIN_X, MARGIN_BOTTOM)
        v.setSpacing(SPACING)

        # 标题栏 + 搜索范围切换
        head = QWidget()
        head.setFixedHeight(HEADER_H)
        head.setStyleSheet("background:transparent;border:none;")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.setSpacing(6)
        bar = QWidget()
        bar.setFixedSize(2, 13)
        bar.setStyleSheet("background:%s;border:none;" % theme.ACCENT)
        bar.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(bar)
        title = QLabel("全局搜索")
        title.setStyleSheet("color:%s;font-size:9.5pt;font-weight:600;"
                            "background:transparent;" % theme.TEXT)
        hl.addWidget(title)
        self.lb_scope = QLabel("范围：%s" % SCOPE_LABEL["all"])
        self.lb_scope.setStyleSheet("color:%s;font-size:7.5pt;"
                                    "background:transparent;" % theme.TEXT_SEC)
        hl.addWidget(self.lb_scope)
        hl.addStretch()

        self._scope_btns = {}
        self._scope_style = (
            "QPushButton{background:%s;color:%s;border:1px solid %s;"
            "border-radius:%s;font-size:8pt;padding:0 10px;}"
            "QPushButton:hover{border-color:%s;color:%s;}"
            "QPushButton:checked{background:%s;color:#ffffff;border-color:%s;}"
            % (theme.BG_CARD, theme.TEXT_SEC, theme.BORDER, theme.RADIUS,
               theme.BORDER_LIGHT, theme.TEXT, theme.ACCENT, theme.ACCENT))
        for key, label in (("all", "全部"), ("app", "应用"), ("file", "文件")):
            b = QPushButton(label, head)
            b.setFixedHeight(22)
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(self._scope_style)
            b.setChecked(key == "all")
            b.clicked.connect(lambda _, k=key: self._set_scope(k))
            hl.addWidget(b)
            self._scope_btns[key] = b
        v.addWidget(head)

        self.input = QLineEdit()
        self.input.setObjectName("searchInput")
        self.input.setPlaceholderText(SCOPE_PLACEHOLDER["all"])
        self.input.setFixedHeight(INPUT_H)
        self.input.textChanged.connect(self._filter)
        self.input.returnPressed.connect(self._launch_selected)
        v.addWidget(self.input)

        self.list = QListWidget()
        self.list.setObjectName("searchList")
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.itemClicked.connect(self._launch_item)
        self.list.setFocusPolicy(Qt.NoFocus)
        self.list.setStyleSheet(
            "#searchList{background:%s;border:1px solid %s;border-radius:%s;"
            "outline:none;color:%s;padding:4px;}"
            "#searchList::item{border:none;border-left:2px solid transparent;"
            "padding:0;}"
            "#searchList::item:hover{background:%s;}"
            "#searchList::item:selected{background:%s;border-left:2px solid %s;}"
            % (theme.BG_INPUT, theme.BORDER, theme.RADIUS, theme.TEXT,
               theme.BG_HOVER, theme.BG_PRESS, theme.ACCENT))
        self.list.setVisible(False)
        v.addWidget(self.list)

        self.hint = QLabel("")
        self.hint.setFixedHeight(HINT_H)
        self.hint.setStyleSheet("color:%s;font-size:8pt;background:transparent;"
                                % theme.TEXT_SEC)
        v.addWidget(self.hint)

        self.setStyleSheet(
            "QLineEdit#searchInput{background:%s;color:%s;border:1px solid %s;"
            "border-radius:%s;font-size:10.5pt;padding:5px 10px;"
            "selection-background-color:%s;selection-color:#ffffff;}"
            "QLineEdit#searchInput:focus{border-color:%s;}"
            % (theme.BG_INPUT, theme.TEXT, theme.BORDER_LIGHT, theme.RADIUS,
               theme.ACCENT, theme.ACCENT))

        self.setFixedWidth(W)
        self._set_scope("all", refilter=False)
        self._resize_list(0)
        QTimer.singleShot(200, self._ensure_apps)

    def paintEvent(self, e):
        from PyQt5.QtGui import QPainter
        p = QPainter(self)
        theme.draw_panel(p, self.rect())

    # ---------- 数据加载 ----------
    def _ensure_apps(self):
        if self._apps_loaded:
            return
        apps = []
        seen = set()
        try:
            for it in win_api.get_installed_software():
                name = it.get("name", "")
                path = it.get("path", "")
                if not name:
                    continue
                k = (name.lower(), path.lower())
                if k in seen:
                    continue
                seen.add(k)
                apps.append({"name": name, "path": path, "type": "app"})
        except Exception:
            pass
        try:
            ql = self.config.get("quick_launch", {}).get("items", []) or []
            for it in ql:
                name = it.get("name", "")
                path = it.get("path", "")
                if not name or not path:
                    continue
                k = (name.lower(), path.lower())
                if k in seen:
                    continue
                seen.add(k)
                apps.append({"name": name, "path": path, "type": "app"})
        except Exception:
            pass
        for it in SYSTEM_CMDS:
            k = (it["name"].lower(), it["path"].lower())
            if k not in seen:
                seen.add(k)
                apps.append(dict(it))
        self._apps = apps
        self._apps_loaded = True

    def _scan_files(self):
        roots = []
        try:
            for d in win_api.get_desktop_dirs():
                if os.path.isdir(d):
                    roots.append((d, 3))
        except Exception:
            pass
        try:
            from modules import organize as org
            br = org.box_root()
            if os.path.isdir(br):
                roots.append((br, 3))
        except Exception:
            pass
        home = os.path.expanduser("~")
        for sub, depth in (("Documents", 2), ("Downloads", 2), ("Pictures", 2)):
            p = os.path.join(home, sub)
            if os.path.isdir(p):
                roots.append((p, depth))
        entries = []
        seen = set()
        for root, max_depth in roots:
            stack = [(root, 0)]
            while stack and len(entries) < 6000:
                d, depth = stack.pop()
                try:
                    it = os.scandir(d)
                except Exception:
                    continue
                try:
                    with it:
                        for ent in it:
                            try:
                                if ent.is_dir(follow_symlinks=False):
                                    nm = ent.name.lower()
                                    if depth < max_depth and \
                                            not nm.startswith(".") and \
                                            nm not in SKIP_DIRS:
                                        stack.append((ent.path, depth + 1))
                                elif ent.is_file(follow_symlinks=False):
                                    nm = ent.name.lower()
                                    if nm in ("desktop.ini", ".ds_store",
                                              "thumbs.db"):
                                        continue
                                    if ent.path in seen:
                                        continue
                                    seen.add(ent.path)
                                    entries.append({"name": ent.name,
                                                    "path": ent.path,
                                                    "type": "file"})
                            except Exception:
                                continue
                except Exception:
                    continue
        self._files = entries
        self._files_time = time.time()

    def _ensure_files(self, force=False):
        if not force and self._files and (time.time() - self._files_time) < 30:
            return
        try:
            self._scan_files()
        except Exception:
            pass

    # ---------- 范围切换 ----------
    def _set_scope(self, scope, refilter=True):
        if scope not in SCOPE_LABEL:
            scope = "all"
        self._scope = scope
        for k, b in self._scope_btns.items():
            b.setChecked(k == scope)
        self.lb_scope.setText("范围：%s" % SCOPE_LABEL[scope])
        self.input.setPlaceholderText(SCOPE_PLACEHOLDER[scope])
        if refilter:
            if scope in ("all", "file"):
                self._ensure_files()
            self._filter(self.input.text())
            self.input.setFocus()

    def keyPressEvent(self, e):
        k = e.key()
        if k == Qt.Key_Escape:
            self.hide()
        elif k == Qt.Key_Down:
            self._move(1)
        elif k == Qt.Key_Up:
            self._move(-1)
        elif k in (Qt.Key_Return, Qt.Key_Enter):
            self._launch_selected()
        else:
            super().keyPressEvent(e)

    def _move(self, d):
        n = self.list.count()
        if n == 0:
            return
        row = self.list.currentRow() + d
        row = max(0, min(n - 1, row))
        self.list.setCurrentRow(row)

    # ---------- 过滤/渲染 ----------
    @staticmethod
    def _match(items, text):
        out = []
        for it in items:
            ln = it.get("name", "").lower()
            if ln.startswith(text):
                out.append((0, it))
            elif text in ln:
                out.append((1, it))
        out.sort(key=lambda x: (x[0], len(x[1].get("name", "")),
                                x[1].get("name", "").lower()))
        return out

    def _row_widget(self, it, kind):
        w = QWidget()
        w.setStyleSheet("background:transparent;border:none;")
        w.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        h = QHBoxLayout(w)
        h.setContentsMargins(8, 0, 10, 0)
        h.setSpacing(8)
        ic = QLabel()
        ic.setFixedSize(22, 22)
        ic.setPixmap(_smooth_icon(it.get("path", ""), 20))
        ic.setStyleSheet("background:transparent;border:none;")
        ic.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        h.addWidget(ic)
        nm = QLabel(it.get("name", "?"))
        nm.setStyleSheet("color:%s;font-size:9pt;background:transparent;"
                         "border:none;" % theme.TEXT)
        nm.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
        nm.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        h.addWidget(nm, 1)
        tag = QLabel(kind)
        tag.setFixedWidth(38)
        tag.setAlignment(Qt.AlignCenter)
        tag.setStyleSheet(
            "color:%s;font-size:7pt;background:%s;border:1px solid %s;"
            "border-radius:%s;padding:1px 0;"
            % (theme.TEXT_SEC, theme.BG_CARD, theme.BORDER, theme.RADIUS))
        tag.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        h.addWidget(tag)
        return w

    def _filter(self, text=None):
        if text is None:
            text = self.input.text()
        self.list.clear()
        text = (text or "").strip().lower()
        scope = self._scope
        if scope in ("all", "app"):
            self._ensure_apps()
        if scope in ("all", "file"):
            self._ensure_files()
        if not text:
            self.hint.setText(
                "输入关键字开始搜索（范围：%s）  ·  ↑↓ 选择  Enter 打开  Esc 关闭"
                % SCOPE_LABEL[scope])
            self._resize_list(0)
            return
        am = self._match(self._apps, text) \
            if scope in ("all", "app") else []
        fm = self._match(self._files, text) \
            if scope in ("all", "file") else []
        comb = [(s, 0, it) for s, it in am] + [(s, 1, it) for s, it in fm]
        comb.sort(key=lambda x: (x[0], x[1], len(x[2].get("name", "")),
                                 x[2].get("name", "").lower()))
        total = len(comb)
        hits = comb[:80]
        for _, typ, it in hits:
            item = QListWidgetItem()
            item.setData(Qt.UserRole, it.get("path", ""))
            item.setSizeHint(QSize(0, ROW_H))
            item.setToolTip(it.get("path", ""))
            self.list.addItem(item)
            kind = "应用" if typ == 0 else "文件"
            self.list.setItemWidget(item, self._row_widget(it, kind))
        if total:
            self.list.setCurrentRow(0)
            self.hint.setText(
                "共 %d 条结果（应用 %d · 文件 %d）  ·  ↑↓ 选择  Enter 打开"
                % (total, len(am), len(fm)))
        else:
            self.hint.setText(
                "未找到匹配项（范围：%s）  ·  可切换上方「全部 / 应用 / 文件」"
                % SCOPE_LABEL[scope])
        self._resize_list(len(hits))

    def _resize_list(self, n):
        show = min(n, 8)
        if show <= 0:
            self.list.setVisible(False)
            self.list.setFixedHeight(0)
            total = (MARGIN_TOP + HEADER_H + SPACING + INPUT_H + SPACING +
                     HINT_H + MARGIN_BOTTOM)
        else:
            lh = show * ROW_H + LIST_PAD
            self.list.setFixedHeight(lh)
            self.list.setVisible(True)
            total = (MARGIN_TOP + HEADER_H + SPACING + INPUT_H + SPACING +
                     lh + SPACING + HINT_H + MARGIN_BOTTOM)
        self.setFixedHeight(total)

    def _launch_selected(self):
        it = self.list.currentItem()
        if it:
            self._launch_item(it)

    def _launch_item(self, item):
        path = item.data(Qt.UserRole)
        self.hide()
        if not win_api.launch(path):
            from PyQt5.QtWidgets import QMessageBox
            QMessageBox.warning(self, "打开失败", "无法打开：%s" % path)

    def popup(self):
        self._ensure_apps()
        if self._scope in ("all", "file"):
            self._ensure_files()
        self._filter(self.input.text())
        self.show()
        self.raise_()
        self.activateWindow()          # 必须激活，否则输入框无法键入
        self.input.setFocus()
        self.input.selectAll()

    def hideEvent(self, e):
        self.input.clear()
        self._filter("")
        super().hideEvent(e)
