# -*- coding: utf-8 -*-
"""桌面管家主应用：托盘、主控制台调度、各模块协调、设置窗口。"""
import sys
import os
from PyQt5.QtCore import Qt, QTimer, QTime, QEvent, QObject
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (QSystemTrayIcon, QMenu, QAction, QDialog, QLabel,
                             QVBoxLayout, QHBoxLayout, QPushButton,
                             QGroupBox, QFormLayout, QSlider, QSpinBox,
                             QColorDialog, QApplication, QWidget, QFileDialog,
                             QComboBox, QSizePolicy, QTimeEdit, QAbstractSpinBox)

from utils.config import config
from utils import win_api
from utils import icons
from utils import theme
from utils.version import APP_VERSION
from modules.dock import DesktopDock
from modules.search import SearchWindow
from modules.eye_care import EyeCareOverlay
from modules.screenshot import ScreenshotTool
from modules.editor import EditorWindow
from modules.rest_reminder import RestReminder, schedule_shutdown
from modules.quick_launch import LaunchPanel
from modules.boxes import BoxManager
from modules.update_ui import UpdateManager
from modules.ai_chat import AIChatWindow
from modules.mail_ui import MailWindow


class _OpacityFilter(QObject):
    """窗口显示时自动套用全局透明度（含后打开的对话框）。"""

    def __init__(self, app):
        super().__init__()
        self.app = app

    def eventFilter(self, obj, ev):
        if ev.type() == QEvent.Show:
            try:
                self.app._style_window_opacity(obj)
            except Exception:
                pass
        return False


class SettingsDialog(theme.DragMixin, QDialog):
    def __init__(self, app):
        super().__init__()
        self.app = app
        self.setWindowTitle("桌面管家 · 设置")
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint |
                            Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(700)
        self.setStyleSheet(
            "QLabel{font-size:9.5pt;}"
            "QCheckBox{font-size:9.5pt;spacing:8px;}"
            "QComboBox{font-size:9pt;}"
            "QSpinBox{font-size:9pt;}"
            "QTimeEdit{font-size:9pt;}"
            "QPushButton{font-size:9pt;}"
        )
        self._arrows = []
        self._color = config.get("eye_care", {}).get("color", "#FFB347")

        v = QVBoxLayout(self)
        v.setSpacing(8)
        v.setContentsMargins(16, 12, 16, 14)

        head = QHBoxLayout()
        head.setSpacing(8)
        bar = QWidget()
        bar.setFixedSize(2, 15)
        bar.setStyleSheet("background:%s;" % theme.ACCENT)
        bar.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        t = QLabel("设置")
        t.setStyleSheet("font-size:12pt;font-weight:600;background:transparent;")
        t.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        head.addWidget(bar)
        head.addWidget(t)
        head.addStretch()
        close_btn = QPushButton("✕")
        close_btn.setFixedSize(26, 24)
        close_btn.setCursor(Qt.PointingHandCursor)
        close_btn.setToolTip("关闭")
        close_btn.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:%s;"
            "border-radius:%s;font-size:11pt;padding:0;}"
            "QPushButton:hover{background:%s;color:%s;}"
            % (theme.TEXT_SEC, theme.RADIUS, theme.BG_HOVER, theme.TEXT))
        close_btn.clicked.connect(self.reject)
        head.addWidget(close_btn)
        v.addLayout(head)

        # 双列布局：左列护眼/休息/通用，右列外观/日夜间模式，避免窗口过高
        cols = QHBoxLayout()
        cols.setSpacing(12)
        left = QVBoxLayout()
        left.setSpacing(8)
        right = QVBoxLayout()
        right.setSpacing(8)

        # 护眼
        ec = QGroupBox("护眼模式")
        ef = QFormLayout(ec)
        ef.setContentsMargins(12, 8, 12, 9)
        ef.setSpacing(7)
        ef.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        ef.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        self.cb_eye = theme.make_tick_checkbox()
        self.cb_eye.setText("启用暖色护眼遮罩")
        self.cb_eye.setChecked(config.get("eye_care", {}).get("enabled", False))
        ef.addRow(self.cb_eye)
        self.btn_color = QPushButton()
        self.btn_color.setFixedHeight(27)
        self.btn_color.setCursor(Qt.PointingHandCursor)
        self.btn_color.clicked.connect(self._pick_color)
        self._paint_color()
        ef.addRow("颜色", self.btn_color)

        op_row = QWidget()
        oh = QHBoxLayout(op_row)
        oh.setContentsMargins(0, 0, 0, 0)
        oh.setSpacing(8)
        self.sl_op = QSlider(Qt.Horizontal)
        self.sl_op.setRange(5, 60)
        self.sl_op.setMinimumWidth(150)
        val = int(config.get("eye_care", {}).get("opacity", 0.22) * 100)
        self.sl_op.setValue(max(5, min(60, val)))
        self.lb_op = QLabel("%d%%" % val)
        self.lb_op.setFixedWidth(38)
        self.lb_op.setStyleSheet('color:%s;font-family:"%s";font-size:9pt;'
                                 % (theme.TEXT_SEC, theme.FONT))
        self.sl_op.valueChanged.connect(
            lambda x: self.lb_op.setText("%d%%" % x))
        oh.addWidget(self.sl_op, 1)
        oh.addWidget(self.lb_op)
        ef.addRow("透明度", op_row)
        left.addWidget(ec)

        # 休息
        rr = QGroupBox("定时休息（到点弹窗提醒）")
        rf = QFormLayout(rr)
        rf.setContentsMargins(12, 8, 12, 9)
        rf.setSpacing(7)
        rf.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        rf.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        self.cb_rest = theme.make_tick_checkbox()
        self.cb_rest.setText("启用定时休息提醒")
        self.cb_rest.setChecked(config.get("rest_reminder", {}).get("enabled", False))
        rf.addRow(self.cb_rest)
        self.sp_rest = QSpinBox()
        self.sp_rest.setRange(5, 240)
        self.sp_rest.setSuffix(" 分钟")
        self.sp_rest.setFixedSize(120, 27)
        self.sp_rest.setValue(int(config.get("rest_reminder", {}).get("interval_min", 45)))
        rf.addRow("休息间隔", self.sp_rest)
        left.addWidget(rr)

        # 外观（皮肤 / 圆角）
        ap = QGroupBox("外观")
        af = QFormLayout(ap)
        af.setContentsMargins(12, 8, 12, 9)
        af.setSpacing(7)
        af.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        af.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        self.cb_skin = QComboBox()
        for key, label in theme.skin_labels():
            self.cb_skin.addItem(label, key)
        cur = theme.normalize_skin(config.get("skin", "thinkpad"))
        idx = self.cb_skin.findData(cur)
        self.cb_skin.setCurrentIndex(idx if idx >= 0 else 0)
        self.cb_skin.setFixedHeight(27)
        self.cb_skin.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        # 下拉箭头（QSS 在深色皮肤下系统原生箭头不可见，显式补一个 ▾）
        self._arrow = QLabel("▾", self.cb_skin)
        self._arrow.setStyleSheet("color:%s;background:transparent;"
                                  "font-size:9pt;" % theme.TEXT_SEC)
        self._arrow.setAlignment(Qt.AlignCenter)
        self._arrow.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.cb_skin.installEventFilter(self)
        self._arrows.append((self.cb_skin, self._arrow))
        af.addRow("皮肤风格", self.cb_skin)
        self.cb_rounded = theme.make_tick_checkbox()
        self.cb_rounded.setText("圆角窗口（默认直角）")
        self.cb_rounded.setChecked(bool(config.get("rounded", False)))
        af.addRow(self.cb_rounded)
        opw = QWidget()
        opw.setStyleSheet("background:transparent;")
        oh = QHBoxLayout(opw)
        oh.setContentsMargins(0, 0, 0, 0)
        oh.setSpacing(8)
        self.sl_win_op = QSlider(Qt.Horizontal)
        self.sl_win_op.setRange(35, 100)
        self.sl_win_op.setMinimumWidth(120)
        try:
            op_val = int(round(float(config.get("opacity", 1.0)) * 100))
        except Exception:
            op_val = 100
        op_val = max(35, min(100, op_val))
        self.sl_win_op.setValue(op_val)
        self.lb_win_op = QLabel("%d%%" % op_val)
        self.lb_win_op.setFixedWidth(38)
        self.lb_win_op.setStyleSheet('color:%s;font-family:"%s";font-size:9pt;'
                                     % (theme.TEXT_SEC, theme.FONT))
        self.sl_win_op.valueChanged.connect(
            lambda x: self.lb_win_op.setText("%d%%" % x))
        oh.addWidget(self.sl_win_op, 1)
        oh.addWidget(self.lb_win_op)
        af.addRow("窗口透明度", opw)
        tip = QLabel("切换皮肤、圆角或日/夜间模式均即时生效，无需重启；跟随系统会随 Windows 深浅色自动切换")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:%s;font-size:8pt;background:transparent;"
                          % theme.TEXT_SEC)
        af.addRow(tip)
        right.addWidget(ap)

        # 日/夜间模式（预置时段，可自定义；日间/夜间皮肤可选）
        dn = config.get("day_night")
        dn = dict(theme.DAY_NIGHT_DEFAULT, **(dn if isinstance(dn, dict) else {}))
        dg = QGroupBox("日/夜间模式")
        df = QFormLayout(dg)
        df.setContentsMargins(12, 8, 12, 9)
        df.setSpacing(7)
        df.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        df.setFieldGrowthPolicy(QFormLayout.ExpandingFieldsGrow)
        self.cb_daynight = theme.make_tick_checkbox()
        self.cb_daynight.setText("启用日/夜间模式（同一皮肤的浅色 / 深色版本）")
        self.cb_daynight.setChecked(bool(dn.get("enabled", False)))
        self.cb_daynight.setToolTip(
            "开启后保持当前皮肤风格不变：日间用浅色版，夜间用深色版，到点自动平滑切换")
        df.addRow(self.cb_daynight)
        dn_mode = QLabel("日间：当前皮肤的浅色版本　·　夜间：当前皮肤的深色版本")
        dn_mode.setWordWrap(True)
        dn_mode.setStyleSheet("color:%s;font-size:8pt;background:transparent;"
                              % theme.TEXT_SEC)
        df.addRow(dn_mode)

        def _make_time_edit(s):
            te = QTimeEdit()
            te.setDisplayFormat("HH:mm")
            te.setButtonSymbols(QAbstractSpinBox.NoButtons)
            te.setFixedSize(74, 27)
            te.setToolTip("点击后可直接输入时间（如 07:00），也可用上下方向键或滚轮微调")
            t = QTime.fromString(str(s), "HH:mm")
            te.setTime(t if t.isValid() else QTime(7, 0))
            return te

        self.te_day_start = _make_time_edit(dn.get("day_start", "07:00"))
        self.te_day_end = _make_time_edit(dn.get("day_end", "19:00"))
        self.te_night_start = _make_time_edit(dn.get("night_start", "19:00"))
        self.te_night_end = _make_time_edit(dn.get("night_end", "07:00"))

        def _time_row(a, b, mid):
            w = QWidget()
            w.setStyleSheet("background:transparent;")
            h = QHBoxLayout(w)
            h.setContentsMargins(0, 0, 0, 0)
            h.setSpacing(5)
            h.addWidget(a)
            lb = QLabel(mid)
            lb.setStyleSheet("color:%s;background:transparent;font-size:9pt;"
                             % theme.TEXT_SEC)
            h.addWidget(lb)
            h.addWidget(b)
            h.addStretch()
            return w

        df.addRow("日间时段", _time_row(self.te_day_start, self.te_day_end, "至"))
        df.addRow("夜间时段", _time_row(self.te_night_start, self.te_night_end, "至次日"))
        self._dn_syncing = False
        self.te_day_start.timeChanged.connect(self._dn_day_changed)
        self.te_day_end.timeChanged.connect(self._dn_day_changed)
        self.te_night_start.timeChanged.connect(self._dn_night_changed)
        self.te_night_end.timeChanged.connect(self._dn_night_changed)
        dn_tip = QLabel("日间与夜间时段互补联动；默认 07:00–19:00 为日间（浅色），其余为夜间（深色）")
        dn_tip.setWordWrap(True)
        dn_tip.setStyleSheet("color:%s;font-size:8pt;background:transparent;"
                             % theme.TEXT_SEC)
        df.addRow(dn_tip)
        right.addWidget(dg)

        # 通用
        ge = QGroupBox("通用")
        gf = QFormLayout(ge)
        gf.setContentsMargins(12, 8, 12, 9)
        gf.setSpacing(7)
        gf.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        self.cb_autostart = theme.make_tick_checkbox()
        self.cb_autostart.setText("开机自动启动")
        self.cb_autostart.setChecked(win_api.is_autostart())
        gf.addRow(self.cb_autostart)
        self.cb_dock_auto = theme.make_tick_checkbox()
        self.cb_dock_auto.setText("工具条在屏幕顶端自动隐藏")
        self.cb_dock_auto.setToolTip(
            "工具条贴靠屏幕顶端时，鼠标移开后自动收起；鼠标移到屏幕顶端即可再次显示")
        self.cb_dock_auto.setChecked(bool(config.get("dock_auto_hide", False)))
        gf.addRow(self.cb_dock_auto)
        self.cb_dock_lock = theme.make_tick_checkbox()
        self.cb_dock_lock.setText("锁定工具条（固定显示，不自动隐藏）")
        self.cb_dock_lock.setToolTip("勾选后工具条保持显示，暂停自动隐藏")
        self.cb_dock_lock.setChecked(bool(config.get("dock_locked", False)))
        gf.addRow(self.cb_dock_lock)
        left.addWidget(ge)
        left.addStretch(1)
        right.addStretch(1)
        cols.addLayout(left, 1)
        cols.addLayout(right, 1)
        v.addLayout(cols)

        about = QLabel("v%s   ·   本地运行 · 无广告无捆绑" % APP_VERSION)
        about.setStyleSheet('color:%s;font-size:8pt;font-family:"%s";'
                            % (theme.TEXT_DISABLED, theme.FONT))
        about.setAlignment(Qt.AlignCenter)
        foot = QHBoxLayout()
        foot.setSpacing(6)
        foot.addStretch()
        foot.addWidget(about)
        btn_update = QPushButton("检查更新")
        btn_update.setObjectName("ghost")
        btn_update.setFixedHeight(22)
        btn_update.setCursor(Qt.PointingHandCursor)
        btn_update.clicked.connect(self._check_update)
        foot.addWidget(btn_update)
        foot.addStretch()
        v.addLayout(foot)

        row = QHBoxLayout()
        row.setSpacing(8)
        row.addStretch()
        cancel = QPushButton("取消")
        cancel.setObjectName("ghost")
        cancel.setFixedHeight(29)
        cancel.setMinimumWidth(68)
        cancel.setCursor(Qt.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        ok = QPushButton("保存")
        ok.setObjectName("primary")
        ok.setFixedHeight(29)
        ok.setCursor(Qt.PointingHandCursor)
        ok.setMinimumWidth(74)
        ok.clicked.connect(self._save)
        row.addWidget(cancel)
        row.addWidget(ok)
        v.addLayout(row)

        self.layout().activate()
        self.adjustSize()
        self.setFixedHeight(self.layout().sizeHint().height())

    def _place_arrow(self):
        for cb, arrow in getattr(self, "_arrows", []):
            try:
                arrow.setFixedSize(18, max(16, cb.height()))
                arrow.move(cb.width() - 20,
                           (cb.height() - arrow.height()) // 2)
                arrow.raise_()
            except Exception:
                pass

    def _dn_day_changed(self, *_):
        """日间时段修改后，自动把夜间时段设为互补时段。"""
        if getattr(self, "_dn_syncing", False):
            return
        self._dn_syncing = True
        try:
            self.te_night_start.setTime(self.te_day_end.time())
            self.te_night_end.setTime(self.te_day_start.time())
        finally:
            self._dn_syncing = False

    def _dn_night_changed(self, *_):
        """夜间时段修改后，自动把日间时段设为互补时段。"""
        if getattr(self, "_dn_syncing", False):
            return
        self._dn_syncing = True
        try:
            self.te_day_start.setTime(self.te_night_end.time())
            self.te_day_end.setTime(self.te_night_start.time())
        finally:
            self._dn_syncing = False

    def eventFilter(self, obj, ev):
        from PyQt5.QtCore import QEvent
        if ev.type() == QEvent.Resize:
            for cb, _arrow in getattr(self, "_arrows", []):
                if obj is cb:
                    self._place_arrow()
                    break
        return super().eventFilter(obj, ev)

    def showEvent(self, e):
        super().showEvent(e)
        self._place_arrow()

    def paintEvent(self, e):
        from PyQt5.QtGui import QPainter
        p = QPainter(self)
        theme.draw_panel(p, self.rect())

    def _paint_color(self):
        """用标准按钮 + 方形色块图标展示当前护眼色（不再用 border-left 变形）。"""
        from PyQt5.QtGui import QPixmap, QPainter, QPen, QBrush, QIcon
        from PyQt5.QtCore import QSize, QRectF
        pm = QPixmap(16, 16)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setPen(QPen(QColor(theme.BORDER_LIGHT), 1))
        p.setBrush(QBrush(QColor(self._color)))
        p.drawRoundedRect(QRectF(1, 1, 14, 14), 3, 3)
        p.end()
        self.btn_color.setIcon(QIcon(pm))
        self.btn_color.setIconSize(QSize(16, 16))
        self.btn_color.setText("   " + self._color.upper())
        self.btn_color.setStyleSheet(
            "QPushButton{background:%s;color:%s;border:1px solid %s;"
            "border-radius:%s;padding:0 10px;text-align:left;"
            "font-family:\"%s\";font-size:8.5pt;}"
            "QPushButton:hover{border-color:%s;background:%s;}"
            % (theme.BG_INPUT, theme.TEXT, theme.BORDER_LIGHT, theme.RADIUS,
               theme.FONT_MONO, theme.ACCENT, theme.BG_HOVER))

    def _pick_color(self):
        c = QColorDialog.getColor(QColor(self._color), self, "选择护眼颜色")
        if c.isValid():
            self._color = c.name()
            self._paint_color()

    def _check_update(self):
        """设置面板里的「检查更新」：关闭设置后弹出更新面板。"""
        self.accept()
        self.app.updater.check_manually()

    def _save(self):
        old_skin = config.get("skin", "thinkpad")
        old_rounded = bool(config.get("rounded", False))
        old_dn = config.get("day_night")
        old_dn = dict(theme.DAY_NIGHT_DEFAULT,
                      **(old_dn if isinstance(old_dn, dict) else {}))
        new_skin = self.cb_skin.currentData() or "thinkpad"
        new_rounded = self.cb_rounded.isChecked()
        new_dn = {
            "enabled": self.cb_daynight.isChecked(),
            "day_start": self.te_day_start.time().toString("HH:mm"),
            "day_end": self.te_day_end.time().toString("HH:mm"),
            "night_start": self.te_night_start.time().toString("HH:mm"),
            "night_end": self.te_night_end.time().toString("HH:mm"),
        }
        ec = config.get("eye_care")
        ec["enabled"] = self.cb_eye.isChecked()
        ec["color"] = self._color
        ec["opacity"] = self.sl_op.value() / 100.0
        rr = config.get("rest_reminder")
        rr["enabled"] = self.cb_rest.isChecked()
        rr["interval_min"] = self.sp_rest.value()
        config.data["skin"] = new_skin
        config.data["rounded"] = new_rounded
        config.data["day_night"] = new_dn
        config.data["dock_auto_hide"] = self.cb_dock_auto.isChecked()
        config.data["dock_locked"] = self.cb_dock_lock.isChecked()
        config.data["opacity"] = self.sl_win_op.value() / 100.0
        config.save()
        win_api.set_autostart(self.cb_autostart.isChecked(), self.app.exe_path())
        self.app.apply_all()
        self.accept()
        old_active = theme.resolve_active_theme(old_skin, old_dn)
        new_active = theme.resolve_active_theme(new_skin, new_dn)
        if new_active != old_active or new_rounded != old_rounded:
            self.app.apply_theme_live()


class DesktopManagerApp:
    def __init__(self, qapp):
        self.qapp = qapp
        qapp.setQuitOnLastWindowClosed(False)
        qapp.setApplicationName("桌面管家")
        # 外观皮肤（含跟随系统 / 日夜间同风格深浅切换）；圆角默认关闭（直角）
        style_key, mode = theme.resolve_active_theme(
            config.get("skin", "thinkpad"), config.get("day_night"))
        theme.apply_theme(qapp, style_key,
                          bool(config.get("rounded", False)), mode=mode)
        qapp.setWindowIcon(icons.app_icon())
        self.config = config
        self._feature_alerts = set()
        self._weather_worker = None
        try:
            self._window_opacity = max(0.35, min(
                1.0, float(config.get("opacity", 1.0))))
        except Exception:
            self._window_opacity = 1.0
        self._opacity_filter = _OpacityFilter(self)
        qapp.installEventFilter(self._opacity_filter)
        # 若系统桌面图标被隐藏（HideIcons=1），启动时自动恢复显示
        try:
            win_api.ensure_desktop_icons(True)
        except Exception:
            pass
        self._build_modules()
        self.dock = DesktopDock(self)      # 唯一的常驻主界面：顶部工具条
        self.boxes.set_dock(self.dock)
        self._build_tray()
        self.updater = UpdateManager(self)
        self.apply_all()

        # 启动即显示：常驻工具条 + 桌面格子（吸附在工具条下方）
        self.dock.show_dock()
        self.boxes.set_dock_visible(True)
        if self.boxes.is_enabled():
            self.boxes.refresh()

        # 定时刷新桌面格子，桌面文件变化能自动反映
        self._box_timer = QTimer()
        self._box_timer.timeout.connect(self._tick_boxes)
        self._box_timer.start(4000)

        # 「跟随系统」/「日夜间模式」：定时检测生效风格与深浅变化，原地热切换
        self._updating = False
        self._sys_skin_timer = QTimer()
        self._sys_skin_timer.timeout.connect(self._check_system_skin)
        self._sys_skin_timer.start(15000)

        # 在线更新：启动后延迟做一次静默检查（是否检查由配置决定）
        self.updater.schedule_startup_check()

        if config.get("first_run"):
            config.set("first_run", False)
            self.notify("桌面管家已启动",
                         "顶部工具条常驻，桌面分类抽屉可拖动，双击打开文件。")

    def exe_path(self):
        if getattr(sys, "frozen", False):
            return sys.executable
        return os.path.abspath(__file__)

    def set_update_hint(self, text):
        """托盘菜单文案：默认「检查更新…」，发现新版本时显示「升级到 vX…」。"""
        try:
            self.act_update.setText(text or "检查更新…")
        except Exception:
            pass

    def quit_for_update(self):
        """安装程序已启动：干净退出，由安装器替换文件并自动重启新版本。"""
        self._updating = True
        self.set_update_hint(None)
        self.notify("正在安装更新", "桌面管家会自动重启为新版本，请稍候…")
        QTimer.singleShot(400, self.quit)

    def _create_mail_window(self):
        return MailWindow(
            config, notify=self.notify_mail,
            width_provider=lambda: self.dock.width() if getattr(self, "dock", None) else 0)

    def _build_modules(self):
        self.search = SearchWindow(config)
        self.eye = EyeCareOverlay(config)
        self.shot = ScreenshotTool(config)
        self.rest = RestReminder(config)
        self.editor = EditorWindow(config)
        self.ai_chat = AIChatWindow(config)
        self.ai_chat.answer_ready.connect(self._on_ai_answer_ready)
        self.mail = self._create_mail_window()
        self.launch_panel = LaunchPanel(config)
        self.boxes = BoxManager(config, app=self)
        try:
            from modules.organize import cleanup_duplicate_shortcuts
            cleanup_duplicate_shortcuts()
        except Exception:
            pass

    def _build_tray(self):
        self.tray = QSystemTrayIcon(icons.tray_icon())
        self.tray.setToolTip("桌面管家")
        m = QMenu()

        self.act_dock = QAction("显示工具条", m, checkable=True)
        self.act_dock.setChecked(True)
        self.act_dock.triggered.connect(self.toggle_dock)
        m.addAction(self.act_dock)

        self.act_dock_auto = QAction("工具条贴顶自动隐藏", m, checkable=True)
        self.act_dock_auto.setChecked(bool(config.get("dock_auto_hide", False)))
        self.act_dock_auto.triggered.connect(self.set_dock_auto_hide)
        m.addAction(self.act_dock_auto)
        self.act_dock_lock = QAction("锁定工具条（固定显示）", m, checkable=True)
        self.act_dock_lock.setChecked(bool(config.get("dock_locked", False)))
        self.act_dock_lock.triggered.connect(self.set_dock_locked)
        m.addAction(self.act_dock_lock)

        self.act_boxes = QAction("桌面抽屉", m, checkable=True)
        self.act_boxes.setChecked(self.boxes.is_enabled())
        self.act_boxes.triggered.connect(self.toggle_boxes)
        m.addAction(self.act_boxes)

        self._add(m, "整理桌面（归类到抽屉）", self.organize_desktop)
        self._add(m, "重置抽屉布局", self.reset_boxes)
        m.addSeparator()
        self._add(m, "全局搜索（应用与文件）", self.popup_search)
        self._add(m, "区域截图", self.take_screenshot)
        self._add(m, "笔记（随手记 / 文本编辑器）", self.open_editor)
        self._add(m, "AI 助手（与大模型对话）", self.open_ai_chat)
        self._add(m, "邮箱（收件箱 / 写邮件）", self.open_mail)
        self._add(m, "快捷启动", self.open_quick_launch)
        m.addSeparator()

        self.act_eye = QAction("护眼模式", m, checkable=True)
        self.act_eye.setChecked(config.get("eye_care", {}).get("enabled", False))
        self.act_eye.triggered.connect(lambda: self.set_eye(self.act_eye.isChecked()))
        m.addAction(self.act_eye)

        self.act_rest = QAction("定时休息", m, checkable=True)
        self.act_rest.setChecked(config.get("rest_reminder", {}).get("enabled", False))
        self.act_rest.triggered.connect(lambda: self.set_rest(self.act_rest.isChecked()))
        m.addAction(self.act_rest)

        m.addSeparator()
        self.act_auto = QAction("开机自启", m, checkable=True)
        self.act_auto.setChecked(win_api.is_autostart())
        self.act_auto.triggered.connect(self.toggle_autostart)
        m.addAction(self.act_auto)
        self.act_update = self._add(m, "检查更新…",
                                    lambda: self.updater.on_update_action())
        self._add(m, "设置…", self.open_settings)
        m.addSeparator()
        self._add(m, "退出", self.quit)

        self.tray.setContextMenu(m)
        self.tray.activated.connect(self._tray_activated)
        self.tray.show()

    def _add(self, menu, text, slot):
        a = QAction(text, menu)
        a.triggered.connect(slot)
        menu.addAction(a)
        return a

    def _tray_activated(self, reason):
        if reason == QSystemTrayIcon.Trigger:   # 左键 → 显示/隐藏工具条
            self.toggle_dock()

    # ---- 状态同步 ----
    def apply_all(self):
        self.eye.set_enabled(config.get("eye_care", {}).get("enabled", False))
        self.act_eye.setChecked(config.get("eye_care", {}).get("enabled", False))
        self.rest.apply_config()
        self.act_rest.setChecked(config.get("rest_reminder", {}).get("enabled", False))
        self.apply_opacity()
        self.dock.sync_toggles()
        self.sync_dock_actions()
        try:
            self.dock.sync_auto_hide_config()
        except Exception:
            pass

    def sync_dock_actions(self):
        if hasattr(self, "act_dock_auto"):
            self.act_dock_auto.setChecked(bool(config.get("dock_auto_hide", False)))
        if hasattr(self, "act_dock_lock"):
            self.act_dock_lock.setChecked(bool(config.get("dock_locked", False)))

    def set_dock_auto_hide(self, on):
        on = bool(on)
        self.config.data["dock_auto_hide"] = on
        if on:
            self.config.data["dock_locked"] = False
        self.config.save()
        self.sync_dock_actions()
        if getattr(self, "dock", None) is not None:
            self.dock.sync_auto_hide_config()

    def set_dock_locked(self, on):
        self.config.data["dock_locked"] = bool(on)
        self.config.save()
        self.sync_dock_actions()
        if getattr(self, "dock", None) is not None:
            self.dock.sync_auto_hide_config()

    def _style_window_opacity(self, w, op=None):
        try:
            if not isinstance(w, QWidget) or not w.isWindow():
                return
            flags = w.windowFlags()
            if (flags & Qt.WindowType_Mask) in (Qt.Popup, Qt.ToolTip):
                return
            cls = type(w).__name__.lower()
            name = (w.objectName() or "").lower()
            if any(k in cls or k in name for k in
                   ("screenshot", "eyecare", "eye_overlay", "overlay")):
                return
            if op is None:
                op = getattr(self, "_window_opacity", 1.0)
            op = max(0.35, min(1.0, float(op)))
            if abs(float(w.windowOpacity()) - op) > 0.005:
                w.setWindowOpacity(op)
        except Exception:
            pass

    def apply_opacity(self):
        try:
            op = max(0.35, min(1.0, float(config.get("opacity", 1.0))))
        except Exception:
            op = 1.0
        self._window_opacity = op
        for w in self.qapp.topLevelWidgets():
            self._style_window_opacity(w, op)

    def _mark_feature_alert(self, fid, on=True):
        if on:
            self._feature_alerts.add(fid)
        else:
            self._feature_alerts.discard(fid)
        dock = getattr(self, "dock", None)
        if dock is not None:
            try:
                dock.set_feature_alert(fid, on)
            except Exception:
                pass

    def _on_ai_answer_ready(self):
        self._mark_feature_alert("ai", True)

    def notify_mail(self, title, msg):
        if title == "新邮件":
            self._mark_feature_alert("mail", True)
        self.notify(title, msg)

    # ---- 主界面 ----
    def toggle_dock(self):
        if self.dock.is_auto_hidden():
            self.dock.reveal_auto_hide()
            self.act_dock.setChecked(True)
            return
        if self.dock.isVisible():
            self.dock.hide()
            self.act_dock.setChecked(False)
            self.boxes.set_dock_visible(False)
        else:
            self.dock.show_dock()
            self.act_dock.setChecked(True)
            self.boxes.set_dock_visible(True)

    def on_dock_moved(self):
        """工具条移动时，桌面格子自动跟随吸附在它下方。"""
        if self.boxes.is_enabled() and self.dock.isVisible():
            self.boxes.follow_dock()

    def show_all_categories(self):
        self.boxes.show_all_categories()
        self.notify("桌面抽屉", "已恢复显示全部分类标签")

    def _check_system_skin(self):
        """定时检查跟随系统 / 日夜间时段：生效风格或深浅变化时热切换，无重启无弹窗。"""
        try:
            target = theme.resolve_active_theme(
                config.get("skin", "thinkpad"), config.get("day_night"))
            if target != (theme.CURRENT_SKIN, theme.CURRENT_MODE):
                self.apply_theme_live()
        except Exception:
            pass

    def apply_theme_live(self):
        """原地热切换皮肤 / 深浅 / 圆角：不重启进程、不弹命令行、不丢窗口状态。"""
        style_key, mode = theme.resolve_active_theme(
            config.get("skin", "thinkpad"), config.get("day_night"))
        rounded = bool(config.get("rounded", False))
        theme.apply_theme(self.qapp, style_key, rounded, mode=mode)

        # 1) 重建工具条（保持位置与显示状态）
        old_dock = self.dock
        if old_dock.is_auto_hidden():
            old_dock.reveal_auto_hide()
        dock_visible = old_dock.isVisible()
        dock_geo = old_dock.geometry()
        old_dock.hide()
        new_dock = DesktopDock(self)
        self.dock = new_dock
        for fid in list(self._feature_alerts):
            new_dock.set_feature_alert(fid, True)
        new_dock.setGeometry(dock_geo)
        if dock_visible:
            new_dock.show()

        # 2) 重建桌面抽屉（配置中保存的分类、独立窗口、位置都会恢复）
        old_boxes = self.boxes
        panel_geo = old_boxes.panel.geometry()
        boxes_on = old_boxes.is_enabled()
        floats_geos = {cat: f.geometry() for cat, f in old_boxes.floats.items()}
        old_boxes.hide_all()
        new_boxes = BoxManager(config, app=self)
        self.boxes = new_boxes
        new_boxes.set_dock(new_dock)
        if dock_visible:
            new_boxes.set_dock_visible(True)
            if boxes_on:
                new_boxes.refresh()
                new_boxes.panel.setGeometry(panel_geo)
                for cat, geo in floats_geos.items():
                    f = new_boxes.floats.get(cat)
                    if f is not None:
                        f.setGeometry(geo)
        else:
            new_boxes.set_dock_visible(False)
        for f in list(old_boxes.floats.values()):
            f.deleteLater()
        old_boxes.panel.deleteLater()

        # 3) 笔记窗口（保留已打开的标签内容、侧栏状态与窗口位置）
        ed_visible = self.editor.isVisible()
        ed_geo = self.editor.geometry()
        try:
            self.editor._persist()
        except Exception:
            pass
        old_ed = self.editor
        old_ed.hide()
        new_ed = EditorWindow(config)
        self.editor = new_ed
        if ed_visible:
            new_ed.setGeometry(ed_geo)
            new_ed.show()
        old_ed.deleteLater()

        # 4) 搜索 / 快捷启动面板按新主题重建
        old_search = self.search
        s_vis, s_geo = old_search.isVisible(), old_search.geometry()
        old_search.hide()
        self.search = SearchWindow(config)
        if s_vis:
            self.search.setGeometry(s_geo)
            self.search.show()
        old_search.deleteLater()

        old_lp = self.launch_panel
        l_vis, l_geo = old_lp.isVisible(), old_lp.geometry()
        old_lp.hide()
        self.launch_panel = LaunchPanel(config)
        if l_vis:
            self.launch_panel.setGeometry(l_geo)
            self.launch_panel.show()
        old_lp.deleteLater()

        # 5) AI 助手（保留当前会话内容与窗口位置）
        old_ai = self.ai_chat
        ai_vis, ai_geo = old_ai.isVisible(), old_ai.geometry()
        ai_min = old_ai.isMinimized()
        ai_history = old_ai.get_messages()
        old_ai.hide()
        try:
            old_ai.shutdown()
        except Exception:
            pass
        self.ai_chat = AIChatWindow(config, history=ai_history)
        self.ai_chat.answer_ready.connect(self._on_ai_answer_ready)
        if ai_vis:
            self.ai_chat.setGeometry(ai_geo)
            if ai_min:
                self.ai_chat.showMinimized()
            else:
                self.ai_chat.show()
        old_ai.deleteLater()

        # 6) 邮箱窗口
        old_mail = self.mail
        m_vis = old_mail.isVisible()
        m_geo = old_mail.geometry()
        m_min = old_mail.isMinimized()
        old_mail.hide()
        try:
            old_mail.shutdown()
        except Exception:
            pass
        self.mail = self._create_mail_window()
        if m_vis:
            self.mail.setGeometry(m_geo)
            self.mail._placed = True
            if m_min:
                self.mail.showMinimized()
            else:
                self.mail.show()
        old_mail.deleteLater()

        old_dock.deleteLater()
        self.apply_all()

    # ---- 子面板贴靠工具条 + 磁吸 ----
    def place_child(self, w):
        from PyQt5.QtCore import QPoint
        w.adjustSize()
        app = QApplication.instance()
        dpos = self.dock.normal_pos() if hasattr(self.dock, "normal_pos") \
            else self.dock.pos()
        scr = theme.screen_for(QPoint(
            dpos.x() + self.dock.width() // 2,
            dpos.y() + self.dock.height() // 2)) \
            if self.dock.isVisible() else None
        scr = scr or app.primaryScreen()
        g = scr.availableGeometry()
        if self.dock.isVisible():
            dx = dpos.x() + max(0, (self.dock.width() - w.width()) // 2)
            target = QPoint(dx, dpos.y() + self.dock.height() + 8)
        else:
            target = QPoint(g.right() - w.width() - 24, g.top() + 24)
        target = theme.snap_move(w, target)
        w.move(theme.clamp_to_screen(w, target))
        w.raise_()
        w.activateWindow()

    def popup_search(self):
        self.search.popup()
        self.place_child(self.search)

    def open_quick_launch(self):
        self.launch_panel._build()
        self.launch_panel.show()
        self.place_child(self.launch_panel)

    # ---- 桌面格子 / 整理 ----
    def toggle_boxes(self):
        self.set_boxes(not self.boxes.is_enabled())

    def set_boxes(self, on):
        self.boxes.set_enabled(on)
        self.act_boxes.setChecked(on)
        self.dock.sync_toggles()
        if on:
            self.boxes.set_dock_visible(True)
            self.boxes.follow_dock()

    def organize_desktop(self):
        """整理：把桌面未归类文件归入对应桌面格子。"""
        moved, failed = self.boxes.organize_now()
        self.boxes.refresh()
        if moved == 0 and failed == 0:
            self.notify("桌面整理", "桌面已经很整洁，没有未归类文件")
        elif failed:
            self.notify("桌面整理", "已归类 %d 项，%d 项被占用未移动" % (moved, failed))
        else:
            self.notify("桌面整理", "已归类 %d 项到对应桌面抽屉" % moved)

    def restore_from_boxes(self):
        n = self.boxes.restore_to_desktop()
        self.boxes.refresh()
        self.notify("桌面整理", "已还原 %d 项到桌面" % n)

    def reset_boxes(self):
        self.boxes.reset_layout()
        self.notify("桌面抽屉", "已重置抽屉布局")

    def _tick_boxes(self):
        if self.boxes.is_enabled():
            try:
                self.boxes.refresh()
            except Exception:
                pass

    # ---- 快捷启动 ----
    def add_quick_entries(self, entries):
        """把 [{name, path}] 加入工具条常用软件（自动去重）。"""
        from modules.quick_launch import add_items_to_quick
        added = add_items_to_quick(config, entries)
        if added:
            self.notify("快捷启动", "已添加 %d 个常用程序到工具条" % added)
        return added

    def quick_add_batch(self):
        """从文件批量添加快捷程序/文件。"""
        paths, _ = QFileDialog.getOpenFileNames(
            self.dock, "批量选择程序或文件（按住 Ctrl/Shift 可多选）", "",
            "程序与快捷方式 (*.exe *.lnk *.bat);;所有文件 (*.*)")
        if not paths:
            return
        entries = []
        for p in paths:
            name = os.path.splitext(os.path.basename(p))[0]
            entries.append({"name": name, "path": p})
        self.add_quick_entries(entries)

    # ---- 其它功能 ----
    def take_screenshot(self):
        self.shot.start(pre_hide=self.hide_all, post_show=self.show_all)

    def set_eye(self, on):
        config.get("eye_care")["enabled"] = on
        config.save()
        self.eye.set_enabled(on)
        self.act_eye.setChecked(on)
        self.dock.sync_toggles()

    def set_rest(self, on):
        rr = config.get("rest_reminder")
        rr["enabled"] = on
        config.save()
        self.rest.apply_config()
        self.act_rest.setChecked(on)
        self.dock.sync_toggles()
        mins = int(rr.get("interval_min", 45))
        if on:
            self.notify("定时休息提醒",
                        "已开启：每 %d 分钟弹窗提醒你休息眼睛和肩颈" % mins)
        else:
            self.notify("定时休息提醒", "已关闭定时休息提醒")

    def toggle_autostart(self):
        win_api.set_autostart(self.act_auto.isChecked(), self.exe_path())

    def open_editor(self):
        anchors = [self.boxes.panel, self.dock] + \
            list(self.boxes.floats.values())
        self.editor.show_panel(anchors, default_width=self.dock.width())

    def edit_file_in_notes(self, path):
        anchors = [self.boxes.panel, self.dock] + \
            list(self.boxes.floats.values())
        self.editor.show_panel(anchors, default_width=self.dock.width())
        self.editor.open_external(path)

    def open_ai_chat(self):
        self._mark_feature_alert("ai", False)
        if self.ai_chat.isMinimized():
            self.ai_chat.showNormal()
        self.ai_chat.show()
        self.place_child(self.ai_chat)

    def open_mail(self):
        self._mark_feature_alert("mail", False)
        self.mail.open_panel()

    def open_settings(self):
        dlg = SettingsDialog(self)
        dlg.adjustSize()
        scr = theme.screen_for(self.dock.frameGeometry().center()) \
            or QApplication.primaryScreen()
        g = scr.availableGeometry()
        dlg.move(g.center().x() - dlg.width() // 2,
                 g.center().y() - dlg.height() // 2)
        dlg.exec_()
        self.dock.sync_toggles()

    def shutdown(self, mins):
        if schedule_shutdown(mins):
            self.notify("定时关机",
                        "已设置 %d 分钟后关机" % mins if mins else "已取消定时关机")

    def notify(self, title, msg):
        try:
            self.tray.showMessage(title, msg, QSystemTrayIcon.Information, 4000)
        except Exception:
            pass

    def hide_all(self):
        self.search.hide()
        self.launch_panel.hide()
        self.dock.hide()
        self.boxes.set_dock_visible(False)
        self._editor_was_visible = self.editor.isVisible()
        self.editor.hide()
        self._ai_was_visible = self.ai_chat.isVisible()
        self._ai_was_minimized = self.ai_chat.isMinimized()
        self.ai_chat.hide()
        self._mail_was_visible = self.mail.isVisible()
        self._mail_was_minimized = self.mail.isMinimized()
        self.mail.hide()
        if self.eye.is_on():
            self.eye.hide()

    def show_all(self):
        if config.get("eye_care", {}).get("enabled", False):
            self.eye.set_enabled(True)
        if getattr(self, "_editor_was_visible", False):
            self.editor.show()
        if getattr(self, "_ai_was_visible", False):
            if getattr(self, "_ai_was_minimized", False):
                self.ai_chat.showMinimized()
            else:
                self.ai_chat.show()
        if getattr(self, "_mail_was_visible", False):
            if getattr(self, "_mail_was_minimized", False):
                self.mail.showMinimized()
            else:
                self.mail.show()
        if self.act_dock.isChecked():
            self.dock.show()
            self.boxes.set_dock_visible(True)

    def quit(self):
        try:
            config.data["dock_pos"] = [self.dock.x(), self.dock.y()]
        except Exception:
            pass
        try:
            self.editor._persist()
        except Exception:
            pass
        try:
            self.ai_chat.shutdown()
        except Exception:
            pass
        try:
            self.mail.shutdown()
        except Exception:
            pass
        try:
            from modules.quick_launch import shutdown_scan_workers
            shutdown_scan_workers()
        except Exception:
            pass
        # 真正退出（非在线更新）时：把抽屉里的文件还原回桌面，并确保
        # 桌面图标可见，避免退出后桌面上“什么都看不到”。
        if not getattr(self, "_updating", False):
            try:
                from modules import organize as org
                org.restore_to_desktop()
            except Exception:
                pass
            try:
                win_api.ensure_desktop_icons(True)
            except Exception:
                pass
        config.save()
        self.qapp.quit()
