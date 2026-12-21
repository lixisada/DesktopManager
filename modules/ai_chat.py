# -*- coding: utf-8 -*-
"""AI 助手：OpenAI 兼容模型配置 + 流式对话面板。"""
import html
import os
import re
import threading
import time
from urllib.parse import urlparse

from PyQt5.QtCore import Qt, QTimer, QThread, pyqtSignal
from PyQt5.QtGui import QPainter, QTextCursor
from PyQt5.QtWidgets import (QApplication, QWidget, QDialog, QLabel, QPushButton,
                             QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox,
                             QLineEdit, QTextBrowser, QPlainTextEdit,
                             QFileDialog)

from utils import ai_client, doc_reader, secret_store, theme, web_search

AI_PRESETS = [
    ("DeepSeek（推荐）", "https://api.deepseek.com/v1", "deepseek-chat"),
    ("OpenAI", "https://api.openai.com/v1", "gpt-4o-mini"),
    ("通义千问（DashScope 兼容）",
     "https://dashscope.aliyuncs.com/compatible-mode/v1", "qwen-plus"),
    ("智谱 GLM", "https://open.bigmodel.cn/api/paas/v4", "glm-4-flash"),
    ("阿里云百炼 Token Plan",
     "https://token-plan.maas.qianwenaiapi.com/compatible-mode/v1",
     "qwen3.7-plus"),
    ("Ollama 本地", "http://localhost:11434/v1", "qwen2.5:7b"),
    ("自定义", "", ""),
]


def _md_inline(text):
    s = html.escape(text)
    codes = []

    def _code(m):
        codes.append(m.group(1))
        return "\x00C%d\x00" % (len(codes) - 1)

    s = re.sub(r"`([^`\n]+)`", _code, s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^\s)]+)\)",
               r'<a href="\2" style="color:%s;">\1</a>' % theme.ACCENT, s)
    s = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"(?<!\*)\*([^*\n]+)\*(?!\*)", r"<i>\1</i>", s)
    for i, code in enumerate(codes):
        # 此时 s 已经过 html.escape，code 内的特殊字符无需再次转义
        s = s.replace("\x00C%d\x00" % i, "<code>%s</code>" % code)
    return s


def markdown_to_html(text):
    """轻量 Markdown → HTML，满足聊天面板常见格式（适配 Qt 5.9）。"""
    lines = str(text or "").replace("\r\n", "\n").replace("\r", "\n").split("\n")
    out = []
    para = []
    code = []
    in_code = False
    list_tag = ""
    list_items = []

    def flush_para():
        if para:
            out.append('<p style="margin:0 0 7px 0;line-height:160%%;">%s</p>'
                       % "<br>".join(_md_inline(x) for x in para))
            para.clear()

    def flush_list():
        nonlocal list_tag
        if list_items:
            out.append("<%s style=\"margin:0 0 7px 0;\">%s</%s>"
                       % (list_tag, "".join("<li>%s</li>" % _md_inline(x)
                                            for x in list_items), list_tag))
            list_items.clear()
        list_tag = ""

    def flush_code():
        if code:
            out.append('<pre style="font-family:\'%s\';font-size:9pt;'
                       'margin:4px 0 8px 0;">%s</pre>'
                       % (theme.FONT_MONO, html.escape("\n".join(code))))
            code.clear()

    for line in lines:
        stripped = line.strip()
        if stripped.startswith("```"):
            flush_para()
            flush_list()
            if not in_code:
                in_code = True
                code.clear()
            else:
                in_code = False
                flush_code()
            continue
        if in_code:
            code.append(line)
            continue
        m = re.match(r"^(#{1,4})\s+(.*)$", stripped)
        if m:
            flush_para()
            flush_list()
            level = min(4, len(m.group(1)) + 1)
            out.append('<h%d style="margin:8px 0 4px 0;">%s</h%d>'
                       % (level, _md_inline(m.group(2)), level))
            continue
        m = re.match(r"^[-*]\s+(.*)$", stripped)
        if m:
            flush_para()
            if list_tag and list_tag != "ul":
                flush_list()
            list_tag = "ul"
            list_items.append(m.group(1))
            continue
        m = re.match(r"^\d+[.)]\s+(.*)$", stripped)
        if m:
            flush_para()
            if list_tag and list_tag != "ol":
                flush_list()
            list_tag = "ol"
            list_items.append(m.group(1))
            continue
        if not stripped:
            flush_para()
            flush_list()
            continue
        flush_list()
        para.append(line)
    flush_para()
    flush_list()
    if in_code:
        flush_code()
    return "".join(out)


class _ChatWorker(QThread):
    delta = pyqtSignal(str)
    status = pyqtSignal(str)
    ok = pyqtSignal()
    fail = pyqtSignal(str)
    cancelled = pyqtSignal()

    def __init__(self, base_url, api_key, model, messages, system_prompt="",
                 temperature=0.7, max_tokens=0, web_enabled=False, query=""):
        super().__init__()
        self.base_url = base_url
        self.api_key = api_key
        self.model = model
        self.messages = list(messages)
        self.system_prompt = system_prompt or ""
        self.temperature = temperature
        self.max_tokens = max_tokens
        self.web_enabled = bool(web_enabled)
        self.query = query or ""
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        try:
            msgs = []
            if self.system_prompt.strip():
                msgs.append({"role": "system", "content": self.system_prompt.strip()})
            if self.web_enabled and self.query.strip():
                self.status.emit("正在联网搜索…")
                try:
                    results = web_search.search_and_collect(
                        self.query, limit=6, fetch_top=3)
                    ctx = web_search.build_context(results)
                except Exception as e:
                    self.fail.emit("联网搜索失败：%s（可关闭输入框下方「联网」后重试）"
                                   % e)
                    return
                if ctx:
                    msgs.append({
                        "role": "system",
                        "content": (
                            "当前时间：%s。\n你已开启联网查询，下面是刚刚通过搜索引擎"
                            "获取的实时网页结果。请优先基于这些结果回答用户问题，"
                            "引用信息时标注来源编号与链接；如果这些结果没有覆盖用户"
                            "询问的时间范围或内容，请如实说明，不要编造。\n\n%s"
                            % (web_search.now_text(), ctx)),
                    })
            if self._cancel.is_set():
                raise ai_client.AICancelled()
            msgs.extend(self.messages)
            self.status.emit("正在思考…")
            for chunk in ai_client.iter_chat_stream(
                    self.base_url, self.api_key, self.model, msgs,
                    temperature=self.temperature, max_tokens=self.max_tokens,
                    cancel_event=self._cancel):
                if self._cancel.is_set():
                    raise ai_client.AICancelled()
                if chunk:
                    self.delta.emit(chunk)
            if self._cancel.is_set():
                self.cancelled.emit()
            else:
                self.ok.emit()
        except ai_client.AICancelled:
            self.cancelled.emit()
        except ai_client.AIError as e:
            self.fail.emit(str(e))
        except Exception as e:
            self.fail.emit("请求失败：%s" % e)


class _ChatInput(QPlainTextEdit):
    submitted = pyqtSignal()

    def keyPressEvent(self, e):
        if e.key() in (Qt.Key_Return, Qt.Key_Enter) and \
                not (e.modifiers() & Qt.ShiftModifier):
            e.accept()
            self.submitted.emit()
            return
        super().keyPressEvent(e)


class AISettingsDialog(theme.DragMixin, QDialog):
    """模型接入配置：服务预设 / 接口地址 / 模型 / API Key / 系统提示词。"""

    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self._clear_key = False
        self.setWindowTitle("AI 模型设置")
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint |
                            Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(500)

        ai = config.get("ai") or {}
        v = QVBoxLayout(self)
        v.setContentsMargins(22, 16, 22, 16)
        v.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(8)
        bar = QWidget()
        bar.setFixedSize(3, 16)
        bar.setStyleSheet("background:%s;" % theme.ACCENT)
        head.addWidget(bar)
        title = QLabel("AI 模型设置")
        title.setStyleSheet("color:%s;font-family:'%s';font-size:11pt;"
                            "font-weight:600;background:transparent;"
                            % (theme.TEXT, theme.FONT))
        head.addWidget(title)
        head.addStretch()
        close = QPushButton("✕")
        close.setFixedSize(26, 24)
        close.setCursor(Qt.PointingHandCursor)
        close.setStyleSheet(self._ghost_qss())
        close.clicked.connect(self.reject)
        head.addWidget(close)
        v.addLayout(head)

        form = QFormLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(8)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)

        self.cb_preset = QComboBox()
        for name, _url, _model in AI_PRESETS:
            self.cb_preset.addItem(name)
        self.cb_preset.setStyleSheet(self._input_qss())
        self.cb_preset.activated.connect(self._apply_preset)
        form.addRow(self._label("服务预设"), self.cb_preset)

        self.ed_url = QLineEdit(str(ai.get("base_url") or ""))
        self.ed_url.setPlaceholderText("例如 https://api.deepseek.com/v1")
        self.ed_url.setStyleSheet(self._input_qss())
        form.addRow(self._label("接口地址"), self.ed_url)

        self.ed_model = QLineEdit(str(ai.get("model") or ""))
        self.ed_model.setPlaceholderText("例如 deepseek-chat")
        self.ed_model.setStyleSheet(self._input_qss())
        form.addRow(self._label("模型名称"), self.ed_model)

        key_row = QHBoxLayout()
        key_row.setSpacing(6)
        self.ed_key = QLineEdit()
        self.ed_key.setEchoMode(QLineEdit.Password)
        if secret_store.has_api_key():
            self.ed_key.setPlaceholderText("已保存在 Windows 凭据管理器，留空表示不修改")
        else:
            self.ed_key.setPlaceholderText("本地服务（如 Ollama）可留空")
        self.ed_key.setStyleSheet(self._input_qss())
        key_row.addWidget(self.ed_key)
        self.btn_clear_key = QPushButton("清除密钥")
        self.btn_clear_key.setFixedHeight(28)
        self.btn_clear_key.setCursor(Qt.PointingHandCursor)
        self.btn_clear_key.setStyleSheet(self._ghost_qss())
        self.btn_clear_key.clicked.connect(self._on_clear_key)
        key_row.addWidget(self.btn_clear_key)
        form.addRow(self._label("API Key"), key_row)

        self.ed_system = QLineEdit(str(ai.get("system_prompt") or ""))
        self.ed_system.setPlaceholderText("可选，例如：你是简洁、直接的中文助手")
        self.ed_system.setStyleSheet(self._input_qss())
        form.addRow(self._label("系统提示词"), self.ed_system)
        v.addLayout(form)

        self.lb_tip = QLabel("API Key 会保存到 Windows 凭据管理器，"
                             "不会写入 config.json，也不会上传到其他服务。")
        self.lb_tip.setWordWrap(True)
        self.lb_tip.setStyleSheet("color:%s;font-family:'%s';font-size:8.5pt;"
                                  "background:transparent;"
                                  % (theme.TEXT_SEC, theme.FONT))
        v.addWidget(self.lb_tip)

        self.lb_error = QLabel("")
        self.lb_error.setWordWrap(True)
        self.lb_error.setStyleSheet("color:%s;font-size:8.5pt;"
                                    "background:transparent;" % theme.ACCENT_HOVER)
        self.lb_error.hide()
        v.addWidget(self.lb_error)

        row = QHBoxLayout()
        row.addStretch()
        btn_cancel = QPushButton("取消")
        btn_cancel.setFixedHeight(30)
        btn_cancel.setCursor(Qt.PointingHandCursor)
        btn_cancel.setStyleSheet(self._ghost_qss())
        btn_cancel.clicked.connect(self.reject)
        row.addWidget(btn_cancel)
        btn_save = QPushButton("保存")
        btn_save.setFixedHeight(30)
        btn_save.setCursor(Qt.PointingHandCursor)
        btn_save.setStyleSheet(
            "QPushButton{background:%s;color:#fff;border:1px solid %s;"
            "padding:2px 22px;font-size:9pt;font-family:'%s';}"
            "QPushButton:hover{background:%s;border-color:%s;}"
            % (theme.ACCENT, theme.ACCENT, theme.FONT,
               theme.ACCENT_HOVER, theme.ACCENT_HOVER))
        btn_save.clicked.connect(self._save)
        row.addWidget(btn_save)
        v.addLayout(row)

        self._match_preset(ai.get("base_url") or "", ai.get("model") or "")

    @staticmethod
    def _label(text):
        lb = QLabel(text)
        lb.setStyleSheet("color:%s;font-family:'%s';font-size:9pt;"
                         "background:transparent;" % (theme.TEXT_SEC, theme.FONT))
        return lb

    @staticmethod
    def _input_qss():
        return ("QLineEdit,QComboBox{background:%s;color:%s;border:1px solid %s;"
                "padding:4px 8px;font-family:'%s';font-size:9pt;min-height:22px;}"
                "QLineEdit:focus,QComboBox:focus{border-color:%s;}"
                "QComboBox QAbstractItemView{background:%s;color:%s;"
                "selection-background-color:%s;border:1px solid %s;}"
                % (theme.BG_INPUT, theme.TEXT, theme.BORDER, theme.FONT,
                   theme.ACCENT, theme.BG_CARD, theme.TEXT, theme.ACCENT,
                   theme.BORDER))

    @staticmethod
    def _ghost_qss():
        return ("QPushButton{background:transparent;color:%s;border:1px solid %s;"
                "padding:3px 12px;font-family:'%s';font-size:9pt;}"
                "QPushButton:hover{background:%s;color:%s;border-color:%s;}"
                % (theme.TEXT, theme.BORDER, theme.FONT, theme.BG_CARD,
                   theme.TEXT, theme.BORDER_LIGHT))

    def _match_preset(self, base_url, model):
        for i, (_name, url, mdl) in enumerate(AI_PRESETS):
            if url and url.rstrip("/") == base_url.rstrip("/") and mdl == model:
                self.cb_preset.setCurrentIndex(i)
                return
        self.cb_preset.setCurrentIndex(len(AI_PRESETS) - 1)

    def _apply_preset(self, idx):
        _name, url, model = AI_PRESETS[idx]
        if url:
            self.ed_url.setText(url)
            self.ed_model.setText(model)

    def _on_clear_key(self):
        self._clear_key = True
        self.ed_key.clear()
        self.ed_key.setPlaceholderText("保存后将删除已保存的密钥")
        self.lb_tip.setText("将删除 Windows 凭据管理器中保存的 API Key。")

    def _save(self):
        base_url = self.ed_url.text().strip()
        model = self.ed_model.text().strip()
        if not base_url or not model:
            self.lb_error.setText("接口地址和模型名称不能为空。")
            self.lb_error.show()
            return
        ai = self.config.get("ai")
        if not isinstance(ai, dict):
            ai = {}
            self.config.set("ai", ai)
        ai["base_url"] = base_url
        ai["model"] = model
        ai["system_prompt"] = self.ed_system.text().strip()
        key = self.ed_key.text().strip()
        if key and base_url.lower().startswith("http://"):
            host = (urlparse(base_url).hostname or "").lower()
            if host not in ("localhost", "127.0.0.1", "::1"):
                self.lb_error.setText("远程服务地址请使用 https://，避免 API Key 明文传输。")
                self.lb_error.show()
                return
        if key:
            if not secret_store.set_api_key(key):
                self.lb_error.setText("写入 Windows 凭据管理器失败，请稍后重试。")
                self.lb_error.show()
                return
        elif self._clear_key:
            secret_store.delete_api_key()
        self.config.save()
        self.accept()

    def paintEvent(self, e):
        p = QPainter(self)
        theme.draw_panel(p, self.rect())

    def show_center(self, parent=None):
        self.adjustSize()
        scr = theme.screen_for(parent.frameGeometry().center()) \
            if parent is not None else None
        scr = scr or QApplication.primaryScreen()
        g = scr.availableGeometry()
        self.move(g.center().x() - self.width() // 2,
                  g.center().y() - self.height() // 2)
        self.show()
        self.raise_()
        self.activateWindow()


class AIChatWindow(theme.DragMixin, QWidget):
    # 后台生成完成且窗口未处于前台时发出，用于工具条上的动态提示
    answer_ready = pyqtSignal()
    """独立 AI 对话面板：多轮对话、流式输出、停止、清空、模型设置。"""

    def __init__(self, config, history=None):
        super().__init__()
        self.config = config
        self.messages = [dict(m) for m in (history or [])]
        self._worker = None
        self._run_id = 0
        self._running = False
        self._dirty = False
        self._attachments = []
        self._html_cache = {}
        self._flush_interval = 80

        self.setWindowTitle("AI 助手")
        self.setAcceptDrops(True)
        # 使用独立窗口（而非 Tool），这样会出现在任务栏，可正常最小化和恢复
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint |
                            Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("aiChat")
        self.setFixedSize(560, 620)

        v = QVBoxLayout(self)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(9)

        head = QHBoxLayout()
        head.setSpacing(8)
        bar = QWidget()
        bar.setFixedSize(3, 16)
        bar.setStyleSheet("background:%s;" % theme.ACCENT)
        head.addWidget(bar)
        title = QLabel("AI 助手")
        title.setStyleSheet("color:%s;font-family:'%s';font-size:11pt;"
                            "font-weight:600;background:transparent;"
                            % (theme.TEXT, theme.FONT))
        head.addWidget(title)
        self.lb_model = QLabel("")
        self.lb_model.setStyleSheet("color:%s;font-family:'%s';font-size:8.5pt;"
                                    "background:transparent;"
                                    % (theme.TEXT_SEC, theme.FONT))
        head.addWidget(self.lb_model)
        head.addStretch()
        self.btn_model = self._small_btn("模型设置", self.open_settings)
        head.addWidget(self.btn_model)
        self.btn_clear = self._small_btn("清空", self.clear_chat)
        head.addWidget(self.btn_clear)
        self.btn_min = QPushButton("—")
        self.btn_min.setFixedSize(26, 24)
        self.btn_min.setCursor(Qt.PointingHandCursor)
        self.btn_min.setToolTip("最小化到任务栏")
        self.btn_min.setStyleSheet(self._ghost_qss())
        self.btn_min.clicked.connect(self.showMinimized)
        head.addWidget(self.btn_min)
        close = QPushButton("✕")
        close.setFixedSize(26, 24)
        close.setCursor(Qt.PointingHandCursor)
        close.setToolTip("关闭窗口（保留当前会话）")
        close.setStyleSheet(self._ghost_qss())
        close.clicked.connect(self.hide)
        head.addWidget(close)
        v.addLayout(head)

        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(True)
        self.view.setStyleSheet(
            "QTextBrowser{background:%s;color:%s;border:1px solid %s;"
            "font-family:'%s';font-size:9.5pt;padding:10px;"
            "selection-background-color:%s;}"
            % (theme.BG_INPUT, theme.TEXT, theme.BORDER, theme.FONT, theme.ACCENT))
        v.addWidget(self.view, 1)

        # 附件栏：显示已读取的文件，可一键移除
        self.attach_row = QHBoxLayout()
        self.attach_row.setSpacing(6)
        self.lb_attach = QLabel("")
        self.lb_attach.setWordWrap(True)
        self.lb_attach.setStyleSheet(
            "color:%s;font-family:'%s';font-size:8.5pt;background:transparent;"
            % (theme.TEXT_SEC, theme.FONT))
        self.attach_row.addWidget(self.lb_attach, 1)
        self.btn_rm_attach = QPushButton("移除附件")
        self.btn_rm_attach.setFixedHeight(24)
        self.btn_rm_attach.setCursor(Qt.PointingHandCursor)
        self.btn_rm_attach.setStyleSheet(self._ghost_qss())
        self.btn_rm_attach.clicked.connect(self.clear_attachments)
        self.attach_row.addWidget(self.btn_rm_attach)
        v.addLayout(self.attach_row)
        self.lb_attach.hide()
        self.btn_rm_attach.hide()

        self.input = _ChatInput()
        self.input.setPlaceholderText("输入消息，Enter 发送，Shift+Enter 换行")
        self.input.setFixedHeight(74)
        self.input.setStyleSheet(
            "QPlainTextEdit{background:%s;color:%s;border:1px solid %s;"
            "font-family:'%s';font-size:9.5pt;padding:6px;}"
            "QPlainTextEdit:focus{border-color:%s;}"
            % (theme.BG_INPUT, theme.TEXT, theme.BORDER, theme.FONT, theme.ACCENT))
        self.input.submitted.connect(self.send_message)
        v.addWidget(self.input)

        foot = QHBoxLayout()
        foot.setSpacing(6)
        self.btn_attach = self._small_btn("上传文件", self.pick_files)
        self.btn_attach.setToolTip("选择要阅读的文件（文本 / 代码 / DOCX / XLSX / PPTX）")
        foot.addWidget(self.btn_attach)
        self.btn_web = QPushButton("联网")
        self.btn_web.setCheckable(True)
        self.btn_web.setFixedHeight(26)
        self.btn_web.setCursor(Qt.PointingHandCursor)
        self.btn_web.setToolTip("开启后先联网搜索再回答；搜索关键词会发送给 Bing")
        self.btn_web.setChecked(bool((self.config.get("ai") or {}).get("web_search", True)))
        self.btn_web.setStyleSheet(
            "QPushButton{background:transparent;color:%s;border:1px solid %s;"
            "padding:2px 10px;font-family:'%s';font-size:8.5pt;}"
            "QPushButton:hover{border-color:%s;}"
            "QPushButton:checked{background:%s;color:#fff;border-color:%s;}"
            % (theme.TEXT_SEC, theme.BORDER, theme.FONT, theme.BORDER_LIGHT,
               theme.ACCENT, theme.ACCENT))
        self.btn_web.clicked.connect(self._on_web_toggled)
        foot.addWidget(self.btn_web)
        self.lb_status = QLabel("")
        self.lb_status.setStyleSheet("color:%s;font-family:'%s';font-size:8.5pt;"
                                     "background:transparent;"
                                     % (theme.TEXT_SEC, theme.FONT))
        self.lb_status.setWordWrap(True)
        foot.addWidget(self.lb_status, 1)
        self.btn_action = QPushButton("发送")
        self.btn_action.setFixedHeight(30)
        self.btn_action.setMinimumWidth(78)
        self.btn_action.setCursor(Qt.PointingHandCursor)
        self.btn_action.setStyleSheet(self._primary_qss())
        self.btn_action.clicked.connect(self.on_action)
        foot.addWidget(self.btn_action)
        v.addLayout(foot)

        self._flush_timer = QTimer(self)
        self._flush_timer.setInterval(80)
        self._flush_timer.timeout.connect(self._flush)
        self.refresh_model_label()
        self._render()

    @staticmethod
    def _primary_qss():
        return ("QPushButton{background:%s;color:#fff;border:1px solid %s;"
                "padding:2px 18px;font-family:'%s';font-size:9.5pt;}"
                "QPushButton:hover{background:%s;border-color:%s;}"
                "QPushButton:disabled{background:%s;color:%s;border-color:%s;}"
                % (theme.ACCENT, theme.ACCENT, theme.FONT, theme.ACCENT_HOVER,
                   theme.ACCENT_HOVER, theme.BG_CARD, theme.TEXT_SEC, theme.BORDER))

    @staticmethod
    def _ghost_qss():
        return ("QPushButton{background:transparent;color:%s;border:1px solid %s;"
                "padding:2px 10px;font-family:'%s';font-size:8.5pt;}"
                "QPushButton:hover{background:%s;color:%s;border-color:%s;}"
                % (theme.TEXT, theme.BORDER, theme.FONT, theme.BG_CARD,
                   theme.TEXT, theme.BORDER_LIGHT))

    def _small_btn(self, text, slot):
        b = QPushButton(text)
        b.setFixedHeight(26)
        b.setCursor(Qt.PointingHandCursor)
        b.setStyleSheet(self._ghost_qss())
        b.clicked.connect(slot)
        return b

    def refresh_model_label(self):
        ai = self.config.get("ai") or {}
        model = str(ai.get("model") or "未配置").strip()
        self.lb_model.setText("· " + model)

    def open_settings(self):
        dlg = AISettingsDialog(self.config, self)
        dlg.show_center(self)
        dlg.exec_()
        self.refresh_model_label()

    def _on_web_toggled(self, checked):
        ai = self.config.get("ai")
        if not isinstance(ai, dict):
            ai = {}
            self.config.set("ai", ai)
        ai["web_search"] = bool(checked)
        self.config.save()

    def pick_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self, "选择要阅读的文件", "",
            "支持的文件 (*.txt *.md *.markdown *.json *.csv *.tsv *.log *.py "
            "*.js *.ts *.html *.htm *.xml *.yaml *.yml *.ini *.cfg *.conf "
            "*.bat *.cmd *.ps1 *.sql *.css *.docx *.xlsx *.pptx);;所有文件 (*.*)")
        if paths:
            self.add_attachments(paths)

    def add_attachments(self, paths):
        if self._running:
            self.lb_status.setText("正在生成，请先停止后再添加文件")
            return
        errors = []
        added = 0
        for path in paths:
            if len(self._attachments) >= 5:
                errors.append("一次最多附加 5 个文件")
                break
            full = os.path.abspath(path)
            if any(a["path"] == full for a in self._attachments):
                continue
            try:
                info = doc_reader.extract_text(full, max_chars=15000)
            except doc_reader.DocError as e:
                errors.append("%s：%s" % (os.path.basename(full), e))
                continue
            except Exception as e:
                errors.append("%s：读取失败（%s）" % (os.path.basename(full), e))
                continue
            total_chars = sum(len(a["text"]) for a in self._attachments)
            remain = 36000 - total_chars
            if remain <= 0:
                errors.append("附件总内容已达上限，未添加 %s" % os.path.basename(full))
                break
            text = info["text"]
            truncated = info["truncated"]
            if len(text) > remain:
                text = text[:remain] + "\n…（附件总长度限制，已截断）"
                truncated = True
            self._attachments.append({
                "path": full,
                "name": os.path.basename(full),
                "text": text,
                "chars": info["chars"],
                "truncated": truncated,
            })
            added += 1
        self._update_attach_bar()
        if errors:
            self.lb_status.setText("；".join(errors)[:200])
        elif added:
            self.lb_status.setText("文件内容已读取，发送消息时一并交给模型")

    def clear_attachments(self):
        self._attachments.clear()
        self._update_attach_bar()

    def _update_attach_bar(self):
        if self._attachments:
            names = "、".join(
                "%s（%d字%s）" % (a["name"], a["chars"],
                                 "，已截断" if a["truncated"] else "")
                for a in self._attachments)
            self.lb_attach.setText("已附加：" + names)
            self.lb_attach.setToolTip("\n".join(a["path"] for a in self._attachments))
            self.lb_attach.show()
            self.btn_rm_attach.show()
        else:
            self.lb_attach.hide()
            self.btn_rm_attach.hide()

    def dragEnterEvent(self, e):
        md = e.mimeData()
        if md.hasUrls() and any(u.isLocalFile() for u in md.urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        paths = [u.toLocalFile() for u in e.mimeData().urls() if u.isLocalFile()]
        if paths:
            self.add_attachments(paths)
            e.acceptProposedAction()

    def on_action(self):
        if self._running:
            self.stop_generation()
        else:
            self.send_message()

    def send_message(self):
        if self._running:
            return
        text = self.input.toPlainText().strip()
        if not text and not self._attachments:
            return
        ai = self.config.get("ai") or {}
        base_url = str(ai.get("base_url") or "").strip()
        model = str(ai.get("model") or "").strip()
        if not base_url or not model:
            self.lb_status.setText("请先点击「模型设置」配置接口地址与模型名称")
            return

        key = secret_store.get_api_key()
        api_content = text
        display = text
        if self._attachments:
            att_blocks = []
            att_labels = []
            for att in self._attachments:
                att_blocks.append("=== 文件：%s ===\n%s\n=== 文件结束 ==="
                                  % (att["name"], att["text"]))
                att_labels.append("[附件：%s，%d 字%s]"
                                  % (att["name"], att["chars"],
                                     "，已截断" if att["truncated"] else ""))
            if not api_content.strip():
                api_content = "请阅读以下文件并回答或概括主要内容。"
            api_content += "\n\n以下是用户上传的文件内容：\n" + "\n\n".join(att_blocks)
            display = ((text + "\n\n") if text else "") + "\n".join(att_labels)
            self._attachments.clear()
            self._update_attach_bar()

        web_enabled = bool(self.btn_web.isChecked())
        self.messages.append({
            "role": "user",
            "content": api_content,
            "display": display,
        })
        self.messages.append({"role": "assistant", "content": ""})
        self.input.clear()
        self._dirty = True
        self._flush_interval = 80
        self._render(stuck=True)

        self._run_id += 1
        rid = self._run_id
        self._running = True
        self.input.setEnabled(False)
        self.btn_attach.setEnabled(False)
        self.btn_action.setText("停止")
        self.btn_action.setEnabled(True)
        if web_enabled and text:
            self.lb_status.setText("正在联网搜索…")
        else:
            self.lb_status.setText("正在思考…")

        history = [dict(m) for m in self.messages[:-1]]
        worker = _ChatWorker(
            base_url, key, model, history,
            system_prompt=str(ai.get("system_prompt") or ""),
            temperature=ai.get("temperature", 0.7),
            max_tokens=ai.get("max_tokens", 0),
            web_enabled=web_enabled,
            query=text)
        self._worker = worker
        worker.delta.connect(lambda chunk, r=rid: self._on_delta(r, chunk))
        worker.status.connect(lambda msg, r=rid: self._on_status(r, msg))
        worker.ok.connect(lambda r=rid: self._finish(r))
        worker.fail.connect(lambda msg, r=rid: self._finish(r, msg))
        worker.cancelled.connect(lambda r=rid: self._finish(r, "", cancelled=True))
        worker.finished.connect(lambda w=worker: self._on_worker_finished(w))
        worker.start()

    def _on_status(self, run_id, text):
        if run_id == self._run_id and self._running:
            self.lb_status.setText(text)

    def stop_generation(self):
        if self._worker is not None:
            self._worker.cancel()
        self.btn_action.setEnabled(False)
        self.btn_action.setText("停止中…")
        self.lb_status.setText("正在停止生成…")

    def _on_worker_finished(self, worker):
        if self._worker is worker:
            self._worker = None
        try:
            worker.deleteLater()
        except Exception:
            pass

    def _on_delta(self, run_id, chunk):
        if run_id != self._run_id or not self.messages:
            return
        if self.messages[-1]["role"] != "assistant":
            return
        if not isinstance(chunk, str):
            chunk = str(chunk)
        self.messages[-1]["content"] += chunk
        self._dirty = True
        if not self._flush_timer.isActive():
            self._flush_timer.start(self._flush_interval)

    def _flush(self):
        if self._dirty:
            self._dirty = False
            t0 = time.monotonic()
            self._render()
            cost = time.monotonic() - t0
            # 长回答时动态降低刷新频率，避免完整重排阻塞界面
            self._flush_interval = int(max(80, min(600, cost * 1000 * 3)))

    def _finish(self, run_id, err="", cancelled=False):
        if run_id != self._run_id:
            return
        self._flush_timer.stop()
        self._running = False
        self._worker = None if self._worker is None else self._worker
        last = self.messages[-1] if self.messages and \
            self.messages[-1].get("role") == "assistant" else None
        if err:
            self.lb_status.setText(err)
            msg = "请求失败：%s" % err
            if last is not None:
                content = (last.get("content") or "").strip()
                last["content"] = (content + "\n\n> 生成中断：%s" % err) \
                    if content else msg
            else:
                self.messages.append({"role": "assistant", "content": msg})
        elif cancelled:
            self.lb_status.setText("已停止生成")
            if last is not None and not (last.get("content") or "").strip():
                last["content"] = "（已停止生成）"
        else:
            self.lb_status.setText("生成完成")
            has_text = bool(last and (last.get("content") or "").strip())
            if has_text and (not self.isVisible() or self.isMinimized() or
                             not self.isActiveWindow()):
                self.answer_ready.emit()
            elif not has_text and last is not None:
                self.lb_status.setText("模型未返回文本内容")
                last["content"] = ("（模型未返回文本内容，可能是输出被长度限制、"
                                   "思考内容为空或接口不支持流式返回）")
        self._render(stuck=True)
        self.input.setEnabled(True)
        self.btn_attach.setEnabled(True)
        self.btn_action.setText("发送")
        self.btn_action.setEnabled(True)
        self.input.setFocus()

    def clear_chat(self):
        if self._running:
            self.lb_status.setText("正在生成，请先点击「停止」后再清空")
            return
        self.messages.clear()
        self._html_cache.clear()
        self._attachments.clear()
        self._update_attach_bar()
        self.lb_status.setText("")
        self._render()

    def get_messages(self):
        return [dict(m) for m in self.messages]

    def shutdown(self):
        self._run_id += 1
        self._flush_timer.stop()
        w = self._worker
        if w is not None and w.isRunning():
            w.cancel()
            if not w.wait(2500):
                try:
                    w.terminate()
                    w.wait(1000)
                except Exception:
                    pass
        self._worker = None

    def _scroll_to_bottom(self):
        """setHtml 后滚动条范围可能尚未完成排版，延后多次滚动确保停在最新回答。"""
        def go():
            try:
                sb = self.view.verticalScrollBar()
                self.view.moveCursor(QTextCursor.End)
                sb.setValue(sb.maximum())
            except Exception:
                pass
        go()
        QTimer.singleShot(0, go)
        QTimer.singleShot(80, go)

    def _render(self, stuck=False):
        if self.messages:
            blocks = []
            for msg in self.messages:
                role = msg.get("role")
                content = msg.get("display")
                if content is None:
                    content = msg.get("content") or ""
                who = "你" if role == "user" else "助手"
                accent = theme.ACCENT if role == "user" else theme.TEXT_SEC
                if role == "assistant" and not content:
                    content = "…"
                key = id(msg)
                cached = self._html_cache.get(key)
                if cached is not None and cached[0] == content:
                    body_html = cached[1]
                else:
                    body_html = markdown_to_html(content)
                    self._html_cache[key] = (content, body_html)
                blocks.append(
                    '<div style="margin:2px 0 7px 0;">'
                    '<span style="color:%s;font-weight:600;">%s</span></div>%s'
                    % (accent, who, body_html))
            body = '<div style="margin:10px 0 4px 0;border-top:1px solid %s;">' \
                   '</div>' % theme.BORDER
            content_html = body.join(blocks)
            scroll = self.view.verticalScrollBar()
            old = scroll.value()
            at_bottom = stuck or self._running or old >= scroll.maximum() - 24
            self.view.setHtml(
                "<html><body style=\"color:%s;font-family:'%s';"
                "font-size:9.5pt;\">%s</body></html>"
                % (theme.TEXT, theme.FONT, content_html))
            if at_bottom:
                self._scroll_to_bottom()
        else:
            self.view.setHtml(
                "<html><body style=\"color:%s;font-family:'%s';font-size:9.5pt;\">"
                "<p style='color:%s;'>你好，我是桌面管家内置的 AI 助手。</p>"
                "<p style='color:%s;'>点击右上角「模型设置」填写接口地址、"
                "模型名称和 API Key 后即可开始对话。支持 DeepSeek、OpenAI、"
                "通义千问、阿里云 Token Plan、智谱以及本地 Ollama 等 OpenAI 兼容服务。</p>"
                "<p style='color:%s;'>输入框下方可开启「联网」查询最新信息，或点击"
                "「上传文件」/拖拽文件到窗口，让我阅读文本、代码、Word(.docx)、"
                "Excel(.xlsx) 和 PPT(.pptx) 内容。</p>"
                "<p style='color:%s;font-size:8.5pt;'>提示：对话与上传的文件内容仅在"
                "你与所配置的模型服务之间传输；开启联网时搜索关键词会发送给 Bing，"
                "不会上传到桌面管家的任何服务器。</p>"
                "</body></html>"
                % (theme.TEXT, theme.FONT, theme.TEXT, theme.TEXT,
                   theme.TEXT, theme.TEXT_SEC))

    def paintEvent(self, e):
        p = QPainter(self)
        theme.draw_panel(p, self.rect())
