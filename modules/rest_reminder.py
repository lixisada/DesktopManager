# -*- coding: utf-8 -*-
"""定时休息提醒：倒计时，到点弹窗提醒；支持定时关机。"""
import subprocess
from PyQt5.QtCore import Qt, QTimer
from PyQt5.QtWidgets import (QWidget, QLabel, QPushButton, QVBoxLayout,
                             QHBoxLayout, QApplication)

from utils import theme


class RestPopup(QWidget):
    def __init__(self, on_continue):
        super().__init__()
        self.on_continue = on_continue
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                            Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setObjectName("rest")
        self.setFixedWidth(340)

        v = QVBoxLayout(self)
        v.setContentsMargins(26, 22, 26, 20)
        v.setSpacing(12)

        title = QLabel("该休息一下了")
        title.setStyleSheet("color:%s;font-size:14pt;font-weight:600;"
                            "background:transparent;" % theme.TEXT)
        title.setAlignment(Qt.AlignCenter)
        v.addWidget(title)

        desc = QLabel("看看远处，活动一下肩颈和眼睛。\n建议休息 3~5 分钟。")
        desc.setStyleSheet("color:%s;font-size:9pt;background:transparent;"
                           % theme.TEXT_SEC)
        desc.setAlignment(Qt.AlignCenter)
        v.addWidget(desc)

        row = QHBoxLayout()
        row.addStretch()
        btn = QPushButton("我知道了")
        btn.setFixedHeight(30)
        btn.setCursor(Qt.PointingHandCursor)
        btn.setStyleSheet(
            "QPushButton{background:%s;color:#fff;border:1px solid %s;"
            "font-size:9pt;padding:2px 20px;}"
            "QPushButton:hover{background:%s;border-color:%s;}"
            % (theme.ACCENT, theme.ACCENT, theme.ACCENT_HOVER, theme.ACCENT_HOVER))
        btn.clicked.connect(self._ok)
        row.addWidget(btn)
        row.addStretch()
        v.addLayout(row)

        self.adjustSize()
        self.setFixedWidth(340)

    def paintEvent(self, e):
        from PyQt5.QtGui import QPainter
        p = QPainter(self)
        theme.draw_panel(p, self.rect())

    def _ok(self):
        self.close()
        if self.on_continue:
            self.on_continue()

    def show_center(self):
        ag = QApplication.primaryScreen().availableGeometry()
        self.move(ag.center().x() - self.width() // 2,
                  ag.center().y() - self.height() // 2)
        self.show()
        self.raise_()
        self.activateWindow()


class RestReminder:
    def __init__(self, config):
        self.config = config
        self.timer = QTimer()
        self.timer.timeout.connect(self._on_tick)
        self.remaining = 0
        self.popup = None

    def apply_config(self):
        rr = self.config.get("rest_reminder", {})
        if rr.get("enabled"):
            self.remaining = int(rr.get("interval_min", 45)) * 60
            self.timer.start(1000)
        else:
            self.timer.stop()

    def _on_tick(self):
        self.remaining -= 1
        if self.remaining <= 0:
            self.timer.stop()
            self.popup = RestPopup(self.apply_config)
            self.popup.show_center()


def schedule_shutdown(minutes):
    """minutes 分钟后关机；0 表示取消。"""
    try:
        if minutes <= 0:
            subprocess.Popen(["shutdown", "/a"])
        else:
            subprocess.Popen(["shutdown", "/s", "/t", str(minutes * 60)])
        return True
    except Exception:
        return False
