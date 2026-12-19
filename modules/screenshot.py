# -*- coding: utf-8 -*-
"""截图工具：区域框选 -> 复制到剪贴板 / 保存文件。"""
import os
from PyQt5.QtCore import Qt, QRect, QPoint
from PyQt5.QtGui import (QPainter, QColor, QPen, QPixmap, QImage, QFont,
                         QGuiApplication)
from PyQt5.QtWidgets import QWidget, QPushButton, QHBoxLayout, QFileDialog


def _pil_to_qpixmap(img):
    rgb = img.convert("RGB")
    data = rgb.tobytes("raw", "RGB")
    qimg = QImage(data, rgb.width, rgb.height, rgb.width * 3,
                  QImage.Format_RGB888)
    return QPixmap.fromImage(qimg)


class ShotToolbar(QWidget):
    def __init__(self, on_copy, on_save, on_cancel):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                            Qt.Tool)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setStyleSheet("""
            QWidget#tb { background: #0d0d0d; border-radius: 2px;
                         border: 1px solid #262626; }
            QPushButton { color:#e6e6e6; border:1px solid #262626;
                          padding:6px 12px; border-radius:2px; font-size:9pt;
                          background:#141414; }
            QPushButton:hover { background: #1f1f1f; border-color:#3a3a3a; }
        """)
        bg = QWidget(self)
        bg.setObjectName("tb")
        lay = QHBoxLayout(bg)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.setSpacing(4)
        for text, cb in (("复制(E)", on_copy), ("保存(S)", on_save),
                         ("取消(Esc)", on_cancel)):
            b = QPushButton(text)
            b.clicked.connect(cb)
            lay.addWidget(b)
        bg.adjustSize()
        self.setFixedSize(bg.size())


class ScreenshotMask(QWidget):
    def __init__(self, bg_pixmap, screen_rect, parent_tool):
        super().__init__()
        self.bg = bg_pixmap
        self.screen_rect = screen_rect
        self.tool = parent_tool
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint |
                            Qt.Tool)
        self.setCursor(Qt.CrossCursor)
        self.setGeometry(screen_rect)
        self.start = QPoint()
        self.end = QPoint()
        self.selecting = False
        self.selection = QRect()
        self.toolbar = None

    def paintEvent(self, e):
        p = QPainter(self)
        p.drawPixmap(0, 0, self.bg)
        # 暗色遮罩
        p.fillRect(self.rect(), QColor(0, 0, 0, 110))
        if self.selection.isValid() and not self.selection.isNull():
            # 选区挖亮
            x = self.selection.x() - self.screen_rect.x()
            y = self.selection.y() - self.screen_rect.y()
            w = self.selection.width()
            h = self.selection.height()
            p.drawPixmap(x, y, self.bg, x, y, w, h)
            pen = QPen(QColor("#E2231A"), 2)
            p.setPen(pen)
            p.setBrush(Qt.NoBrush)
            p.drawRect(x, y, w, h)
            # 尺寸标签
            p.setPen(QColor(255, 255, 255))
            p.setFont(QFont("微软雅黑", 9))
            label = "%d x %d" % (w, h)
            p.fillRect(x, y - 20, p.fontMetrics().width(label) + 12, 20,
                       QColor("#E2231A"))
            p.drawText(x + 6, y - 6, label)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            self.start = e.pos()
            self.selecting = True
            self.selection = QRect()
            self._hide_toolbar()
            self.update()

    def mouseMoveEvent(self, e):
        if self.selecting:
            self.end = e.pos()
            self.selection = QRect(self.start, self.end).normalized()
            self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.selecting:
            self.selecting = False
            self.end = e.pos()
            self.selection = QRect(self.start, self.end).normalized()
            if self.selection.width() < 3 or self.selection.height() < 3:
                self.selection = QRect()
            else:
                self._show_toolbar()
            self.update()

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.tool.cancel()
        elif e.key() in (Qt.Key_Return, Qt.Key_Enter, Qt.Key_E):
            self.tool.copy()
        elif e.key() == Qt.Key_S:
            self.tool.save()

    def _show_toolbar(self):
        self._hide_toolbar()
        tb = ShotToolbar(self.tool.copy, self.tool.save, self.tool.cancel)
        x = self.selection.x() + self.selection.width() - tb.width()
        y = self.selection.y() + self.selection.height() + 8
        if x < self.screen_rect.left():
            x = self.selection.x()
        if y + tb.height() > self.screen_rect.bottom():
            y = self.selection.y() - tb.height() - 8
        tb.move(x, y)
        tb.show()
        self.toolbar = tb

    def _hide_toolbar(self):
        if self.toolbar:
            self.toolbar.close()
            self.toolbar = None

    def closeEvent(self, e):
        self._hide_toolbar()
        super().closeEvent(e)


class ScreenshotTool:
    def __init__(self, config):
        self.config = config
        self.mask = None

    def start(self, pre_hide=None, post_show=None):
        self._pre_hide = pre_hide
        self._post_show = post_show
        if pre_hide:
            pre_hide()
        # 延迟一帧确保窗口已隐藏
        from PyQt5.QtCore import QTimer
        QTimer.singleShot(120, self._capture)

    def _capture(self):
        try:
            from PIL import ImageGrab
            screen = QGuiApplication.primaryScreen()
            geo = screen.geometry()
            img = ImageGrab.grab(bbox=(geo.x(), geo.y(), geo.right(),
                                       geo.bottom()))
            pm = _pil_to_qpixmap(img)
            self.mask = ScreenshotMask(pm, geo, self)
            self.mask.showFullScreen()
        except Exception as e:
            if self._post_show:
                self._post_show()
            print("截图失败:", e)

    def _crop(self):
        if not self.mask or not self.mask.selection.isValid():
            return None
        geo = self.mask.screen_rect
        x = self.mask.selection.x() - geo.x()
        y = self.mask.selection.y() - geo.y()
        return self.mask.bg.copy(x, y, self.mask.selection.width(),
                                 self.mask.selection.height())

    def copy(self):
        pm = self._crop()
        if pm:
            QGuiApplication.clipboard().setPixmap(pm)
        self._finish()

    def save(self):
        pm = self._crop()
        if pm:
            path, _ = QFileDialog.getSaveFileName(
                None, "保存截图", os.path.expanduser("~\\Desktop\\截图.png"),
                "PNG 图片 (*.png);;JPEG (*.jpg)")
            if path:
                pm.save(path)
        self._finish()

    def cancel(self):
        self._finish()

    def _finish(self):
        if self.mask:
            self.mask.close()
            self.mask = None
        if self._post_show:
            self._post_show()
