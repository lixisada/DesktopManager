# -*- coding: utf-8 -*-
"""程序化生成图标：桌面格子风格（深色圆角方块 + 四宫格 + 强调色点缀）。"""
import os
from PyQt5.QtGui import (QIcon, QPixmap, QPainter, QColor, QFont, QBrush,
                         QPen, QLinearGradient, QPainterPath)
from PyQt5.QtCore import Qt, QRectF, QPointF, QSize

BG = "#16181d"


def _screen_dpr():
    """当前主屏缩放比例（高 DPI 下按物理像素绘制图标，避免拉伸发虚/毛刺）。"""
    try:
        from PyQt5.QtWidgets import QApplication
        scr = QApplication.primaryScreen()
        if scr is not None:
            return max(1.0, float(scr.devicePixelRatio() or 1.0))
    except Exception:
        pass
    return 1.0


def high_res_file_pixmap(path, logical_size=22, dpr=None):
    """取程序/文件的高分辨率图标并平滑缩放到物理像素，返回带 DPR 的 QPixmap。"""
    if dpr is None:
        dpr = _screen_dpr()
    phys = max(1, int(round(logical_size * dpr)))
    src = None
    try:
        if path and (os.path.exists(path) or str(path).lower().endswith(".lnk")):
            from PyQt5.QtWidgets import QFileIconProvider
            from PyQt5.QtCore import QFileInfo
            ic = QFileIconProvider().icon(QFileInfo(path))
            sizes = [s for s in ic.availableSizes() if s.width() > 0]
            best = None
            if sizes:
                sizes.sort(key=lambda s: s.width())
                big = [s for s in sizes if s.width() >= phys]
                best = big[0] if big else sizes[-1]
            if best is not None:
                src = ic.pixmap(best)
            if src is None or src.isNull():
                src = ic.pixmap(QSize(max(64, phys * 2),
                                      max(64, phys * 2)))
    except Exception:
        src = None
    if src is None or src.isNull():
        # 兜底：程序化矢量圆角图标（按物理像素绘制，同样清晰）
        pm = rounded_pixmap("#2a2f3a", phys, "·", border_color="#4a4a4a")
        pm.setDevicePixelRatio(dpr)
        return pm
    out = src.scaled(phys, phys, Qt.KeepAspectRatio,
                     Qt.SmoothTransformation)
    if out.width() != phys or out.height() != phys:
        canvas = QPixmap(phys, phys)
        canvas.fill(Qt.transparent)
        p = QPainter(canvas)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)
        p.drawPixmap((phys - out.width()) // 2,
                     (phys - out.height()) // 2, out)
        p.end()
        out = canvas
    out.setDevicePixelRatio(dpr)
    return out


def high_res_file_icon(path, logical_size=22, dpr=None):
    return QIcon(high_res_file_pixmap(path, logical_size, dpr))


def rounded_pixmap(color=BG, size=64, text=None, text_color="white",
                   radius_ratio=0.22, border_color=None):
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)
    if border_color:
        p.setPen(QPen(QColor(border_color), 2))
    else:
        p.setPen(Qt.NoPen)
    p.setBrush(QBrush(QColor(color)))
    r = int(size * radius_ratio)
    p.drawRoundedRect(1, 1, size - 2, size - 2, r, r)
    if text:
        p.setPen(QColor(text_color))
        f = QFont()
        f.setBold(True)
        f.setPointSize(max(6, size // 3))
        p.setFont(f)
        p.drawText(QRectF(0, 0, size, size), Qt.AlignCenter, text)
    p.end()
    return pm


def _grid_icon_pixmap(size):
    """深色圆角底 + 渐变 + 2x2 方格（其中一格为强调色），象征桌面分类格子。"""
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing, True)

    # 背景：深色圆角方块 + 轻微渐变
    rect = QRectF(1, 1, size - 2, size - 2)
    radius = size * 0.24
    path = QPainterPath()
    path.addRoundedRect(rect, radius, radius)
    grad = QLinearGradient(QPointF(0, 0), QPointF(size, size))
    grad.setColorAt(0.0, QColor("#252a33"))
    grad.setColorAt(0.55, QColor("#121419"))
    grad.setColorAt(1.0, QColor("#0a0b0e"))
    p.fillPath(path, QBrush(grad))

    # 细描边
    p.setPen(QPen(QColor("#3a4150"), max(1.0, size / 48.0)))
    p.setBrush(Qt.NoBrush)
    p.drawPath(path)

    # 2x2 圆角小格
    pad = size * 0.22
    gap = size * 0.09
    cell = (size - pad * 2 - gap) / 2.0
    r = cell * 0.24
    cells = [
        (0, 0, QColor("#f2f4f8")),
        (1, 0, QColor("#E2231A")),   # 右上角红色强调
        (0, 1, QColor("#9aa4b5")),
        (1, 1, QColor("#f2f4f8")),
    ]
    for cx, cy, col in cells:
        x = pad + cx * (cell + gap)
        y = pad + cy * (cell + gap)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(col))
        p.drawRoundedRect(QRectF(x, y, cell, cell), r, r)

    # 底部一条极细红色下划线，增强辨识度
    p.setPen(Qt.NoPen)
    p.setBrush(QColor("#E2231A"))
    lw = size * 0.34
    lh = max(1.5, size * 0.045)
    p.drawRoundedRect(QRectF((size - lw) / 2.0, size * 0.83, lw, lh),
                      lh / 2.0, lh / 2.0)
    p.end()
    return pm


def app_icon():
    icon = QIcon()
    for s in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(_grid_icon_pixmap(s))
    return icon


def tray_icon():
    icon = QIcon()
    for s in (16, 24, 32, 48, 64):
        icon.addPixmap(_grid_icon_pixmap(s))
    return icon
