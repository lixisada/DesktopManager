# -*- coding: utf-8 -*-
"""护眼模式：全屏半透明暖色覆盖层，鼠标穿透，不影响操作。"""
import win32gui
import win32con
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPainter, QColor
from PyQt5.QtWidgets import QWidget


class EyeCareOverlay(QWidget):
    def __init__(self, config):
        super().__init__()
        self.config = config
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                            Qt.Tool | Qt.WindowDoesNotAcceptFocus)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setAttribute(Qt.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self._color = "#FFB347"
        self._opacity = 0.22
        self._apply_config()
        self.hide()

    def _apply_config(self):
        ec = self.config.get("eye_care", {})
        self._color = ec.get("color", "#FFB347")
        self._opacity = float(ec.get("opacity", 0.22))
        self._cover_screens()

    def _cover_screens(self):
        from PyQt5.QtWidgets import QApplication
        rect = QApplication.primaryScreen().geometry()
        for s in QApplication.screens():
            rect = rect.united(s.geometry())
        self.setGeometry(rect)

    def set_enabled(self, on):
        if on:
            self._apply_config()
            self.showFullScreen()
            self._make_click_through()
        else:
            self.hide()

    def _make_click_through(self):
        try:
            hwnd = int(self.winId())
            style = win32gui.GetWindowLong(hwnd, win32con.GWL_EXSTYLE)
            win32gui.SetWindowLong(
                hwnd, win32con.GWL_EXSTYLE,
                style | win32con.WS_EX_TRANSPARENT | win32con.WS_EX_LAYERED |
                win32con.WS_EX_TOOLWINDOW)
        except Exception:
            pass

    def paintEvent(self, e):
        p = QPainter(self)
        c = QColor(self._color)
        c.setAlphaF(self._opacity)
        p.fillRect(self.rect(), c)

    def is_on(self):
        return self.isVisible()
