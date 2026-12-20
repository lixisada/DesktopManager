# -*- coding: utf-8 -*-
"""桌面管家 · 邮箱窗口（IMAP 收信 / SMTP 发信，Foxmail 风格简版）。"""
import html as html_lib
import os
import re

from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtGui import QPainter, QDesktopServices
from PyQt5.QtWidgets import (QApplication, QWidget, QDialog, QLabel, QPushButton,
                             QVBoxLayout, QHBoxLayout, QFormLayout, QComboBox,
                             QLineEdit, QPlainTextEdit, QTextBrowser, QListWidget,
                             QListWidgetItem, QTreeWidget, QTreeWidgetItem,
                             QSplitter, QFileDialog, QMessageBox, QCheckBox,
                             QStackedWidget, QScrollArea, QFrame)

from utils import mail_client, theme


class _Worker(QThread):
    ok = pyqtSignal(object)
    fail = pyqtSignal(str)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            self.ok.emit(self.fn(*self.args, **self.kwargs))
        except mail_client.MailError as e:
            self.fail.emit(str(e))
        except Exception as e:
            self.fail.emit("操作失败：%s" % e)


def _ghost_qss():
    return ("QPushButton{background:transparent;color:%s;border:1px solid %s;"
            "padding:2px 10px;font-family:'%s';font-size:8.5pt;}"
            "QPushButton:hover{background:%s;color:%s;border-color:%s;}"
            "QPushButton:disabled{color:%s;border-color:%s;}"
            % (theme.TEXT, theme.BORDER, theme.FONT, theme.BG_CARD,
               theme.TEXT, theme.BORDER_LIGHT, theme.TEXT_DISABLED, theme.BORDER))


def _primary_qss():
    return ("QPushButton{background:%s;color:#fff;border:1px solid %s;"
            "padding:2px 16px;font-family:'%s';font-size:9pt;}"
            "QPushButton:hover{background:%s;border-color:%s;}"
            "QPushButton:disabled{background:%s;color:%s;border-color:%s;}"
            % (theme.ACCENT, theme.ACCENT, theme.FONT, theme.ACCENT_HOVER,
               theme.ACCENT_HOVER, theme.BG_CARD, theme.TEXT_SEC, theme.BORDER))


def _input_qss():
    return ("QLineEdit,QComboBox{background:%s;color:%s;border:1px solid %s;"
            "padding:4px 7px;font-family:'%s';font-size:9pt;}"
            "QLineEdit:focus,QComboBox:focus{border-color:%s;}"
            "QComboBox QAbstractItemView{background:%s;color:%s;"
            "border:1px solid %s;selection-background-color:%s;}"
            % (theme.BG_INPUT, theme.TEXT, theme.BORDER, theme.FONT,
               theme.ACCENT, theme.BG_PANEL, theme.TEXT, theme.BORDER,
               theme.ACCENT))


def _fmt_size(n):
    try:
        n = int(n or 0)
    except Exception:
        n = 0
    if n < 1024:
        return "%d B" % n
    if n < 1024 * 1024:
        return "%.1f KB" % (n / 1024.0)
    return "%.1f MB" % (n / 1024.0 / 1024.0)


def sanitize_email_html(text):
    text = re.sub(r"(?is)<(script|style|iframe|object|embed)[^>]*>.*?</\1\s*>", "", text)
    text = re.sub(r"(?is)<(script|style|iframe|object|embed)[^>]*/?>", "", text)
    text = re.sub(r"(?i)\son\w+\s*=\s*(\"[^\"]*\"|'[^']*'|[^\s>]+)", "", text)
    text = re.sub(r"(?i)javascript\s*:", "", text)
    return text


def build_preview_html(msg):
    subject = html_lib.escape(msg.get("subject") or "(无主题)")
    from_ = html_lib.escape(msg.get("from") or "")
    to_ = html_lib.escape(msg.get("to") or "")
    cc_ = html_lib.escape(msg.get("cc") or "")
    date_ = html_lib.escape(msg.get("date") or "")
    meta = ("<div style='font-family:%s;font-size:9pt;color:%s;"
            "border-bottom:1px solid %s;padding-bottom:8px;margin-bottom:10px;'>"
            "<div style='font-size:12pt;font-weight:600;color:%s;'>%s</div>"
            "<div>发件人：%s</div><div>收件人：%s</div>%s<div>时间：%s</div></div>"
            % (theme.FONT, theme.TEXT_SEC, theme.BORDER, theme.TEXT, subject,
               from_, to_, ("<div>抄送：%s</div>" % cc_) if cc_ else "", date_))
    body_html = msg.get("body_html") or ""
    if body_html.strip():
        body_html = sanitize_email_html(body_html)
    else:
        body_html = ("<pre style='white-space:pre-wrap;font-family:%s;"
                     "font-size:9.5pt;color:%s;'>%s</pre>"
                     % (theme.FONT, theme.TEXT, html_lib.escape(msg.get("body_text") or "")))
    return ("<html><body style='background:%s;color:%s;font-family:%s;"
            "font-size:9.5pt;'>%s%s</body></html>"
            % (theme.BG_INPUT, theme.TEXT, theme.FONT, meta, body_html))


def _strip_html_quick(text):
    text = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", "", text or "")
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    return re.sub(r"\s+", " ", html_lib.unescape(text)).strip()


# ==================================================================== 账户设置
class MailAccountDialog(theme.DragMixin, QDialog):
    resizable = False

    def __init__(self, config, account=None, parent=None, target_width=0):
        super().__init__(parent)
        self.config = config
        self.account = dict(account) if account else None
        self.result_account = None
        self.deleted = False
        self._test_worker = None

        self.setWindowTitle("邮箱账户设置")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog |
                            Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        # 跟随父窗口所在屏幕，并把宽高限制在该屏幕可用区域内
        scr = None
        if parent is not None:
            try:
                scr = QApplication.screenAt(
                    parent.mapToGlobal(parent.rect().center()))
            except Exception:
                scr = None
        scr = scr or QApplication.primaryScreen()
        self._avail = scr.availableGeometry()
        # 宽度优先跟随桌面管家顶部工具条，其次限制在当前屏幕可用区域内
        try:
            desired = int(target_width or 0)
        except Exception:
            desired = 0
        if desired <= 0:
            desired = 560
        usable = max(280, self._avail.width() - 32)
        dlg_w = max(min(360, usable), min(desired, usable))
        self.setFixedWidth(dlg_w)
        self.setMaximumHeight(max(320, self._avail.height() - 24))

        v = QVBoxLayout(self)
        v.setContentsMargins(16, 12, 16, 12)
        v.setSpacing(7)

        head = QHBoxLayout()
        bar = QWidget()
        bar.setFixedSize(3, 16)
        bar.setStyleSheet("background:%s;" % theme.ACCENT)
        head.addWidget(bar)
        title = QLabel("邮箱账户设置")
        title.setStyleSheet("color:%s;font-family:'%s';font-size:11pt;"
                            "font-weight:600;background:transparent;"
                            % (theme.TEXT, theme.FONT))
        head.addWidget(title)
        head.addStretch()
        close = QPushButton("✕")
        close.setFixedSize(26, 24)
        close.setCursor(Qt.PointingHandCursor)
        close.setStyleSheet(_ghost_qss())
        close.clicked.connect(self.reject)
        head.addWidget(close)
        v.addLayout(head)

        form = QFormLayout()
        form.setSpacing(8)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.ed_name = QLineEdit()
        self.ed_name.setPlaceholderText("显示名称（可选）")
        self.ed_email = QLineEdit()
        self.ed_email.setPlaceholderText("name@example.com")
        self.cb_preset = QComboBox()
        for p in mail_client.PRESETS:
            self.cb_preset.addItem(p["name"])
        self.lb_hint = QLabel("")
        self.lb_hint.setWordWrap(True)
        self.lb_hint.setStyleSheet("color:%s;font-family:'%s';font-size:8pt;"
                                   "background:transparent;" % (theme.TEXT_SEC, theme.FONT))

        imap_row = QHBoxLayout()
        self.ed_imap_host = QLineEdit()
        self.ed_imap_host.setPlaceholderText("imap.example.com")
        self.ed_imap_port = QLineEdit()
        self.ed_imap_port.setFixedWidth(66)
        self.chk_imap_ssl = QCheckBox("SSL/TLS")
        imap_row.addWidget(self.ed_imap_host, 1)
        imap_row.addWidget(self.ed_imap_port)
        imap_row.addWidget(self.chk_imap_ssl)

        smtp_row = QHBoxLayout()
        self.ed_smtp_host = QLineEdit()
        self.ed_smtp_host.setPlaceholderText("smtp.example.com")
        self.ed_smtp_port = QLineEdit()
        self.ed_smtp_port.setFixedWidth(66)
        self.cb_enc = QComboBox()
        self.cb_enc.addItems(["SSL/TLS", "STARTTLS", "无加密"])
        smtp_row.addWidget(self.ed_smtp_host, 1)
        smtp_row.addWidget(self.ed_smtp_port)
        smtp_row.addWidget(self.cb_enc)

        self.ed_pwd = QLineEdit()
        self.ed_pwd.setEchoMode(QLineEdit.Password)
        self.ed_pwd.setPlaceholderText("邮箱授权码 / 应用专用密码（不是登录密码）")

        form.addRow("显示名称", self.ed_name)
        form.addRow("邮箱地址", self.ed_email)
        form.addRow("服务商", self.cb_preset)
        form.addRow("", self.lb_hint)
        form.addRow("IMAP 服务器", imap_row)
        form.addRow("SMTP 服务器", smtp_row)
        form.addRow("授权码", self.ed_pwd)

        self.lb_status = QLabel("")
        self.lb_status.setWordWrap(True)
        self.lb_status.setStyleSheet("color:%s;font-family:'%s';font-size:8.5pt;"
                                     "background:transparent;" % (theme.TEXT_SEC, theme.FONT))

        # 表单放入滚动区：副屏分辨率较小时可滚动，不会超出屏幕
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.scroll.setStyleSheet(
            "QScrollArea{background:transparent;border:none;}"
            "QScrollArea > QWidget > QWidget{background:transparent;}"
            "QScrollBar:vertical{background:%s;width:8px;}"
            "QScrollBar::handle:vertical{background:%s;min-height:24px;}"
            "QScrollBar::add-line,QScrollBar::sub-line{height:0;}"
            % (theme.BG_PANEL, theme.BORDER))
        host = QWidget()
        host.setStyleSheet("background:transparent;")
        hv = QVBoxLayout(host)
        hv.setContentsMargins(0, 0, 4, 0)
        hv.setSpacing(6)
        hv.addLayout(form)
        hv.addWidget(self.lb_status)
        hv.addStretch()
        self.scroll.setWidget(host)
        v.addWidget(self.scroll)

        btns = QHBoxLayout()
        self.btn_test = QPushButton("测试连接")
        self.btn_test.setFixedHeight(28)
        self.btn_test.setCursor(Qt.PointingHandCursor)
        self.btn_test.setStyleSheet(_ghost_qss())
        self.btn_test.clicked.connect(self.test_connection)
        btns.addWidget(self.btn_test)
        if self.account:
            self.btn_del = QPushButton("删除账号")
            self.btn_del.setFixedHeight(28)
            self.btn_del.setCursor(Qt.PointingHandCursor)
            self.btn_del.setStyleSheet(_ghost_qss())
            self.btn_del.clicked.connect(self.delete_account)
            btns.addWidget(self.btn_del)
        btns.addStretch()
        cancel = QPushButton("取消")
        cancel.setFixedHeight(28)
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.setStyleSheet(_ghost_qss())
        cancel.clicked.connect(self.reject)
        btns.addWidget(cancel)
        self.btn_save = QPushButton("保存")
        self.btn_save.setFixedHeight(28)
        self.btn_save.setCursor(Qt.PointingHandCursor)
        self.btn_save.setStyleSheet(_primary_qss())
        self.btn_save.clicked.connect(self.save_account)
        btns.addWidget(self.btn_save)
        v.addLayout(btns)

        self.cb_preset.currentIndexChanged.connect(self._preset_changed)
        self._fill_from_account()
        # 依据内容与可用屏幕高度决定滚动区高度，并让整个窗口在屏幕内居中
        host.adjustSize()
        want_scroll = max(host.sizeHint().height(), host.minimumSizeHint().height()) + 4
        max_scroll = max(200, self._avail.height() - 170)
        self.scroll.setFixedHeight(min(want_scroll, max_scroll))
        self.adjustSize()
        g = self._avail
        x = max(g.left() + 8, min(g.center().x() - self.width() // 2,
                                   g.right() - self.width() - 8))
        y = max(g.top() + 8, min(g.center().y() - self.height() // 2,
                                  g.bottom() - self.height() - 8))
        self.move(x, y)

    def paintEvent(self, e):
        p = QPainter(self)
        theme.draw_panel(p, self.rect())

    def _preset_changed(self):
        preset = mail_client.preset_by_name(self.cb_preset.currentText())
        self.ed_imap_host.setText(preset["imap_host"])
        self.ed_imap_port.setText(str(preset["imap_port"]))
        self.chk_imap_ssl.setChecked(bool(preset["imap_ssl"]))
        self.ed_smtp_host.setText(preset["smtp_host"])
        self.ed_smtp_port.setText(str(preset["smtp_port"]))
        enc = preset.get("smtp_enc", "ssl")
        self.cb_enc.setCurrentIndex({"ssl": 0, "starttls": 1}.get(enc, 2))
        self.lb_hint.setText(preset.get("hint", ""))

    def _fill_from_account(self):
        acc = self.account
        self.cb_preset.blockSignals(True)
        if acc:
            idx = self.cb_preset.findText(acc.get("preset") or "自定义")
            self.cb_preset.setCurrentIndex(idx if idx >= 0 else self.cb_preset.count() - 1)
            self.cb_preset.blockSignals(False)
            self.ed_name.setText(acc.get("display_name") or "")
            self.ed_email.setText(acc.get("email") or "")
            self.ed_imap_host.setText(acc.get("imap_host") or "")
            self.ed_imap_port.setText(str(acc.get("imap_port") or 993))
            self.chk_imap_ssl.setChecked(bool(acc.get("imap_ssl", True)))
            self.ed_smtp_host.setText(acc.get("smtp_host") or "")
            self.ed_smtp_port.setText(str(acc.get("smtp_port") or 465))
            self.cb_enc.setCurrentIndex({"ssl": 0, "starttls": 1}.get(
                acc.get("smtp_enc", "ssl"), 0))
            preset = mail_client.preset_by_name(acc.get("preset") or "自定义")
            self.lb_hint.setText(preset.get("hint", ""))
            saved = bool(mail_client.get_account_password(acc.get("id") or ""))
            self.ed_pwd.setPlaceholderText(
                "已保存（留空表示不修改授权码）" if saved
                else "请输入邮箱授权码 / 应用专用密码")
        else:
            self.cb_preset.blockSignals(False)
            self._preset_changed()

    def _collect(self):
        email_addr = self.ed_email.text().strip()
        if not email_addr or "@" not in email_addr:
            return None, "请填写正确的邮箱地址"
        preset = self.cb_preset.currentText()
        imap_host = self.ed_imap_host.text().strip()
        smtp_host = self.ed_smtp_host.text().strip()
        if not imap_host or not smtp_host:
            return None, "请填写 IMAP 和 SMTP 服务器地址"
        try:
            imap_port = int(self.ed_imap_port.text().strip() or "993")
            smtp_port = int(self.ed_smtp_port.text().strip() or "465")
        except ValueError:
            return None, "端口必须是数字"
        display = self.ed_name.text().strip()
        acc = dict(self.account or {})
        acc.update({
            "id": acc.get("id") or mail_client.new_account_id(),
            "preset": preset,
            "name": display or email_addr,
            "display_name": display,
            "email": email_addr,
            "username": email_addr,
            "imap_host": imap_host,
            "imap_port": imap_port,
            "imap_ssl": bool(self.chk_imap_ssl.isChecked()),
            "smtp_host": smtp_host,
            "smtp_port": smtp_port,
            "smtp_enc": ["ssl", "starttls", "none"][self.cb_enc.currentIndex()],
        })
        pwd = self.ed_pwd.text()
        if not pwd and self.account:
            pwd = mail_client.get_account_password(self.account.get("id", "")) or ""
        if not pwd:
            return None, "请填写邮箱授权码 / 应用专用密码"
        return (acc, pwd), None

    def test_connection(self):
        if self._test_worker and self._test_worker.isRunning():
            return
        collected, err = self._collect()
        if err:
            self.lb_status.setStyleSheet("color:#d9534f;font-family:'%s';font-size:8.5pt;"
                                         "background:transparent;" % theme.FONT)
            self.lb_status.setText(err)
            return
        acc, pwd = collected
        self.btn_test.setEnabled(False)
        self.btn_save.setEnabled(False)
        self.lb_status.setStyleSheet("color:%s;font-family:'%s';font-size:8.5pt;"
                                     "background:transparent;" % (theme.TEXT_SEC, theme.FONT))
        self.lb_status.setText("正在测试 IMAP / SMTP 连接…")
        w = _Worker(mail_client.test_account, acc, pwd)
        self._test_worker = w

        def done(msg):
            self.btn_test.setEnabled(True)
            self.btn_save.setEnabled(True)
            self.lb_status.setStyleSheet("color:#2e9e5b;font-family:'%s';font-size:8.5pt;"
                                         "background:transparent;" % theme.FONT)
            self.lb_status.setText(msg)

        def fail(msg):
            self.btn_test.setEnabled(True)
            self.btn_save.setEnabled(True)
            self.lb_status.setStyleSheet("color:#d9534f;font-family:'%s';font-size:8.5pt;"
                                         "background:transparent;" % theme.FONT)
            self.lb_status.setText(msg)

        w.ok.connect(done)
        w.fail.connect(fail)
        w.finished.connect(w.deleteLater)
        w.start()

    def save_account(self):
        collected, err = self._collect()
        if err:
            self.lb_status.setStyleSheet("color:#d9534f;font-family:'%s';font-size:8.5pt;"
                                         "background:transparent;" % theme.FONT)
            self.lb_status.setText(err)
            return
        acc, pwd = collected
        if not mail_client.set_account_password(acc["id"], pwd):
            self.lb_status.setStyleSheet("color:#d9534f;font-family:'%s';font-size:8.5pt;"
                                         "background:transparent;" % theme.FONT)
            self.lb_status.setText("授权码保存失败，请检查系统凭据管理器或权限后重试")
            return
        mail = self.config.get("mail")
        if not isinstance(mail, dict):
            mail = {}
            self.config.set("mail", mail)
        accounts = [dict(a) for a in (mail.get("accounts") or [])]
        replaced = False
        for i, a in enumerate(accounts):
            if a.get("id") == acc["id"]:
                accounts[i] = acc
                replaced = True
                break
        if not replaced:
            accounts.append(acc)
        mail["accounts"] = accounts
        mail["active_id"] = acc["id"]
        self.config.save()
        self.result_account = acc
        self.accept()

    def delete_account(self):
        if not self.account:
            return
        ans = QMessageBox.question(
            self, "删除邮箱", "确定删除账号 %s 吗？\n本地保存的授权码也会一并删除。"
            % (self.account.get("email") or ""),
            QMessageBox.Yes | QMessageBox.No, QMessageBox.No)
        if ans != QMessageBox.Yes:
            return
        acc_id = self.account.get("id")
        mail_client.delete_account_password(acc_id)
        mail = self.config.get("mail") or {}
        accounts = [a for a in (mail.get("accounts") or []) if a.get("id") != acc_id]
        mail["accounts"] = accounts
        if mail.get("active_id") == acc_id:
            mail["active_id"] = accounts[0]["id"] if accounts else ""
        self.config.set("mail", mail)
        self.config.save()
        self.deleted = True
        self.result_account = None
        self.accept()


# ==================================================================== 写邮件
class MailComposeDialog(theme.DragMixin, QDialog):
    resizable = False

    def __init__(self, account, password, to_text="", cc_text="", subject="",
                 body="", attachments=None, parent=None):
        super().__init__(parent)
        self.account = account
        self.password = password
        self._attachments = []
        for att in attachments or []:
            data = att.get("data") or att.get("content") or b""
            if isinstance(data, str):
                data = data.encode("utf-8")
            self._attachments.append({
                "filename": att.get("filename") or "attachment.bin",
                "data": data,
            })
        self._worker = None
        self.sent_ok = False

        self.setWindowTitle("写邮件")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog |
                            Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.resize(640, 560)

        v = QVBoxLayout(self)
        v.setContentsMargins(18, 16, 18, 16)
        v.setSpacing(9)

        head = QHBoxLayout()
        bar = QWidget()
        bar.setFixedSize(3, 16)
        bar.setStyleSheet("background:%s;" % theme.ACCENT)
        head.addWidget(bar)
        title = QLabel("写邮件")
        title.setStyleSheet("color:%s;font-family:'%s';font-size:11pt;"
                            "font-weight:600;background:transparent;"
                            % (theme.TEXT, theme.FONT))
        head.addWidget(title)
        head.addStretch()
        close = QPushButton("✕")
        close.setFixedSize(26, 24)
        close.setCursor(Qt.PointingHandCursor)
        close.setStyleSheet(_ghost_qss())
        close.clicked.connect(self.reject)
        head.addWidget(close)
        v.addLayout(head)

        form = QFormLayout()
        form.setSpacing(7)
        self.ed_to = QLineEdit(to_text)
        self.ed_to.setPlaceholderText("多个收件人用逗号或分号分隔")
        self.ed_cc = QLineEdit(cc_text)
        self.ed_subject = QLineEdit(subject)
        form.addRow("收件人", self.ed_to)
        form.addRow("抄送", self.ed_cc)
        form.addRow("主题", self.ed_subject)
        self.ed_to.setStyleSheet(_input_qss())
        self.ed_cc.setStyleSheet(_input_qss())
        self.ed_subject.setStyleSheet(_input_qss())
        v.addLayout(form)

        self.ed_body = QPlainTextEdit(body or "")
        self.ed_body.setStyleSheet(
            "QPlainTextEdit{background:%s;color:%s;border:1px solid %s;"
            "font-family:'%s';font-size:9.5pt;padding:7px;}"
            "QPlainTextEdit:focus{border-color:%s;}"
            % (theme.BG_INPUT, theme.TEXT, theme.BORDER, theme.FONT, theme.ACCENT))
        v.addWidget(self.ed_body, 1)

        att_row = QHBoxLayout()
        self.lb_att = QLabel("")
        self.lb_att.setStyleSheet("color:%s;font-family:'%s';font-size:8.5pt;"
                                  "background:transparent;" % (theme.TEXT_SEC, theme.FONT))
        self.lb_att.setWordWrap(True)
        att_row.addWidget(self.lb_att, 1)
        btn_add = QPushButton("添加附件")
        btn_add.setFixedHeight(26)
        btn_add.setCursor(Qt.PointingHandCursor)
        btn_add.setStyleSheet(_ghost_qss())
        btn_add.clicked.connect(self.add_attachments)
        att_row.addWidget(btn_add)
        btn_clr = QPushButton("清空附件")
        btn_clr.setFixedHeight(26)
        btn_clr.setCursor(Qt.PointingHandCursor)
        btn_clr.setStyleSheet(_ghost_qss())
        btn_clr.clicked.connect(self.clear_attachments)
        att_row.addWidget(btn_clr)
        v.addLayout(att_row)

        foot = QHBoxLayout()
        self.lb_status = QLabel("")
        self.lb_status.setWordWrap(True)
        self.lb_status.setStyleSheet("color:%s;font-family:'%s';font-size:8.5pt;"
                                     "background:transparent;" % (theme.TEXT_SEC, theme.FONT))
        foot.addWidget(self.lb_status, 1)
        cancel = QPushButton("取消")
        cancel.setFixedHeight(28)
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.setStyleSheet(_ghost_qss())
        cancel.clicked.connect(self.reject)
        foot.addWidget(cancel)
        self.btn_send = QPushButton("发送")
        self.btn_send.setFixedHeight(28)
        self.btn_send.setMinimumWidth(80)
        self.btn_send.setCursor(Qt.PointingHandCursor)
        self.btn_send.setStyleSheet(_primary_qss())
        self.btn_send.clicked.connect(self.send)
        foot.addWidget(self.btn_send)
        v.addLayout(foot)
        self._update_att_label()

    def paintEvent(self, e):
        p = QPainter(self)
        theme.draw_panel(p, self.rect())

    def _update_att_label(self):
        if self._attachments:
            self.lb_att.setText("附件：" + "、".join(
                "%s（%s）" % (a["filename"], _fmt_size(len(a["data"])))
                for a in self._attachments))
        else:
            self.lb_att.setText("无附件")

    def add_attachments(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "选择附件", "")
        total = sum(len(a["data"]) for a in self._attachments)
        for path in paths:
            try:
                size = os.path.getsize(path)
                if total + size > 20 * 1024 * 1024:
                    self.lb_status.setText("附件总大小不能超过 20 MB")
                    break
                with open(path, "rb") as f:
                    data = f.read()
            except Exception as e:
                self.lb_status.setText("读取附件失败：%s" % e)
                continue
            self._attachments.append({
                "filename": os.path.basename(path), "data": data})
            total += size
        self._update_att_label()

    def clear_attachments(self):
        self._attachments.clear()
        self._update_att_label()

    def send(self):
        if self._worker and self._worker.isRunning():
            return
        to_text = self.ed_to.text().strip()
        cc_text = self.ed_cc.text().strip()
        subject = self.ed_subject.text().strip()
        body = self.ed_body.toPlainText()
        if not to_text and not cc_text:
            self.lb_status.setText("请填写收件人")
            return
        try:
            to_list = mail_client.parse_recipients(to_text)
            cc_list = mail_client.parse_recipients(cc_text) if cc_text else []
        except mail_client.MailError as e:
            self.lb_status.setText(str(e))
            return
        if not to_list and not cc_list:
            self.lb_status.setText("请填写收件人")
            return
        self.btn_send.setEnabled(False)
        self.btn_send.setText("正在发送…")
        self.lb_status.setText("正在通过 SMTP 发送邮件…")
        w = _Worker(mail_client.send_mail, self.account, self.password,
                    to_text, cc_text, subject, body,
                    [dict(a) for a in self._attachments], True)
        self._worker = w

        def ok(_res):
            self.sent_ok = True
            self.accept()

        def fail(msg):
            self.btn_send.setEnabled(True)
            self.btn_send.setText("发送")
            self.lb_status.setStyleSheet(
                "color:#d9534f;font-family:'%s';font-size:8.5pt;background:transparent;"
                % theme.FONT)
            self.lb_status.setText(msg)

        w.ok.connect(ok)
        w.fail.connect(fail)
        w.finished.connect(w.deleteLater)
        w.start()


# ==================================================================== 邮箱主窗口
class MailWindow(theme.DragMixin, QWidget):
    resizable = True
    min_w = 900
    min_h = 560

    def __init__(self, config, notify=None, width_provider=None):
        super().__init__()
        self.config = config
        self.notify = notify or (lambda *a: None)
        self.width_provider = width_provider
        self._workers = []
        self._tokens = {"folders": 0, "messages": 0, "body": 0}
        self._accounts = []
        self._current_account = None
        self._current_id = ""
        self._password = ""
        self._folders = []
        self._messages = []
        self._current_folder = ""
        self._current_folder_display = ""
        self._current_message = None
        self._selected_uid = None
        self._loaded = False
        self._placed = False
        self._last_inbox_uid = {}
        self._inbox_poll_running = False

        self.setWindowTitle("邮箱")
        self.setWindowFlags(Qt.Window | Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("mailWindow")
        self.resize(1080, 680)
        self._build_ui()
        self._poll_timer = QTimer(self)
        self._poll_timer.timeout.connect(self._auto_refresh)
        self._reset_poll_timer()
        self.reload_accounts()

    # ---------------------------------------------------------------- 样式
    def paintEvent(self, e):
        p = QPainter(self)
        theme.draw_panel(p, self.rect())

    def _small_btn(self, text, slot):
        b = QPushButton(text)
        b.setFixedHeight(26)
        b.setCursor(Qt.PointingHandCursor)
        b.setStyleSheet(_ghost_qss())
        b.clicked.connect(slot)
        return b

    def _build_ui(self):
        v = QVBoxLayout(self)
        v.setContentsMargins(16, 14, 16, 14)
        v.setSpacing(9)

        head = QHBoxLayout()
        head.setSpacing(7)
        bar = QWidget()
        bar.setFixedSize(3, 16)
        bar.setStyleSheet("background:%s;" % theme.ACCENT)
        head.addWidget(bar)
        title = QLabel("邮箱")
        title.setStyleSheet("color:%s;font-family:'%s';font-size:11pt;"
                            "font-weight:600;background:transparent;"
                            % (theme.TEXT, theme.FONT))
        head.addWidget(title)

        self.cb_account = QComboBox()
        self.cb_account.setFixedWidth(170)
        self.cb_account.setStyleSheet(_input_qss())
        self.cb_account.currentIndexChanged.connect(self._on_account_combo)
        head.addWidget(self.cb_account)

        self.btn_write = QPushButton("写邮件")
        self.btn_write.setFixedHeight(26)
        self.btn_write.setCursor(Qt.PointingHandCursor)
        self.btn_write.setStyleSheet(_primary_qss())
        self.btn_write.clicked.connect(lambda: self.open_compose("new"))
        head.addWidget(self.btn_write)
        self.btn_refresh = self._small_btn("刷新", self.refresh_current)
        head.addWidget(self.btn_refresh)
        self.btn_add_acc = self._small_btn("添加", self.add_account)
        head.addWidget(self.btn_add_acc)
        self.btn_manage_acc = self._small_btn("设置", self.edit_account)
        head.addWidget(self.btn_manage_acc)
        head.addStretch()
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("搜索发件人 / 主题…")
        self.ed_search.setFixedWidth(190)
        self.ed_search.setStyleSheet(_input_qss())
        self.ed_search.textChanged.connect(self.apply_filter)
        head.addWidget(self.ed_search)
        btn_min = QPushButton("—")
        btn_min.setFixedSize(26, 24)
        btn_min.setCursor(Qt.PointingHandCursor)
        btn_min.setToolTip("最小化到任务栏")
        btn_min.setStyleSheet(_ghost_qss())
        btn_min.clicked.connect(self.showMinimized)
        head.addWidget(btn_min)
        close = QPushButton("✕")
        close.setFixedSize(26, 24)
        close.setCursor(Qt.PointingHandCursor)
        close.setToolTip("关闭邮箱窗口")
        close.setStyleSheet(_ghost_qss())
        close.clicked.connect(self.hide)
        head.addWidget(close)
        v.addLayout(head)

        self.stack = QStackedWidget()
        self.stack.setStyleSheet("QStackedWidget{background:transparent;}")
        v.addWidget(self.stack, 1)

        # 空状态页
        empty = QWidget()
        empty.setStyleSheet("background:transparent;")
        ev = QVBoxLayout(empty)
        ev.addStretch()
        lb_empty = QLabel("还没有配置邮箱账号\n支持 QQ、163、126、Gmail、阿里邮箱及自定义 IMAP/SMTP")
        lb_empty.setAlignment(Qt.AlignCenter)
        lb_empty.setStyleSheet("color:%s;font-family:'%s';font-size:10pt;"
                               "background:transparent;" % (theme.TEXT_SEC, theme.FONT))
        ev.addWidget(lb_empty)
        btn_new = QPushButton("添加邮箱账号")
        btn_new.setFixedHeight(32)
        btn_new.setCursor(Qt.PointingHandCursor)
        btn_new.setStyleSheet(_primary_qss())
        btn_new.clicked.connect(self.add_account)
        row = QHBoxLayout()
        row.addStretch()
        row.addWidget(btn_new)
        row.addStretch()
        ev.addLayout(row)
        ev.addStretch()
        self.stack.addWidget(empty)

        # 主页面
        main = QWidget()
        main.setStyleSheet("background:transparent;")
        mv = QVBoxLayout(main)
        mv.setContentsMargins(0, 0, 0, 0)
        mv.setSpacing(0)
        self.split_main = QSplitter(Qt.Horizontal)
        self.split_main.setHandleWidth(4)
        self.split_main.setStyleSheet(
            "QSplitter::handle{background:%s;}" % theme.BORDER)

        # 左侧文件夹
        folder_w = QWidget()
        folder_w.setStyleSheet("background:transparent;")
        fv = QVBoxLayout(folder_w)
        fv.setContentsMargins(0, 0, 4, 0)
        fv.setSpacing(5)
        lb_fold = QLabel("文件夹")
        lb_fold.setStyleSheet("color:%s;font-family:'%s';font-size:8.5pt;"
                              "font-weight:600;background:transparent;"
                              % (theme.TEXT_SEC, theme.FONT))
        fv.addWidget(lb_fold)
        self.folder_list = QListWidget()
        self.folder_list.setStyleSheet(
            "QListWidget{background:%s;color:%s;border:1px solid %s;"
            "font-family:'%s';font-size:9pt;outline:none;padding:3px;}"
            "QListWidget::item{padding:6px 8px;}"
            "QListWidget::item:selected{background:%s;color:#fff;}"
            "QListWidget::item:hover{background:%s;}"
            % (theme.BG_INPUT, theme.TEXT, theme.BORDER, theme.FONT,
               theme.ACCENT, theme.BG_HOVER))
        self.folder_list.currentItemChanged.connect(self._on_folder_changed)
        fv.addWidget(self.folder_list, 1)
        self.split_main.addWidget(folder_w)

        # 右侧：邮件列表 + 预览
        self.split_right = QSplitter(Qt.Horizontal)
        self.split_right.setHandleWidth(4)
        self.split_right.setStyleSheet(
            "QSplitter::handle{background:%s;}" % theme.BORDER)

        list_w = QWidget()
        list_w.setStyleSheet("background:transparent;")
        lv = QVBoxLayout(list_w)
        lv.setContentsMargins(0, 0, 4, 0)
        lv.setSpacing(5)
        self.lb_folder = QLabel("邮件")
        self.lb_folder.setStyleSheet("color:%s;font-family:'%s';font-size:8.5pt;"
                                     "font-weight:600;background:transparent;"
                                     % (theme.TEXT_SEC, theme.FONT))
        lv.addWidget(self.lb_folder)
        self.msg_tree = QTreeWidget()
        self.msg_tree.setColumnCount(3)
        self.msg_tree.setHeaderLabels(["发件人", "主题", "时间"])
        self.msg_tree.setRootIsDecorated(False)
        self.msg_tree.setAlternatingRowColors(False)
        self.msg_tree.setStyleSheet(
            "QTreeWidget{background:%s;color:%s;border:1px solid %s;"
            "font-family:'%s';font-size:9pt;outline:none;}"
            "QTreeWidget::item{padding:5px 3px;}"
            "QTreeWidget::item:selected{background:%s;color:#fff;}"
            "QTreeWidget::item:hover{background:%s;}"
            "QHeaderView::section{background:%s;color:%s;border:none;"
            "border-bottom:1px solid %s;padding:4px;font-family:'%s';font-size:8.5pt;}"
            % (theme.BG_INPUT, theme.TEXT, theme.BORDER, theme.FONT,
               theme.ACCENT, theme.BG_HOVER, theme.BG_PANEL, theme.TEXT_SEC,
               theme.BORDER, theme.FONT))
        self.msg_tree.setColumnWidth(0, 130)
        self.msg_tree.setColumnWidth(1, 200)
        self.msg_tree.currentItemChanged.connect(self._on_message_selected)
        lv.addWidget(self.msg_tree, 1)
        self.split_right.addWidget(list_w)

        preview_w = QWidget()
        preview_w.setStyleSheet("background:transparent;")
        pv = QVBoxLayout(preview_w)
        pv.setContentsMargins(4, 0, 0, 0)
        pv.setSpacing(5)
        prow = QHBoxLayout()
        prow.setSpacing(6)
        self.btn_reply = self._small_btn("回复", lambda: self.open_compose("reply"))
        self.btn_forward = self._small_btn("转发", lambda: self.open_compose("forward"))
        self.btn_reply.setEnabled(False)
        self.btn_forward.setEnabled(False)
        prow.addWidget(self.btn_reply)
        prow.addWidget(self.btn_forward)
        self.lb_status = QLabel("")
        self.lb_status.setStyleSheet("color:%s;font-family:'%s';font-size:8.5pt;"
                                     "background:transparent;" % (theme.TEXT_SEC, theme.FONT))
        self.lb_status.setWordWrap(True)
        prow.addWidget(self.lb_status, 1)
        pv.addLayout(prow)

        self.view = QTextBrowser()
        self.view.setOpenExternalLinks(False)
        self.view.setOpenLinks(False)
        self.view.anchorClicked.connect(self._open_link)
        self.view.setStyleSheet(
            "QTextBrowser{background:%s;color:%s;border:1px solid %s;"
            "font-family:'%s';font-size:9.5pt;padding:8px;"
            "selection-background-color:%s;}"
            % (theme.BG_INPUT, theme.TEXT, theme.BORDER, theme.FONT, theme.ACCENT))
        self.view.setHtml("<p style='color:%s;font-family:%s;'>选择一封邮件查看内容</p>"
                          % (theme.TEXT_SEC, theme.FONT))
        pv.addWidget(self.view, 1)

        self.attach_box = QWidget()
        self.attach_box.setStyleSheet("background:transparent;")
        self.attach_lay = QVBoxLayout(self.attach_box)
        self.attach_lay.setContentsMargins(0, 0, 0, 0)
        self.attach_lay.setSpacing(4)
        self.attach_box.hide()
        pv.addWidget(self.attach_box)
        self.split_right.addWidget(preview_w)
        self.split_right.setSizes([360, 520])

        self.split_main.addWidget(self.split_right)
        self.split_main.setSizes([170, 880])
        mv.addWidget(self.split_main, 1)
        self.stack.addWidget(main)
        self.stack.setCurrentIndex(0)

    # ---------------------------------------------------------------- 账户
    def _reset_poll_timer(self):
        mail = self.config.get("mail") or {}
        try:
            mins = float(mail.get("poll_interval_min", 2) or 2)
        except Exception:
            mins = 2.0
        if abs(mins - 5.0) < 1e-6:
            # 兼容旧版默认值 5 分钟：缩短为新默认 2 分钟，提示更及时
            mins = 2.0
        mins = max(1.0, min(mins, 120.0))
        self._poll_timer.setInterval(int(mins * 60 * 1000))
        if not self._poll_timer.isActive():
            self._poll_timer.start()

    def reload_accounts(self, select_id=None, force=False):
        mail = self.config.get("mail") or {}
        accounts = [dict(a) for a in (mail.get("accounts") or [])]
        self._accounts = accounts
        self.cb_account.blockSignals(True)
        self.cb_account.clear()
        for acc in accounts:
            self.cb_account.addItem(
                acc.get("display_name") or acc.get("email") or "未命名邮箱",
                acc.get("id"))
        if not accounts:
            self.cb_account.blockSignals(False)
            self._current_account = None
            self._current_id = ""
            self._password = ""
            self._loaded = False
            self.stack.setCurrentIndex(0)
            return
        want = select_id or mail.get("active_id") or accounts[0].get("id")
        idx = self.cb_account.findData(want)
        if idx < 0:
            idx = 0
        self.cb_account.setCurrentIndex(idx)
        self.cb_account.blockSignals(False)
        acc = self._account_by_id(self.cb_account.itemData(idx))
        mail["active_id"] = acc.get("id")
        self.config.set("mail", mail)
        if force or self._current_id != acc.get("id") or not self._loaded:
            self._load_account(acc)

    def _account_by_id(self, acc_id):
        for a in self._accounts:
            if a.get("id") == acc_id:
                return a
        return None

    def _on_account_combo(self, idx):
        if idx < 0:
            return
        acc = self._account_by_id(self.cb_account.itemData(idx))
        if not acc:
            return
        mail = self.config.get("mail") or {}
        mail["active_id"] = acc.get("id")
        self.config.set("mail", mail)
        self.config.save()
        self._load_account(acc)

    def _load_account(self, acc):
        self._current_account = acc
        self._current_id = acc.get("id")
        self._loaded = True
        self._password = mail_client.get_account_password(acc.get("id")) or ""
        self._folders = []
        self._messages = []
        self._current_folder = ""
        self._current_folder_display = ""
        self._current_message = None
        self._selected_uid = None
        self._tokens["folders"] += 1
        self._tokens["messages"] += 1
        self._tokens["body"] += 1
        self.folder_list.blockSignals(True)
        self.folder_list.clear()
        self.folder_list.blockSignals(False)
        self.msg_tree.clear()
        self._clear_preview()
        self.stack.setCurrentIndex(1)
        self.lb_folder.setText("邮件")
        if not self._password:
            self._set_status("该账号尚未保存授权码，请点击「设置」重新填写")
            return
        self.load_folders()

    def load_folders(self):
        acc = self._current_account
        if not acc or not self._password:
            return
        token = self._tokens["folders"]
        self._set_status("正在加载文件夹…")

        def ok(folders):
            if token != self._tokens["folders"] or acc is not self._current_account:
                return
            self._folders = folders or []
            self.folder_list.blockSignals(True)
            self.folder_list.clear()
            for f in self._folders:
                it = QListWidgetItem(f.get("display") or f.get("name") or "")
                it.setData(Qt.UserRole, f)
                self.folder_list.addItem(it)
            self.folder_list.blockSignals(False)
            inbox_idx = 0
            for i, f in enumerate(self._folders):
                if f.get("raw", "").upper() == "INBOX":
                    inbox_idx = i
                    break
            if self._folders:
                self.folder_list.blockSignals(True)
                self.folder_list.setCurrentRow(inbox_idx)
                self.folder_list.blockSignals(False)
                f = self._folders[inbox_idx]
                self._current_folder = f.get("raw") or "INBOX"
                self._current_folder_display = f.get("display") or "收件箱"
                self.lb_folder.setText(self._current_folder_display)
                self.load_messages(self._current_folder)

        def fail(msg):
            if token != self._tokens["folders"] or acc is not self._current_account:
                return
            self._set_status("加载文件夹失败：" + msg)

        self._run(mail_client.list_folders, (acc, self._password), ok, fail)

    def refresh_current(self):
        if not self._current_account or not self._password:
            return
        if self._current_folder:
            self.load_messages(self._current_folder)
        else:
            self.load_folders()

    def _dock_target_width(self):
        if callable(self.width_provider):
            try:
                return int(self.width_provider() or 0)
            except Exception:
                return 0
        return 0

    def add_account(self):
        dlg = MailAccountDialog(self.config, None, self,
                                target_width=self._dock_target_width())
        if dlg.exec_() != QDialog.Accepted:
            return
        if dlg.result_account:
            self._loaded = False
            self.reload_accounts(select_id=dlg.result_account.get("id"), force=True)

    def edit_account(self):
        if not self._current_account:
            self.add_account()
            return
        dlg = MailAccountDialog(self.config, self._current_account, self,
                                target_width=self._dock_target_width())
        if dlg.exec_() != QDialog.Accepted:
            return
        if dlg.deleted:
            self._loaded = False
            self.reload_accounts(force=True)
        else:
            self._loaded = False
            self.reload_accounts(select_id=self._current_id, force=True)

    # ---------------------------------------------------------------- 文件夹 / 列表
    def _on_folder_changed(self, current, _previous=None):
        if not current or self._current_account is None:
            return
        f = current.data(Qt.UserRole) or {}
        raw = f.get("raw") or "INBOX"
        if raw == self._current_folder and self._messages is not None and \
                self.msg_tree.topLevelItemCount() > 0:
            return
        self._current_folder = raw
        self._current_folder_display = f.get("display") or f.get("name") or raw
        self.lb_folder.setText(self._current_folder_display)
        self.load_messages(raw)

    def load_messages(self, folder_raw, notify_new=False):
        acc = self._current_account
        if not acc or not self._password:
            return
        token = self._tokens["messages"]
        self._current_folder = folder_raw
        self._messages = []
        self._selected_uid = None
        self.msg_tree.clear()
        self._clear_preview()
        self._set_status("正在加载邮件…")

        def ok(items):
            if token != self._tokens["messages"] or acc is not self._current_account:
                return
            self._messages = items or []
            self.apply_filter()
            self._set_status("共 %d 封邮件" % len(self._messages))
            self._check_new_inbox(notify_new)

        def fail(msg):
            if token != self._tokens["messages"] or acc is not self._current_account:
                return
            self._set_status("加载邮件失败：" + msg)

        self._run(mail_client.list_messages, (acc, self._password, folder_raw),
                  ok, fail)

    def _process_inbox_items(self, items, allow_notify):
        """比较收件箱 UID 基线，发现新邮件时触发提示；首次只建立基线。"""
        if not items:
            return []
        max_uid = max((m.get("uid") or 0) for m in items)
        key = self._current_id
        prev = self._last_inbox_uid.get(key)
        self._last_inbox_uid[key] = max(prev or 0, max_uid)
        if prev is None or not allow_notify or max_uid <= prev:
            return []
        fresh = [m for m in items
                 if (m.get("uid") or 0) > prev and not m.get("seen")]
        if fresh:
            fresh.sort(key=lambda x: x.get("uid") or 0)
            m = fresh[-1]
            summary = "%s：%s" % (m.get("from") or "", m.get("subject") or "")
            if len(fresh) > 1:
                summary = "收到 %d 封新邮件 · %s" % (len(fresh), summary)
            self.notify("新邮件", summary)
        return fresh

    def _check_new_inbox(self, allow_notify):
        if (self._current_folder or "").upper() != "INBOX":
            return []
        return self._process_inbox_items(self._messages, allow_notify)

    def apply_filter(self, *_args):
        kw = (self.ed_search.text() or "").strip().lower()
        self.msg_tree.blockSignals(True)
        self.msg_tree.clear()
        shown = 0
        for m in self._messages:
            hay = ("%s %s %s" % (m.get("from", ""), m.get("subject", ""),
                                 m.get("to", ""))).lower()
            if kw and kw not in hay:
                continue
            item = QTreeWidgetItem([
                ("● " if not m.get("seen") else "") + (m.get("from") or ""),
                m.get("subject") or "(无主题)",
                m.get("date") or "",
            ])
            item.setData(0, Qt.UserRole, m)
            if not m.get("seen"):
                f = item.font(0)
                f.setBold(True)
                item.setFont(0, f)
                item.setFont(1, f)
            self.msg_tree.addTopLevelItem(item)
            shown += 1
        self.msg_tree.blockSignals(False)
        if self._messages and shown != len(self._messages):
            self._set_status("筛选出 %d / %d 封邮件" % (shown, len(self._messages)))

    def _on_message_selected(self, current, _previous=None):
        if not current:
            return
        m = current.data(0, Qt.UserRole) or {}
        uid = m.get("uid")
        if uid is None or uid == self._selected_uid:
            return
        acc = self._current_account
        if not acc or not self._password:
            return
        self._selected_uid = uid
        token = self._tokens["body"]
        self._clear_preview()
        self._set_status("正在读取邮件…")

        def ok(data):
            if token != self._tokens["body"] or uid != self._selected_uid:
                return
            self._current_message = data
            self._render_preview(data)
            self._set_status("")
            if not m.get("seen"):
                self._mark_read_local(uid)
                self._run(mail_client.set_seen,
                          (acc, self._password, self._current_folder, uid, True),
                          lambda _r: None, lambda _e: None)

        def fail(msg):
            if token != self._tokens["body"] or uid != self._selected_uid:
                return
            self._set_status("读取邮件失败：" + msg)

        self._run(mail_client.fetch_message,
                  (acc, self._password, self._current_folder, uid), ok, fail)

    def _mark_read_local(self, uid):
        for m in self._messages:
            if m.get("uid") == uid:
                m["seen"] = True
        for i in range(self.msg_tree.topLevelItemCount()):
            it = self.msg_tree.topLevelItem(i)
            d = it.data(0, Qt.UserRole) or {}
            if d.get("uid") == uid:
                d["seen"] = True
                self.msg_tree.blockSignals(True)
                it.setText(0, (d.get("from") or ""))
                f = it.font(0)
                f.setBold(False)
                it.setFont(0, f)
                it.setFont(1, f)
                self.msg_tree.blockSignals(False)
                break

    # ---------------------------------------------------------------- 预览
    def _clear_preview(self):
        self._current_message = None
        self.btn_reply.setEnabled(False)
        self.btn_forward.setEnabled(False)
        self.view.setHtml("<p style='color:%s;font-family:%s;'>选择一封邮件查看内容</p>"
                          % (theme.TEXT_SEC, theme.FONT))
        while self.attach_lay.count():
            item = self.attach_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        self.attach_box.hide()

    def _render_preview(self, msg):
        self.btn_reply.setEnabled(True)
        self.btn_forward.setEnabled(True)
        self.view.setHtml(build_preview_html(msg))
        self.view.verticalScrollBar().setValue(0)
        while self.attach_lay.count():
            item = self.attach_lay.takeAt(0)
            w = item.widget()
            if w is not None:
                w.deleteLater()
        atts = msg.get("attachments") or []
        if not atts:
            self.attach_box.hide()
            return
        for i, att in enumerate(atts):
            btn = QPushButton("保存附件：%s（%s）" % (
                att.get("filename") or "附件", _fmt_size(att.get("size"))))
            btn.setFixedHeight(24)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(_ghost_qss())
            btn.clicked.connect(lambda _=False, idx=i: self.save_attachment(idx))
            self.attach_lay.addWidget(btn)
        self.attach_box.show()

    def save_attachment(self, idx):
        msg = self._current_message or {}
        atts = msg.get("attachments") or []
        if idx < 0 or idx >= len(atts):
            return
        att = atts[idx]
        path, _ = QFileDialog.getSaveFileName(self, "保存附件",
                                              att.get("filename") or "attachment.bin")
        if not path:
            return
        try:
            with open(path, "wb") as f:
                f.write(att.get("data") or b"")
            self._set_status("附件已保存到：%s" % path)
        except Exception as e:
            self._set_status("保存附件失败：%s" % e)

    def _open_link(self, url):
        if url.scheme().lower() in ("http", "https", "mailto"):
            QDesktopServices.openUrl(url)

    # ---------------------------------------------------------------- 写信 / 回复 / 转发
    def open_compose(self, mode="new"):
        acc = self._current_account
        if not acc:
            self.add_account()
            return
        if not self._password:
            self._set_status("该账号尚未保存授权码，请先点击「设置」")
            return
        to_text = cc_text = subject = body = ""
        attachments = []
        if mode in ("reply", "forward") and self._current_message:
            m = self._current_message
            orig_subject = m.get("subject") or ""
            orig_body = m.get("body_text") or ""
            if not orig_body and m.get("body_html"):
                orig_body = _strip_html_quick(m.get("body_html"))
            quoted = (
                "\n\n------------------ 原始邮件 ------------------\n"
                "发件人：%s\n时间：%s\n主题：%s\n收件人：%s\n\n%s"
                % (m.get("from") or "", m.get("date") or "", orig_subject,
                   m.get("to") or "", orig_body))
            if mode == "reply":
                addrs = []
                try:
                    addrs = [a for _n, a in mail_client.parse_recipients(m.get("from") or "")]
                except Exception:
                    pass
                to_text = addrs[0] if addrs else (m.get("from") or "")
                subject = orig_subject if orig_subject.lower().startswith("re:") else "Re: " + orig_subject
                body = quoted
            else:
                subject = orig_subject if orig_subject.lower().startswith("fwd:") else "Fwd: " + orig_subject
                body = quoted
                attachments = list(m.get("attachments") or [])
        dlg = MailComposeDialog(acc, self._password, to_text, cc_text, subject,
                                body, attachments, self)
        if dlg.exec_() == QDialog.Accepted:
            self._set_status("邮件已发送")
            if self._current_folder and self._current_folder_display in ("已发送", "Sent"):
                self.load_messages(self._current_folder)

    # ---------------------------------------------------------------- 状态 / 线程 / 生命周期
    def _set_status(self, text):
        self.lb_status.setText(text or "")

    def _run(self, fn, args, on_ok, on_fail):
        w = _Worker(fn, *args)
        self._workers.append(w)

        def cleanup():
            try:
                self._workers.remove(w)
            except ValueError:
                pass

        def ok(res):
            cleanup()
            on_ok(res)

        def fail(msg):
            cleanup()
            on_fail(msg)

        w.ok.connect(ok)
        w.fail.connect(fail)
        w.finished.connect(w.deleteLater)
        w.start()
        return w

    def _auto_refresh(self):
        """定时轮询：窗口可见时刷新当前文件夹；隐藏时后台检查收件箱新邮件。"""
        if not self._current_account or not self._password:
            return
        on_inbox = (self._current_folder or "").upper() == "INBOX"
        if self.isVisible() and self._current_folder:
            self._refresh_visible_folder()
            if on_inbox:
                return
        # 隐藏或在其他文件夹时，后台检查收件箱并提示
        self._poll_inbox_background()

    def _refresh_visible_folder(self):
        acc = self._current_account
        if not acc or not self._password or not self._current_folder:
            return
        folder = self._current_folder
        # 用新的 token 防止与用户操作混在一起，但静默失败
        self._tokens["messages"] += 1
        token = self._tokens["messages"]
        w = _Worker(mail_client.list_messages, acc, self._password, folder)
        self._workers.append(w)

        def cleanup():
            try:
                self._workers.remove(w)
            except ValueError:
                pass

        def ok(items):
            if token != self._tokens["messages"] or acc is not self._current_account:
                return
            if folder != self._current_folder:
                return
            old_selected = self._selected_uid
            self._messages = items or []
            self.apply_filter()
            if old_selected is not None:
                for i in range(self.msg_tree.topLevelItemCount()):
                    it = self.msg_tree.topLevelItem(i)
                    d = it.data(0, Qt.UserRole) or {}
                    if d.get("uid") == old_selected:
                        self.msg_tree.blockSignals(True)
                        self.msg_tree.setCurrentItem(it)
                        self.msg_tree.blockSignals(False)
                        break
            self._check_new_inbox(True)

        w.ok.connect(lambda res: (cleanup(), ok(res)))
        w.fail.connect(lambda _msg: cleanup())
        w.finished.connect(w.deleteLater)
        w.start()

    def _poll_inbox_background(self):
        acc = self._current_account
        if not acc or not self._password or self._inbox_poll_running:
            return
        self._inbox_poll_running = True
        key = self._current_id

        def done():
            self._inbox_poll_running = False

        def ok(items):
            done()
            if acc is not self._current_account or key != self._current_id:
                return
            self._process_inbox_items(items or [], True)

        self._run(mail_client.list_messages, (acc, self._password, "INBOX"),
                  ok, lambda _msg: done())

    def showEvent(self, e):
        super().showEvent(e)
        if self._current_account and self._password and self._current_folder:
            QTimer.singleShot(120, self.refresh_current)

    def open_panel(self):
        if self.isMinimized():
            self.showNormal()
        if not self._placed:
            scr = QApplication.primaryScreen()
            g = scr.availableGeometry()
            self.move(g.center().x() - self.width() // 2,
                      g.center().y() - self.height() // 2)
            self._placed = True
        self.show()
        self.raise_()
        self.activateWindow()
        if not self._current_account:
            self.reload_accounts()

    def shutdown(self):
        try:
            self._poll_timer.stop()
        except Exception:
            pass
        for w in list(self._workers):
            try:
                if not w.wait(800):
                    w.terminate()
                    w.wait(200)
            except Exception:
                pass
        self._workers.clear()
