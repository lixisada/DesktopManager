# -*- coding: utf-8 -*-
"""多标签笔记 / 文本编辑器（带行号、语法高亮）。

- 支持多标签同时打开、编辑、保存多个记录文件（JSON/HTML/BAT/Markdown/文本）；
- 左侧“记录文件”列表支持拖动分隔线调宽、一键收起/展开；
- 窗口可拖动、可缩放、可最大化/还原，内容自动保存到配置，重启后恢复所有标签。
"""
import os
from PyQt5.QtCore import (Qt, QRect, QSize, QTimer, QPoint, QUrl,
                          QRegularExpression, QPointF, QRectF)
from PyQt5.QtGui import (QPainter, QColor, QFont, QTextFormat,
                         QSyntaxHighlighter, QTextCharFormat,
                         QKeySequence, QPen, QDesktopServices)
from PyQt5.QtWidgets import (QWidget, QPlainTextEdit, QLabel, QPushButton,
                             QVBoxLayout, QHBoxLayout, QTextEdit, QMenu,
                             QAction, QFileDialog, QApplication, QSizeGrip,
                             QMessageBox, QListWidget, QListWidgetItem,
                             QSplitter, QTabBar, QStackedWidget, QInputDialog)

from utils import theme

LANG_LABEL = {
    "json": "JSON", "html": "HTML", "bat": "BAT",
    "markdown": "Markdown", "plain": "纯文本",
}
EXT_LANG = {
    ".json": "json", ".html": "html", ".htm": "html",
    ".bat": "bat", ".cmd": "bat", ".md": "markdown",
    ".markdown": "markdown",
}


def lang_from_path(path):
    return EXT_LANG.get(os.path.splitext(path or "")[1].lower(), "plain")


# ---------------- 语法高亮 ----------------
class Highlighter(QSyntaxHighlighter):
    def __init__(self, document):
        super().__init__(document)
        self._rules = []

    def _fmt(self, color, bold=False, italic=False):
        f = QTextCharFormat()
        f.setForeground(QColor(color))
        if bold:
            f.setFontWeight(QFont.Bold)
        if italic:
            f.setFontItalic(True)
        return f

    def set_language(self, lang):
        self._rules = []
        light = bool(getattr(theme, "IS_LIGHT", False))
        if light:
            c_key, c_str, c_num, c_kw = "#0550ae", "#a31515", "#098658", "#cf222e"
            c_com, c_tag, c_attr, c_link = "#6e7781", "#0550ae", "#8250df", "#0969da"
            c_bold, c_italic, c_head = theme.TEXT, theme.TEXT_SEC, theme.ACCENT
        else:
            c_key, c_str, c_num, c_kw = "#9cdcfe", "#ce9178", "#b5cea8", "#c586c0"
            c_com, c_tag, c_attr, c_link = "#6a9955", "#569cd6", "#9cdcfe", "#4fc1ff"
            c_bold, c_italic, c_head = "#ffffff", "#dcdcdc", theme.ACCENT

        def add(pattern, color, bold=False, italic=False, flags=""):
            rx = QRegularExpression(
                pattern,
                QRegularExpression.CaseInsensitiveOption if "i" in flags
                else QRegularExpression.NoPatternOption)
            self._rules.append((rx, self._fmt(color, bold, italic)))

        if lang == "json":
            add(r'"[^"\\]*(?:\\.[^"\\]*)*"(?=\s*:)', c_key)
            add(r'"[^"\\]*(?:\\.[^"\\]*)*"', c_str)
            add(r'-?\b\d+(\.\d+)?([eE][+-]?\d+)?\b', c_num)
            add(r'\b(true|false|null)\b', c_tag)
        elif lang == "html":
            add(r'<!--[\s\S]*?-->', c_com, italic=True)
            add(r'<!DOCTYPE[^>]*>', c_tag, flags="i")
            add(r'</?[A-Za-z][\w:-]*', c_tag)
            add(r'\b[A-Za-z_:][\w:.-]*(?=\s*=)', c_attr)
            add(r'"[^"]*"', c_str)
            add(r"'[^']*'", c_str)
        elif lang == "bat":
            add(r'^\s*::.*$', c_com, italic=True)
            add(r'^\s*rem(\s.*)?$', c_com, italic=True, flags="i")
            add(r'\b(echo|set|setlocal|endlocal|if|else|for|in|do|goto|call|'
                r'start|exit|pause|cd|dir|copy|move|del|ren|md|mkdir|rd|rmdir|'
                r'cls|title|color|shift|not|exist|errorlevel|off|on)\b',
                c_kw, flags="i")
            add(r'%[^%\s]+%|![\w]+!', c_key)
            add(r'"[^"]*"', c_str)
            add(r'\b\d+\b', c_num)
        elif lang == "markdown":
            add(r'^#{1,6} .*$', c_head, bold=True)
            add(r'\*\*[^*\n]+\*\*', c_bold, bold=True)
            add(r'(?<!\*)\*[^*\n]+\*(?!\*)', c_italic, italic=True)
            add(r'`[^`\n]+`', c_str)
            add(r'\[[^\]\n]+\]\([^)\n]+\)', c_link)
            add(r'^\s*[-*+] ', c_kw)
            add(r'^>.*$', c_com, italic=True)
            add(r'^```.*$', c_tag)
        self.rehighlight()

    def highlightBlock(self, text):
        for rx, fmt in self._rules:
            it = rx.globalMatch(text)
            while it.hasNext():
                m = it.next()
                self.setFormat(m.capturedStart(), m.capturedLength(), fmt)


# ---------------- 行号编辑区 ----------------
class LineNumberArea(QWidget):
    def __init__(self, editor):
        super().__init__(editor)
        self.editor = editor

    def sizeHint(self):
        return QSize(self.editor.line_number_width(), 0)

    def paintEvent(self, e):
        self.editor.paint_line_numbers(e)


class CodeEditor(QPlainTextEdit):
    def __init__(self, parent=None):
        super().__init__(parent)
        f = QFont(theme.FONT_MONO, 10)
        f.setStyleHint(QFont.Monospace)
        self.setFont(f)
        self.setLineWrapMode(QPlainTextEdit.WidgetWidth)
        self.setStyleSheet(
            "QPlainTextEdit{background:%s;color:%s;border:1px solid %s;"
            "border-radius:%s;"
            "selection-background-color:%s;selection-color:#ffffff;"
            "padding-left:0;}" % (theme.BG_INPUT, theme.TEXT, theme.BORDER,
                                  theme.RADIUS, theme.ACCENT))
        try:
            self.setTabStopWidth(4 * self.fontMetrics().width(" "))
        except Exception:
            pass
        self.line_area = LineNumberArea(self)
        self.blockCountChanged.connect(self._update_margin)
        self.updateRequest.connect(self._update_area)
        self.cursorPositionChanged.connect(self._highlight_current)
        self._update_margin(0)
        self._highlight_current()

    def line_number_width(self):
        digits = max(3, len(str(max(1, self.blockCount()))))
        return 14 + self.fontMetrics().width("9") * digits

    def _update_margin(self, _=0):
        self.setViewportMargins(self.line_number_width() + 10, 0, 0, 0)

    def _update_area(self, rect, dy):
        if dy:
            self.line_area.scroll(0, dy)
        else:
            self.line_area.update(0, rect.y(), self.line_area.width(),
                                  rect.height())
        if rect.contains(self.viewport().rect()):
            self._update_margin()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        cr = self.contentsRect()
        self.line_area.setGeometry(QRect(cr.left(), cr.top(),
                                         self.line_number_width(), cr.height()))

    def paint_line_numbers(self, event):
        p = QPainter(self.line_area)
        p.fillRect(event.rect(), QColor(theme.BG_CARD))
        block = self.firstVisibleBlock()
        num = block.blockNumber()
        top = self.blockBoundingGeometry(block).translated(
            self.contentOffset()).top()
        bottom = top + self.blockBoundingRect(block).height()
        h = self.fontMetrics().height()
        p.setFont(self.font())
        while block.isValid() and top <= event.rect().bottom():
            if block.isVisible() and bottom >= event.rect().top():
                p.setPen(QColor(theme.TEXT_DISABLED))
                p.drawText(0, int(top), self.line_area.width() - 6, h,
                           Qt.AlignRight, str(num + 1))
            block = block.next()
            top = bottom
            bottom = top + self.blockBoundingRect(block).height()
            num += 1

    def _highlight_current(self):
        sel = QTextEdit.ExtraSelection()
        sel.format.setBackground(QColor(theme.BG_HOVER))
        sel.format.setProperty(QTextFormat.FullWidthSelection, True)
        sel.cursor = self.textCursor()
        sel.cursor.clearSelection()
        self.setExtraSelections([sel])

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Tab:
            self.insertPlainText("    ")
            return
        super().keyPressEvent(e)


# ---------------- 标签栏 + 页面容器（QTabBar 独立于页面，便于与侧栏标题带对齐） ----------------
class _TabHost(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.bar = QTabBar(self)
        self.stack = QStackedWidget(self)
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)
        v.addWidget(self.bar)
        v.addWidget(self.stack, 1)
        self._pages = []
        self.currentChanged = self.bar.currentChanged
        self.bar.currentChanged.connect(self._on_index)
        self.bar.tabMoved.connect(self._on_moved)
        self.setStyleSheet("background:transparent;border:none;")

    def _on_index(self, idx):
        if 0 <= idx < len(self._pages):
            self.stack.setCurrentWidget(self._pages[idx])

    def _on_moved(self, frm, to):
        if 0 <= frm < len(self._pages) and 0 <= to < len(self._pages):
            w = self._pages.pop(frm)
            self._pages.insert(to, w)
            self._on_index(self.bar.currentIndex())

    def tabBar(self):
        return self.bar

    def addTab(self, widget, text):
        self._pages.append(widget)
        self.stack.addWidget(widget)
        idx = self.bar.addTab(text)
        if idx == 0:
            self.stack.setCurrentWidget(widget)
        return idx

    def indexOf(self, widget):
        try:
            return self._pages.index(widget)
        except ValueError:
            return -1

    def widget(self, idx):
        if 0 <= idx < len(self._pages):
            return self._pages[idx]
        return None

    def currentWidget(self):
        idx = self.bar.currentIndex()
        if 0 <= idx < len(self._pages):
            return self._pages[idx]
        return None

    def currentIndex(self):
        return self.bar.currentIndex()

    def setCurrentIndex(self, idx):
        if 0 <= idx < self.bar.count():
            self.bar.setCurrentIndex(idx)

    def setCurrentWidget(self, widget):
        idx = self.indexOf(widget)
        if idx >= 0:
            self.bar.setCurrentIndex(idx)

    def removeTab(self, idx):
        if 0 <= idx < len(self._pages):
            w = self._pages.pop(idx)
            self.bar.removeTab(idx)
            self.stack.removeWidget(w)
            self._on_index(self.bar.currentIndex())

    def count(self):
        return self.bar.count()

    def setTabText(self, idx, text):
        self.bar.setTabText(idx, text)

    def tabText(self, idx):
        return self.bar.tabText(idx)

    def setTabToolTip(self, idx, tip):
        self.bar.setTabToolTip(idx, tip)

    def blockSignals(self, flag):
        self.bar.blockSignals(flag)
        r = super().blockSignals(flag)
        if not flag:
            self._on_index(self.bar.currentIndex())
        return r


# ---------------- 标题栏窗口按钮（矢量绘制，尺寸统一） ----------------
class _TitleButton(QPushButton):
    def __init__(self, kind, tip, cb, parent=None):
        super().__init__(parent)
        self._kind = kind
        self._hover = False
        self.setFixedSize(30, 24)
        self.setCursor(Qt.PointingHandCursor)
        self.setToolTip(tip)
        self.setStyleSheet("QPushButton{background:transparent;border:none;}")
        self.clicked.connect(cb)

    def set_kind(self, kind):
        self._kind = kind
        self.update()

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
        w, h = self.width(), self.height()
        if self._hover:
            bg = QColor("#E81123") if self._kind == "close" \
                else QColor(theme.BG_HOVER)
            p.fillRect(self.rect(), bg)
            col = QColor("#ffffff") if self._kind == "close" \
                else QColor(theme.TEXT)
        else:
            col = QColor(theme.TEXT_SEC)
        pen = QPen(col, 1.35)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        cx, cy = w / 2.0, h / 2.0
        if self._kind == "min":
            p.drawLine(QPointF(cx - 5, cy + 0.5), QPointF(cx + 5, cy + 0.5))
        elif self._kind == "max":
            p.drawRect(QRectF(cx - 5, cy - 5, 10, 10).adjusted(0.5, 0.5, -0.5, -0.5))
        elif self._kind == "restore":
            p.drawRect(QRectF(cx - 5, cy - 3, 8, 8).adjusted(0.5, 0.5, -0.5, -0.5))
            p.drawLine(QPointF(cx - 3, cy - 3), QPointF(cx - 3, cy - 5))
            p.drawLine(QPointF(cx - 3, cy - 5), QPointF(cx + 5, cy - 5))
            p.drawLine(QPointF(cx + 5, cy - 5), QPointF(cx + 5, cy + 3))
        else:
            p.drawLine(QPointF(cx - 4.5, cy - 4.5), QPointF(cx + 4.5, cy + 4.5))
            p.drawLine(QPointF(cx + 4.5, cy - 4.5), QPointF(cx - 4.5, cy + 4.5))
        p.end()


# ---------------- 编辑器窗口 ----------------
class EditorWindow(theme.DragMixin, QWidget):
    resizable = True
    min_w = 520
    min_h = 320

    def __init__(self, config):
        super().__init__()
        self.config = config
        self._docs = []          # [{editor, highlighter, path, lang, dirty}]
        self._maximized = False
        self._normal_geom = None
        self._sidebar_w = 150
        self.sidebar_visible = True
        self._sidebar_applied = False
        self._restoring = False
        self.path = ""
        self._lang = "plain"
        self.editor = None
        self.highlighter = None
        # 普通窗口（不置顶），避免覆盖工具条 / 抽屉；打开时自动排列到它们旁边
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("editor")
        self.setMinimumSize(520, 320)
        self._build()
        self._restore_state()

    def paintEvent(self, e):
        p = QPainter(self)
        theme.draw_panel(p, self.rect())

    # ---- 界面 ----
    def _build(self):
        v = QVBoxLayout(self)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(0)

        # 标题栏
        head = QWidget()
        head.setFixedHeight(36)
        head.setStyleSheet("background:transparent;border:none;")
        hl = QHBoxLayout(head)
        hl.setContentsMargins(12, 6, 6, 4)
        hl.setSpacing(6)
        bar = QWidget()
        bar.setFixedSize(2, 14)
        bar.setStyleSheet("background:%s;" % theme.ACCENT)
        bar.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(bar)
        self.lb_title = QLabel("笔记 · 未命名")
        self.lb_title.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.lb_title.setStyleSheet("color:%s;font-size:9.5pt;font-weight:600;"
                                    "background:transparent;" % theme.TEXT)
        hl.addWidget(self.lb_title)
        self.lb_dirty = QLabel("")
        self.lb_dirty.setStyleSheet("color:%s;font-size:8pt;"
                                    "background:transparent;" % theme.ACCENT)
        self.lb_dirty.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        hl.addWidget(self.lb_dirty)
        hl.addStretch()

        hl.addSpacing(2)
        self.btn_min = _TitleButton("min", "最小化（收起到工具条）", self.minimize)
        self.btn_max = _TitleButton("max", "最大化 / 还原", self.toggle_max)
        self.btn_close = _TitleButton("close", "关闭（内容自动保存）",
                                      self.close_editor)
        hl.setSpacing(0)
        hl.addWidget(self.btn_min)
        hl.addWidget(self.btn_max)
        hl.addWidget(self.btn_close)
        v.addWidget(head)

        ln = QWidget()
        ln.setFixedHeight(1)
        ln.setStyleSheet("background:%s;" % theme.BORDER)
        v.addWidget(ln)

        # 工具栏
        tools = QWidget()
        tools.setFixedHeight(34)
        tools.setStyleSheet("background:transparent;border:none;")
        tl = QHBoxLayout(tools)
        tl.setContentsMargins(10, 4, 10, 4)
        tl.setSpacing(6)

        def tbtn(text, tip, cb):
            b = QPushButton(text)
            b.setFixedHeight(22)
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(
                "QPushButton{background:%s;color:%s;border:1px solid %s;"
                "border-radius:%s;font-size:8pt;padding:0 9px;}"
                "QPushButton:hover{background:%s;border-color:%s;}"
                % (theme.BG_CARD, theme.TEXT, theme.BORDER, theme.RADIUS,
                   theme.BG_HOVER, theme.BORDER_LIGHT))
            b.clicked.connect(cb)
            return b

        self.btn_side = tbtn("«", "收起记录文件列表", self._toggle_sidebar)
        self.btn_side.setFixedWidth(26)
        self.btn_side.setStyleSheet(
            "QPushButton{background:%s;color:%s;border:1px solid %s;"
            "border-radius:%s;font-size:9pt;padding:0;}"
            "QPushButton:hover{background:%s;border-color:%s;color:%s;}"
            % (theme.BG_CARD, theme.TEXT_SEC, theme.BORDER, theme.RADIUS,
               theme.BG_HOVER, theme.BORDER_LIGHT, theme.TEXT))
        tl.addWidget(self.btn_side)
        tl.addWidget(tbtn("新建", "新建标签（可同时打开多个记录文件）", self.new_file))
        tl.addWidget(tbtn("打开", "打开文件（JSON/HTML/BAT/Markdown/文本）",
                          self.open_file))
        tl.addWidget(tbtn("保存", "保存当前标签（Ctrl+S）", self.save_file))
        tl.addWidget(tbtn("另存为", "另存为", self.save_file_as))
        tl.addSpacing(4)
        lb = QLabel("格式")
        lb.setStyleSheet("color:%s;font-size:8pt;background:transparent;"
                         % theme.TEXT_SEC)
        tl.addWidget(lb)
        self.btn_lang = QPushButton("纯文本 ▾")
        self.btn_lang.setFixedHeight(22)
        self.btn_lang.setMinimumWidth(92)
        self.btn_lang.setCursor(Qt.PointingHandCursor)
        self.btn_lang.setToolTip("切换当前标签的语法高亮格式")
        self.btn_lang.setStyleSheet(
            "QPushButton{background:%s;color:%s;border:1px solid %s;"
            "border-radius:%s;font-size:8pt;padding:0 8px;text-align:left;}"
            "QPushButton:hover{background:%s;border-color:%s;}"
            % (theme.BG_INPUT, theme.TEXT, theme.BORDER, theme.RADIUS,
               theme.BG_HOVER, theme.BORDER_LIGHT))
        self.btn_lang.clicked.connect(self._lang_menu)
        tl.addWidget(self.btn_lang)
        tl.addStretch()
        v.addWidget(tools)

        ln2 = QWidget()
        ln2.setFixedHeight(1)
        ln2.setStyleSheet("background:%s;" % theme.BORDER)
        v.addWidget(ln2)

        # 编辑区：左侧可调宽/可收起的文件列表 + 右侧多标签编辑器
        body = QWidget()
        body.setObjectName("editbody")
        body.setStyleSheet("#editbody{background:transparent;border:none;}")
        bh = QHBoxLayout(body)
        bh.setContentsMargins(8, 6, 8, 8)
        bh.setSpacing(0)

        self.splitter = QSplitter(Qt.Horizontal)
        self.splitter.setObjectName("splitter")
        self.splitter.setChildrenCollapsible(True)
        self.splitter.setHandleWidth(6)
        self.splitter.setStyleSheet(
            "#splitter{background:transparent;border:none;}"
            "#splitter::handle{background:transparent;}"
            "#splitter::handle:hover{background:%s;}"
            % theme.BORDER_LIGHT)

        self.sidebar = QWidget()
        self.sidebar.setObjectName("sidebar")
        self.sidebar.setMinimumWidth(0)
        self.sidebar.setStyleSheet(
            "#sidebar{background:transparent;border:none;}")
        sv = QVBoxLayout(self.sidebar)
        sv.setContentsMargins(0, 0, 0, 0)
        sv.setSpacing(0)
        # 顶部标题带与右侧标签栏同高（34px），保证左右内容框上下对齐
        shw = QWidget()
        shw.setFixedHeight(34)
        shw.setStyleSheet("background:transparent;border:none;")
        sh = QHBoxLayout(shw)
        sh.setContentsMargins(4, 0, 4, 0)
        sh.setSpacing(4)
        lbl_fl = QLabel("记录文件")
        lbl_fl.setStyleSheet("color:%s;font-size:8.5pt;font-weight:600;"
                             "background:transparent;" % theme.TEXT)
        sh.addWidget(lbl_fl)
        self.lb_filecount = QLabel("")
        self.lb_filecount.setStyleSheet("color:%s;font-size:8pt;"
                                        "background:transparent;"
                                        % theme.TEXT_SEC)
        sh.addWidget(self.lb_filecount)
        sh.addStretch()

        def sh_btn(text, tip, cb):
            b = QPushButton(text)
            b.setFixedSize(22, 20)
            b.setToolTip(tip)
            b.setCursor(Qt.PointingHandCursor)
            b.setStyleSheet(
                "QPushButton{background:transparent;border:none;color:%s;"
                "font-size:9.5pt;padding:0;}"
                "QPushButton:hover{color:%s;}" % (theme.TEXT_SEC, theme.TEXT))
            b.clicked.connect(cb)
            return b

        sh.addWidget(sh_btn("⟳", "刷新文件列表", self._refresh_file_list))
        sv.addWidget(shw)

        self.lb_files = QListWidget()
        self.lb_files.setStyleSheet(
            "QListWidget{background:%s;border:1px solid %s;border-radius:%s;"
            "outline:none;color:%s;padding:3px;}"
            "QListWidget::item{color:%s;padding:5px 8px;border:none;}"
            "QListWidget::item:hover{background:%s;}"
            "QListWidget::item:selected{background:%s;color:%s;}"
            % (theme.BG_INPUT, theme.BORDER, theme.RADIUS, theme.TEXT,
               theme.TEXT, theme.BG_HOVER, theme.BG_PRESS, theme.TEXT))
        self.lb_files.setToolTip("双击打开文件 · 右键可重命名、删除或打开所在文件夹")
        self.lb_files.itemDoubleClicked.connect(self._open_list_item)
        self.lb_files.setContextMenuPolicy(Qt.CustomContextMenu)
        self.lb_files.customContextMenuRequested.connect(self._file_list_menu)
        sv.addWidget(self.lb_files, 1)

        # 多标签编辑区（标签栏与左侧“记录文件”标题带同高，内容框上下对齐）
        self.tabs = _TabHost()
        self.tabs.bar.setExpanding(False)
        self.tabs.bar.setElideMode(Qt.ElideRight)
        self.tabs.bar.setMovable(True)
        self.tabs.bar.setUsesScrollButtons(True)
        self.tabs.bar.setDrawBase(False)
        self.tabs.bar.setFixedHeight(34)
        self.tabs.stack.setStyleSheet("background:transparent;border:none;")
        self.tabs.bar.setStyleSheet(
            "QTabBar{background:transparent;border:none;}"
            "QTabBar::tab{background:transparent;color:%s;border:none;"
            "border-bottom:2px solid transparent;padding:6px 2px 4px 10px;"
            "font-size:8.5pt;}"
            "QTabBar::tab:hover{color:%s;}"
            "QTabBar::tab:selected{color:%s;border-bottom:2px solid %s;}"
            % (theme.TEXT_SEC, theme.TEXT, theme.TEXT, theme.ACCENT))
        self.tabs.currentChanged.connect(self._on_tab_changed)

        self.splitter.addWidget(self.sidebar)
        self.splitter.addWidget(self.tabs)
        self.splitter.setStretchFactor(0, 0)
        self.splitter.setStretchFactor(1, 1)
        self.splitter.setCollapsible(0, True)
        self.splitter.setCollapsible(1, False)
        self.splitter.splitterMoved.connect(self._on_splitter_moved)
        bh.addWidget(self.splitter)
        v.addWidget(body, 1)

        ln3 = QWidget()
        ln3.setFixedHeight(1)
        ln3.setStyleSheet("background:%s;" % theme.BORDER)
        v.addWidget(ln3)

        # 状态栏
        status = QWidget()
        status.setFixedHeight(24)
        status.setStyleSheet("background:transparent;border:none;")
        sl = QHBoxLayout(status)
        sl.setContentsMargins(12, 2, 12, 2)
        sl.setSpacing(14)
        self.lb_pos = QLabel("行 1，列 1")
        self.lb_lang = QLabel("纯文本")
        for w in (self.lb_pos, self.lb_lang):
            w.setStyleSheet('color:%s;font-size:7.5pt;font-family:"%s";'
                            'background:transparent;'
                            % (theme.TEXT_SEC, theme.FONT))
            sl.addWidget(w)
        sl.addStretch()
        self.lb_state = QLabel("已自动保存")
        self.lb_state.setStyleSheet('color:%s;font-size:7.5pt;'
                                    'background:transparent;'
                                    % theme.TEXT_DISABLED)
        sl.addWidget(self.lb_state)
        v.addWidget(status)

        self._grip = QSizeGrip(self)
        self._grip.setFixedSize(14, 14)
        self._grip.setStyleSheet("QSizeGrip{background:transparent;}")
        self._grip.installEventFilter(self)
        self._grip.raise_()
        self._save_timer = QTimer(self)
        self._save_timer.setSingleShot(True)
        self._save_timer.timeout.connect(self._persist)

    # ---- 多标签文档管理 ----
    def _doc_title(self, doc):
        name = os.path.basename(doc["path"]) if doc.get("path") else "未命名"
        return ("● " + name) if doc.get("dirty") else name

    def _doc_for_editor(self, ed):
        for d in self._docs:
            if d["editor"] is ed:
                return d
        return None

    def _current_doc(self):
        ed = self.tabs.currentWidget()
        if ed is None:
            return self._docs[-1] if self._docs else None
        return self._doc_for_editor(ed)

    def _make_tab_close(self, ed):
        btn = QPushButton("✕")
        btn.setFixedSize(16, 16)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setToolTip("关闭此标签")
        btn.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:%s;"
            "font-size:7.5pt;padding:0;}"
            "QPushButton:hover{background:%s;color:%s;border-radius:%s;}"
            % (theme.TEXT_SEC, theme.BG_HOVER, theme.TEXT, theme.RADIUS))
        btn.clicked.connect(lambda _, e=ed: self._close_doc(e))
        return btn

    def _add_doc(self, text="", path="", lang=None, make_current=True):
        ed = CodeEditor()
        if text:
            ed.setPlainText(text)
        if not lang:
            lang = lang_from_path(path) if path else "plain"
        if lang not in LANG_LABEL:
            lang = "plain"
        hl = Highlighter(ed.document())
        hl.set_language(lang)
        doc = {"editor": ed, "highlighter": hl, "path": path or "",
               "lang": lang, "dirty": False,
               "last_text": ed.toPlainText()}
        self._docs.append(doc)
        idx = self.tabs.addTab(ed, self._doc_title(doc))
        self.tabs.tabBar().setTabButton(idx, QTabBar.RightSide,
                                        self._make_tab_close(ed))
        ed.textChanged.connect(lambda e=ed: self._on_text_changed(e))
        ed.cursorPositionChanged.connect(lambda e=ed: self._update_status(e))
        self._sync_tab_titles()
        if make_current:
            self.tabs.setCurrentWidget(ed)
            self._on_tab_changed(self.tabs.currentIndex())
            ed.setFocus()
        return doc

    def _sync_tab_titles(self):
        n = len(self._docs)
        for d in self._docs:
            idx = self.tabs.indexOf(d["editor"])
            if idx < 0:
                continue
            self.tabs.setTabText(idx, self._doc_title(d))
            self.tabs.setTabToolTip(idx, d["path"] or "未命名（尚未保存到文件）")
            btn = self.tabs.tabBar().tabButton(idx, QTabBar.RightSide)
            if btn is not None:
                btn.setVisible(n > 1)

    def _on_tab_changed(self, idx):
        ed = self.tabs.widget(idx) if idx >= 0 else None
        doc = self._doc_for_editor(ed) if ed is not None else None
        if doc is None:
            return
        self.editor = ed
        self.highlighter = doc["highlighter"]
        self.path = doc["path"]
        self._lang = doc["lang"]
        self._update_title()
        self._update_lang_button()
        self._update_status(ed)
        self.lb_dirty.setText("●" if doc.get("dirty") else "")
        self.lb_state.setText("未保存…" if doc.get("dirty") else "已自动保存")
        self._sync_tab_titles()
        self._refresh_file_list()
        if hasattr(self, "_save_timer") and not self._restoring:
            self._save_timer.start(500)

    # ---- 尺寸/窗口 ----
    def resizeEvent(self, e):
        super().resizeEvent(e)
        try:
            self._grip.move(self.width() - self._grip.width() - 2,
                            self.height() - self._grip.height() - 2)
            self._grip.raise_()
        except Exception:
            pass

    def showEvent(self, e):
        super().showEvent(e)
        if not self._sidebar_applied:
            QTimer.singleShot(0, self._apply_sidebar)

    def keyPressEvent(self, e):
        if e.matches(QKeySequence.Save):
            self.save_file()
            return
        super().keyPressEvent(e)

    # ---- 左侧文件列表：可收起、可拖宽 ----
    def _update_side_toggle(self):
        if not hasattr(self, "btn_side"):
            return
        if self.sidebar_visible:
            self.btn_side.setText("«")
            self.btn_side.setToolTip("收起记录文件列表")
        else:
            self.btn_side.setText("»")
            self.btn_side.setToolTip("展开记录文件列表")

    def _apply_sidebar(self):
        total = max(300, self.splitter.width())
        if self.sidebar_visible:
            w = max(100, min(int(self._sidebar_w), int(total * 0.55)))
        else:
            w = 0
        self.splitter.setSizes([w, max(100, total - w)])
        self._sidebar_applied = True
        self._update_side_toggle()

    def _on_splitter_moved(self, pos, index):
        sizes = self.splitter.sizes()
        if len(sizes) != 2:
            return
        if sizes[0] <= 36:
            self.sidebar_visible = False
        else:
            self.sidebar_visible = True
            self._sidebar_w = max(100, sizes[0])
        self._update_side_toggle()
        if not self._restoring:
            self._save_timer.start(400)

    def _set_sidebar_visible(self, vis):
        self.sidebar_visible = bool(vis)
        self._apply_sidebar()
        if not self._restoring:
            self._save_timer.start(300)

    def _toggle_sidebar(self):
        self._set_sidebar_visible(not self.sidebar_visible)

    # ---- 状态持久化 ----
    def _records_dir(self):
        d = os.path.join(os.path.expanduser("~"), "Documents", "桌面管家记录")
        try:
            os.makedirs(d, exist_ok=True)
        except Exception:
            pass
        return d

    def _refresh_file_list(self):
        if not hasattr(self, "lb_files"):
            return
        self.lb_files.clear()
        dirs = [self._records_dir()]
        if self.path:
            pd = os.path.dirname(os.path.abspath(self.path))
            if pd and pd not in dirs and os.path.isdir(pd):
                dirs.append(pd)
        exts = (".json", ".html", ".htm", ".bat", ".cmd", ".md",
                ".markdown", ".txt")
        entries = []
        seen = set()
        for d in dirs:
            try:
                for name in os.listdir(d):
                    full = os.path.join(d, name)
                    if full in seen:
                        continue
                    if os.path.isfile(full) and name.lower().endswith(exts):
                        seen.add(full)
                        try:
                            entries.append((os.path.getmtime(full), name, full))
                        except Exception:
                            entries.append((0, name, full))
            except Exception:
                pass
        entries.sort(key=lambda x: -x[0])
        cur_item = None
        for _, name, full in entries:
            it = QListWidgetItem(name)
            it.setData(Qt.UserRole, full)
            it.setToolTip(full)
            self.lb_files.addItem(it)
            if self.path and os.path.abspath(self.path) == os.path.abspath(full):
                cur_item = it
        self.lb_filecount.setText("(%d)" % len(entries))
        if cur_item is not None:
            self.lb_files.setCurrentItem(cur_item)

    def _open_list_item(self, item):
        path = item.data(Qt.UserRole)
        if path:
            self._open_path(path)

    def _file_list_menu(self, pos):
        item = self.lb_files.itemAt(pos)
        if item is None:
            return
        path = item.data(Qt.UserRole)
        if not path:
            return
        m = QMenu(self)
        a_open = QAction("打开", m)
        a_open.triggered.connect(lambda: self._open_list_item(item))
        a_rename = QAction("重命名…", m)
        a_rename.triggered.connect(lambda: self._rename_list_file(path))
        a_reveal = QAction("打开所在文件夹", m)
        a_reveal.triggered.connect(
            lambda: QDesktopServices.openUrl(
                QUrl.fromLocalFile(os.path.dirname(path))))
        a_delete = QAction("删除文件…", m)
        a_delete.triggered.connect(lambda: self._delete_list_file(path))
        m.addAction(a_open)
        m.addAction(a_rename)
        m.addAction(a_reveal)
        m.addSeparator()
        m.addAction(a_delete)
        m.exec_(self.lb_files.viewport().mapToGlobal(pos))

    def _rename_list_file(self, path):
        old_name = os.path.basename(path)
        folder = os.path.dirname(path)
        new_name, ok = QInputDialog.getText(self, "重命名文件", "新文件名：",
                                            text=old_name)
        if not ok:
            return
        new_name = new_name.strip()
        if not new_name or new_name == old_name:
            return
        if any(ch in new_name for ch in '/\\:*?"<>|'):
            QMessageBox.warning(self, "名称无效", "文件名不能包含 \\ / : * ? \" < > |")
            return
        if not os.path.splitext(new_name)[1] and os.path.splitext(old_name)[1]:
            new_name += os.path.splitext(old_name)[1]
        new_path = os.path.join(folder, new_name)
        if os.path.exists(new_path) and os.path.normcase(
                os.path.abspath(new_path)) != os.path.normcase(os.path.abspath(path)):
            QMessageBox.warning(self, "重命名失败", "目标文件已存在：\n%s" % new_name)
            return
        try:
            os.rename(path, new_path)
        except Exception as e:
            QMessageBox.warning(self, "重命名失败", str(e))
            return
        self._update_doc_paths(path, new_path)
        self._refresh_file_list()
        if hasattr(self, "_save_timer"):
            self._save_timer.start(300)

    def _update_doc_paths(self, old_path, new_path):
        old_abs = os.path.normcase(os.path.abspath(old_path))
        new_abs = os.path.abspath(new_path)
        cur = self._current_doc()
        for doc in self._docs:
            if doc.get("path") and os.path.normcase(
                    os.path.abspath(doc["path"])) == old_abs:
                doc["path"] = new_abs
                if doc is cur:
                    self.path = new_abs
        if cur is not None:
            self._update_title()
        self._sync_tab_titles()

    def _delete_list_file(self, path):
        name = os.path.basename(path)
        ret = QMessageBox.question(
            self, "删除文件",
            "确定删除「%s」吗？\n删除后无法恢复。" % name,
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ret != QMessageBox.Yes:
            return
        try:
            os.remove(path)
        except Exception as e:
            QMessageBox.warning(self, "删除失败", str(e))
            return
        target = os.path.normcase(os.path.abspath(path))
        removed = [d for d in self._docs
                   if d.get("path") and os.path.normcase(
                       os.path.abspath(d["path"])) == target]
        for doc in removed:
            ed = doc["editor"]
            idx = self.tabs.indexOf(ed)
            self.tabs.blockSignals(True)
            if idx >= 0:
                self.tabs.removeTab(idx)
            self.tabs.blockSignals(False)
            try:
                self._docs.remove(doc)
            except ValueError:
                pass
            ed.setParent(None)
            ed.deleteLater()
        if removed:
            if not self._docs:
                self._add_doc("", "", "plain")
            else:
                self._on_tab_changed(self.tabs.currentIndex())
            self._sync_tab_titles()
        self._refresh_file_list()
        if hasattr(self, "_save_timer"):
            self._save_timer.start(200)

    def open_external(self, path):
        """供抽屉右键「用笔记编辑」调用：打开外部文件为标签页。"""
        self._open_path(path)

    def _open_path(self, path):
        path = os.path.abspath(path)
        # 已在某个标签中打开：直接切换过去
        for d in self._docs:
            if d["path"] and os.path.abspath(d["path"]) == path:
                self.tabs.setCurrentWidget(d["editor"])
                return
        try:
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                data = f.read()
        except Exception as e:
            QMessageBox.warning(self, "打开失败", str(e))
            return
        # 当前若是空白未命名的标签，直接复用，避免堆积空标签
        cur = self._current_doc()
        if cur and not cur["path"] and not cur["editor"].toPlainText() \
                and not cur.get("dirty"):
            cur["editor"].blockSignals(True)
            cur["editor"].setPlainText(data)
            cur["editor"].blockSignals(False)
            cur["path"] = path
            cur["lang"] = lang_from_path(path)
            cur["dirty"] = False
            cur["last_text"] = cur["editor"].toPlainText()
            cur["highlighter"].set_language(cur["lang"])
            self._on_tab_changed(self.tabs.currentIndex())
        else:
            self._add_doc(data, path, lang_from_path(path))
        self._refresh_file_list()
        self._save_timer.start(300)

    def _restore_state(self):
        st = self.config.get("editor") or {}
        self._restoring = True
        tabs_data = st.get("tabs")
        if not isinstance(tabs_data, list) or not tabs_data:
            # 兼容旧版单文本 / notes 数据
            text = st.get("text", "")
            if not text:
                old = self.config.get("notes") or []
                if old:
                    parts = [n.get("content", "") for n in old
                             if n.get("content")]
                    text = "\n\n".join(parts)
            opath = st.get("path", "")
            olang = st.get("lang") or (lang_from_path(opath) if opath
                                       else "plain")
            tabs_data = [{"path": opath, "text": text, "lang": olang}]
        for td in tabs_data:
            if not isinstance(td, dict):
                continue
            opath = td.get("path", "") or ""
            olang = td.get("lang") or (lang_from_path(opath) if opath
                                       else "plain")
            self._add_doc(td.get("text", "") or "", opath, olang,
                          make_current=False)
        if not self._docs:
            self._add_doc("", "", "plain", make_current=False)
        active = int(st.get("active", 0) or 0)
        active = max(0, min(len(self._docs) - 1, active))
        self.tabs.setCurrentIndex(active)
        try:
            self._sidebar_w = max(100, int(st.get("sidebar_width", 150) or 150))
        except Exception:
            self._sidebar_w = 150
        self.sidebar_visible = bool(st.get("sidebar", True))

        g = st.get("geometry")
        scr = QApplication.primaryScreen()
        avail = scr.availableGeometry()
        if isinstance(g, list) and len(g) == 4:
            rect = QRect(int(g[0]), int(g[1]), max(520, int(g[2])),
                         max(320, int(g[3])))
            if not any(s.availableGeometry().intersects(rect)
                       for s in QApplication.screens()):
                rect = QRect(avail.center().x() - 360,
                             avail.center().y() - 260, 720, 520)
            self.setGeometry(rect)
        else:
            self.resize(720, 520)
            self.move(avail.center().x() - 360, avail.center().y() - 260)
        for d in self._docs:
            d["dirty"] = False
        self._restoring = False
        self._on_tab_changed(self.tabs.currentIndex())
        self._sync_tab_titles()
        self._refresh_file_list()
        self._update_side_toggle()

    def _persist(self):
        st = self.config.data.get("editor")
        if not isinstance(st, dict):
            st = {}
            self.config.data["editor"] = st
        tabs = []
        for d in self._docs:
            tabs.append({
                "path": d["path"],
                "text": d["editor"].toPlainText(),
                "lang": d["lang"],
            })
        st["tabs"] = tabs
        st["active"] = max(0, self.tabs.currentIndex())
        g = self.geometry()
        st["geometry"] = [g.x(), g.y(), g.width(), g.height()]
        st["sidebar"] = bool(self.sidebar_visible)
        st["sidebar_width"] = int(self._sidebar_w)
        cur = self._current_doc()
        if cur is not None:
            st["text"] = cur["editor"].toPlainText()
            st["path"] = cur["path"]
            st["lang"] = cur["lang"]
        self.config.save()
        self.lb_state.setText("已自动保存")

    # ---- 语言 / 标题 ----
    def _current_lang(self):
        return getattr(self, "_lang", "plain")

    def _update_lang_button(self):
        label = LANG_LABEL.get(self._current_lang(), "纯文本")
        self.btn_lang.setText(label + " ▾")
        self.lb_lang.setText(label)

    def _lang_menu(self):
        m = QMenu(self)
        for key, label in (("json", "JSON"), ("html", "HTML"), ("bat", "BAT"),
                           ("markdown", "Markdown"), ("plain", "纯文本")):
            a = QAction(label, m)
            a.setCheckable(True)
            a.setChecked(key == self._current_lang())
            a.triggered.connect(lambda _, k=key: self._apply_language(k))
            m.addAction(a)
        m.exec_(self.btn_lang.mapToGlobal(self.btn_lang.rect().bottomLeft()))

    def _apply_language(self, lang, doc=None):
        if lang not in LANG_LABEL:
            lang = "plain"
        doc = doc or self._current_doc()
        if doc is None:
            return
        doc["lang"] = lang
        doc["highlighter"].set_language(lang)
        if doc is self._current_doc():
            self._lang = lang
            self._update_lang_button()
        if hasattr(self, "_save_timer") and not self._restoring:
            self._save_timer.start(300)

    def _on_text_changed(self, ed=None):
        doc = self._doc_for_editor(ed) if ed is not None else self._current_doc()
        if doc is None:
            return
        txt = doc["editor"].toPlainText()
        if txt == doc.get("last_text"):
            # 仅语法高亮刷新了格式、文本未变，不算修改
            if doc is self._current_doc():
                self._update_status(doc["editor"])
            return
        doc["last_text"] = txt
        if not self._restoring:
            doc["dirty"] = True
        self._sync_tab_titles()
        if doc is self._current_doc():
            if self.lb_dirty.text() != "●":
                self.lb_dirty.setText("●")
            self.lb_state.setText("未保存…")
            self._update_status(ed or doc["editor"])
        if hasattr(self, "_save_timer") and not self._restoring:
            self._save_timer.start(700)

    def _update_title(self):
        doc = self._current_doc()
        name = os.path.basename(doc["path"]) if (doc and doc.get("path")) \
            else "未命名"
        self.lb_title.setText("笔记 · %s" % name)

    def _update_status(self, ed=None):
        ed = ed or self.editor
        if ed is None:
            return
        if self.tabs.currentWidget() is not ed:
            return
        c = ed.textCursor()
        self.lb_pos.setText("行 %d，列 %d" % (c.blockNumber() + 1,
                                              c.positionInBlock() + 1))

    def _mark_custom_width(self):
        st = self.config.data.get("editor")
        if not isinstance(st, dict):
            st = {}
            self.config.data["editor"] = st
        if not st.get("custom_width"):
            st["custom_width"] = True

    def eventFilter(self, obj, ev):
        from PyQt5.QtCore import QEvent
        if obj is getattr(self, "_grip", None) and \
                ev.type() == QEvent.MouseButtonRelease:
            self._mark_custom_width()
            self._save_timer.start(300)
        return super().eventFilter(obj, ev)

    def on_resized(self):
        self._mark_custom_width()
        self._save_timer.start(300)

    # ---- 文件操作 ----
    def new_file(self):
        cur = self._current_doc()
        if cur and not cur["path"] and not cur["editor"].toPlainText().strip() \
                and not cur.get("dirty"):
            cur["editor"].setFocus()
            return
        self._add_doc("", "", "plain")
        self._save_timer.start(300)

    def open_file(self):
        start_dir = os.path.dirname(self.path) if self.path \
            else self._records_dir()
        path, _ = QFileDialog.getOpenFileName(
            self, "打开文件", start_dir,
            "支持格式 (*.json *.html *.htm *.bat *.cmd *.md *.markdown *.txt);;"
            "JSON (*.json);;HTML (*.html *.htm);;批处理 (*.bat *.cmd);;"
            "Markdown (*.md *.markdown);;所有文件 (*.*)")
        if not path:
            return
        self._open_path(path)

    def save_file(self):
        doc = self._current_doc()
        if doc is None:
            return False
        if doc["path"]:
            return self._write_to(doc, doc["path"])
        return self.save_file_as()

    def save_file_as(self):
        doc = self._current_doc()
        if doc is None:
            return False
        lang = doc["lang"]
        ext = {"json": "json", "html": "html", "bat": "bat",
               "markdown": "md"}.get(lang, "txt")
        default = doc["path"] or os.path.join(
            self._records_dir(), "未命名.%s" % ext)
        filters = ("JSON (*.json);;HTML (*.html);;批处理 (*.bat);;"
                   "Markdown (*.md);;文本文件 (*.txt);;所有文件 (*.*)")
        path, _ = QFileDialog.getSaveFileName(self, "另存为", default, filters)
        if not path:
            return False
        if not os.path.splitext(path)[1]:
            path += "." + ext
        if not self._write_to(doc, path):
            return False
        doc["path"] = os.path.abspath(path)
        if doc["lang"] == "plain":
            self._apply_language(lang_from_path(path), doc)
        self._on_tab_changed(self.tabs.currentIndex())
        self._refresh_file_list()
        self._save_timer.start(200)
        return True

    def _write_to(self, doc, path):
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(doc["editor"].toPlainText())
        except Exception as e:
            QMessageBox.warning(self, "保存失败", str(e))
            return False
        doc["dirty"] = False
        doc["last_text"] = doc["editor"].toPlainText()
        self._sync_tab_titles()
        if doc is self._current_doc():
            self.lb_dirty.setText("")
            self.lb_state.setText("已保存")
        self._save_timer.stop()
        self._persist()
        self._refresh_file_list()
        return True

    def _close_doc(self, ed):
        doc = self._doc_for_editor(ed)
        if doc is None:
            return
        self.tabs.setCurrentWidget(ed)
        if doc.get("dirty"):
            name = os.path.basename(doc["path"]) if doc.get("path") else "未命名"
            mb = QMessageBox(self)
            mb.setWindowTitle("关闭标签")
            mb.setText("「%s」有未保存的修改，是否保存？" % name)
            b_save = mb.addButton("保存", QMessageBox.AcceptRole)
            b_discard = mb.addButton("不保存", QMessageBox.DestructiveRole)
            b_cancel = mb.addButton("取消", QMessageBox.RejectRole)
            mb.exec_()
            clicked = mb.clickedButton()
            if clicked is b_cancel:
                return
            if clicked is b_save:
                if not self.save_file():
                    return
        idx = self.tabs.indexOf(ed)
        self.tabs.blockSignals(True)
        if idx >= 0:
            self.tabs.removeTab(idx)
        self.tabs.blockSignals(False)
        try:
            self._docs.remove(doc)
        except ValueError:
            pass
        ed.setParent(None)
        ed.deleteLater()
        if not self._docs:
            self._add_doc("", "", "plain")
        else:
            self._on_tab_changed(self.tabs.currentIndex())
        self._sync_tab_titles()
        self._refresh_file_list()
        self._save_timer.start(200)

    # ---- 窗口控制 ----
    def show_panel(self, anchors=None, default_width=None):
        """首次打开时自动吸附排列在其他窗口（抽屉/工具条）旁边，不覆盖它们。

        default_width: 未手动调整过编辑器宽度时，默认宽度与顶部工具条一致。
        """
        if self.isMinimized():
            self.showNormal()
            self.raise_()
            self.activateWindow()
            return
        if not self.isVisible():
            st = self.config.get("editor") or {}
            dw = int(default_width or 0)
            if dw and not st.get("custom_width") and dw >= self.min_w:
                if self.width() != dw:
                    self.resize(dw, self.height())
            vis = [w for w in (anchors or [])
                   if w is not None and w.isVisible()]
            if vis:
                union = vis[0].frameGeometry()
                for w in vis[1:]:
                    union = union.united(w.frameGeometry())
                scr = theme.screen_for(union.center()) \
                    or QApplication.primaryScreen()
                g = scr.availableGeometry()
                cw, ch = self.width(), self.height()
                cand = None
                if union.right() + 8 + cw <= g.right():
                    cand = QPoint(union.right() + 8, union.top())
                elif union.left() - 8 - cw >= g.left():
                    cand = QPoint(union.left() - 8 - cw, union.top())
                elif union.bottom() + 8 + ch <= g.bottom():
                    cand = QPoint(union.left(), union.bottom() + 8)
                if cand is not None:
                    cand = theme.clamp_to_screen(self, cand)
                    cand = theme.snap_move(self, cand)
                    self.move(cand)
                else:
                    self.move(theme.clamp_to_screen(self, self.pos()))
            else:
                scr = QApplication.primaryScreen()
                g = scr.availableGeometry()
                self.move(g.center().x() - self.width() // 2,
                          g.center().y() - self.height() // 2)
        self.show()
        self.raise_()
        self.activateWindow()

    def minimize(self):
        self._persist()
        self.showMinimized()

    def toggle_max(self):
        if not self._maximized:
            self._normal_geom = self.geometry()
            scr = theme.screen_for(self.frameGeometry().center()) \
                or QApplication.primaryScreen()
            g = scr.availableGeometry()
            self.setGeometry(g)
            self._maximized = True
            self.btn_max.set_kind("restore")
        else:
            if self._normal_geom is not None:
                self.setGeometry(self._normal_geom)
            self._maximized = False
            self.btn_max.set_kind("max")
        self._save_timer.start(300)

    def close_editor(self):
        self._persist()
        self.hide()

    def closeEvent(self, e):
        self._persist()
        e.ignore()
        self.hide()
