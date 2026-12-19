# -*- coding: utf-8 -*-
"""万年历弹窗：农历、节气、传统/公历节日、法定节假日与重要纪念日。"""
import datetime

from PyQt5.QtCore import Qt, QRect
from PyQt5.QtGui import QPainter, QColor, QPen, QFont, QFontMetrics
from PyQt5.QtWidgets import (QDialog, QWidget, QVBoxLayout, QHBoxLayout,
                             QGridLayout, QLabel, QPushButton, QSpinBox,
                             QSizePolicy)

from utils import theme

try:
    from lunar_python import Solar as _LunarSolar
    from lunar_python.util import HolidayUtil as _HolidayUtil
except Exception:  # pragma: no cover
    _LunarSolar = None
    _HolidayUtil = None

# 重要纪念日 / 固定日期（月-日 -> [(完整名称, 格子短名)]）
ANNIVERSARIES = {
    "01-01": [("元旦", "元旦")],
    "03-05": [("学雷锋纪念日", "学雷锋")],
    "03-08": [("国际妇女节", "妇女节")],
    "03-12": [("植树节", "植树节")],
    "05-04": [("五四青年节", "青年节")],
    "05-12": [("全国防灾减灾日（汶川地震纪念）", "防灾日")],
    "06-01": [("六一儿童节", "儿童节")],
    "07-01": [("建党节 · 香港回归纪念日", "建党节")],
    "08-01": [("八一建军节", "建军节")],
    "09-03": [("中国人民抗日战争胜利纪念日", "抗战胜利")],
    "09-10": [("教师节", "教师节")],
    "09-18": [("九一八事变纪念日", "九一八")],
    "10-01": [("国庆节", "国庆节")],
    "12-04": [("国家宪法日", "宪法日")],
    "12-13": [("南京大屠杀死难者国家公祭日", "国家公祭")],
    "12-20": [("澳门回归纪念日", "澳门回归")],
}

WEEKDAYS = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]


def _fmt_info(d):
    """返回指定日期的农历 / 节气 / 节日 / 节假日 / 重要日期信息。"""
    if isinstance(d, datetime.datetime):
        d = d.date()
    elif hasattr(d, "toPyDate"):
        d = d.toPyDate()
    y, m, dd = d.year, d.month, d.day
    key = "%02d-%02d" % (m, dd)
    out = {
        "date": d,
        "weekday": WEEKDAYS[d.weekday()],
        "lunar": "",
        "lunar_month": "",
        "lunar_day": "",
        "lunar_full": "",
        "ganzhi": "",
        "zodiac": "",
        "jieqi": "",
        "festivals": [],
        "anniversaries": [a[0] for a in ANNIVERSARIES.get(key, [])],
        "anniversary_short": [a[1] for a in ANNIVERSARIES.get(key, [])],
        "holiday": None,
        "cell_label": "",
        "special": False,
    }
    if _LunarSolar is not None:
        try:
            solar = _LunarSolar.fromYmd(y, m, dd)
            lunar = solar.getLunar()
            lm = lunar.getMonthInChinese()
            ld = lunar.getDayInChinese()
            out["lunar"] = ld
            out["lunar_month"] = lm + "月"
            out["lunar_day"] = ld
            out["lunar_full"] = "%s年 %s%s" % (
                _safe(lunar.getYearInGanZhi, ""), lm + "月", ld)
            gz = _safe(lunar.getYearInGanZhi, "")
            out["ganzhi"] = gz
            out["zodiac"] = _safe(lunar.getYearShengXiao, "")
            out["jieqi"] = _safe(lunar.getJieQi, "")
            fests = []
            for f in (_safe(lunar.getFestivals, []) or []) + \
                    (_safe(solar.getFestivals, []) or []):
                if f and f not in fests:
                    fests.append(f)
            out["festivals"] = fests
        except Exception:
            pass
    if _HolidayUtil is not None:
        try:
            h = _HolidayUtil.getHoliday(y, m, dd)
            if h is not None:
                name = _safe(h.getName, "") or ""
                work = bool(_safe(h.isWork, False))
                out["holiday"] = {
                    "name": name,
                    "off": not work,
                    "work": work,
                    "badge": "班" if work else "休",
                }
        except Exception:
            pass

    # 格子内第二行短标签：节假日 > 重要纪念日/节日 > 节气 > 农历日
    label = ""
    if out["holiday"]:
        hname = out["holiday"]["name"]
        if hname.endswith("节") and len(hname) > 2:
            hname = hname[:-1]
        if len(hname) <= 4:
            label = hname
    if not label and out["anniversary_short"]:
        label = out["anniversary_short"][0]
    if not label and out["festivals"]:
        for f in out["festivals"]:
            short = f.replace("节", "")
            if len(short) <= 4:
                label = short
                break
        if not label:
            label = out["festivals"][0][:4]
    if not label and out["jieqi"]:
        label = out["jieqi"]
    if not label:
        if d.day == 1 and out["lunar_month"]:
            label = out["lunar_month"]
        else:
            label = out["lunar"] or out["lunar_day"]
    out["cell_label"] = label
    out["special"] = bool(
        out["holiday"] or out["anniversaries"] or out["festivals"] or out["jieqi"])
    return out


def _safe(fn, default):
    try:
        v = fn()
        return default if v is None else v
    except Exception:
        return default


def detail_lines(info):
    """生成底部详情区的多行文字。"""
    d = info["date"]
    line1 = "%04d-%02d-%02d  %s" % (d.year, d.month, d.day, info["weekday"])
    lunar_bits = []
    if info.get("ganzhi"):
        lunar_bits.append(info["ganzhi"] + "年")
    if info.get("zodiac"):
        lunar_bits.append(info["zodiac"] + "年")
    if info.get("lunar_month"):
        lunar_bits.append(info["lunar_month"] + info["lunar_day"])
    if lunar_bits:
        line1 += "  ·  农历" + " ".join(lunar_bits)
    tags = []
    h = info.get("holiday")
    if h:
        if h["work"]:
            tags.append("调休上班：%s" % (h["name"] or ""))
        else:
            tags.append("法定节假日：%s（休）" % (h["name"] or ""))
    if info.get("jieqi"):
        tags.append("节气：%s" % info["jieqi"])
    if info.get("festivals"):
        tags.append("节日：" + "、".join(info["festivals"]))
    if info.get("anniversaries"):
        # 已作为节日/法定节假日展示的名称不重复列出
        shown = set(info.get("festivals") or [])
        hname = (info.get("holiday") or {}).get("name") or ""
        if hname:
            shown.add(hname)
        extra = [a for a in info["anniversaries"]
                 if a not in shown and a.replace("节", "") not in shown]
        if extra:
            tags.append("重要日期：" + "、".join(extra))
    line2 = "  ·  ".join(tags) if tags else "无特殊节日 / 节假日"
    return line1, line2


def _tooltip_text(info):
    l1, l2 = detail_lines(info)
    return l1 + "\n" + l2


class _DayCell(QWidget):
    def __init__(self, dialog):
        super().__init__()
        self.dialog = dialog
        self.date = None
        self.in_month = True
        self.selected = False
        self.today = False
        self.info = None
        self._hover = False
        self.setMouseTracking(True)
        self.setMinimumHeight(46)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)

    def set_date(self, d, in_month, selected, today):
        self.date = d
        self.in_month = in_month
        self.selected = selected
        self.today = today
        self.info = _fmt_info(d)
        self.setToolTip(_tooltip_text(self.info))
        self.update()

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.date is not None:
            self.dialog._pick_date(self.date)

    def paintEvent(self, e):
        if self.info is None:
            return
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, False)
        r = self.rect()
        sel = self.selected
        if sel:
            p.fillRect(r, QColor(theme.ACCENT))
        elif self._hover and self.in_month:
            p.fillRect(r, QColor(theme.BG_HOVER))
        elif self.in_month:
            p.fillRect(r, QColor(theme.BG_INPUT))
        else:
            p.fillRect(r, QColor(theme.BG_PANEL))

        # 今日/选中边框
        if sel:
            p.setPen(QPen(QColor(theme.ACCENT_HOVER), 1))
            p.drawRect(r.adjusted(0, 0, -1, -1))
        elif self.today:
            p.setPen(QPen(QColor(theme.ACCENT), 1))
            p.drawRect(r.adjusted(0, 0, -1, -1))
        elif self.in_month:
            p.setPen(QPen(QColor(theme.BORDER), 1))
            p.drawRect(r.adjusted(0, 0, -1, -1))

        d = self.date
        weekend = d.weekday() >= 5
        if sel:
            num_color = "#ffffff"
            sub_color = QColor(255, 255, 255, 220)
        elif not self.in_month:
            num_color = theme.TEXT_DISABLED
            sub_color = QColor(theme.TEXT_DISABLED)
        else:
            num_color = "#e06c75" if weekend else theme.TEXT
            if self.today and not weekend:
                num_color = theme.ACCENT
            sub_color = (QColor("#f08a92") if weekend and self.info.get("special")
                         else QColor(theme.ACCENT if self.info.get("special")
                                     else theme.TEXT_SEC))

        # 公历日期
        f_num = QFont(theme.FONT)
        f_num.setPointSizeF(10.0)
        f_num.setBold(True)
        p.setFont(f_num)
        p.setPen(QColor(num_color))
        p.drawText(QRect(r.left() + 6, r.top() + 3, r.width() - 10, 18),
                   Qt.AlignLeft | Qt.AlignVCenter, str(d.day))

        # 休/班角标
        h = self.info.get("holiday")
        if h and self.in_month:
            badge = h["badge"]
            bw, bh = 15, 14
            br = QRect(r.right() - bw - 3, r.top() + 3, bw, bh)
            p.fillRect(br, QColor("#c94a4a" if h["off"] else "#b07a22"))
            f_b = QFont(theme.FONT)
            f_b.setPointSizeF(6.5)
            f_b.setBold(True)
            p.setFont(f_b)
            p.setPen(QColor("#ffffff"))
            p.drawText(br, Qt.AlignCenter, badge)

        # 农历/节日/节气/重要日期短标签
        label = self.info.get("cell_label") or ""
        if label:
            f_sub = QFont(theme.FONT)
            f_sub.setPointSizeF(6.5)
            f_sub.setBold(bool(self.info.get("special")) and not sel)
            p.setFont(f_sub)
            fm = QFontMetrics(f_sub)
            text = fm.elidedText(label, Qt.ElideRight, max(10, r.width() - 4))
            p.setPen(sub_color)
            p.drawText(QRect(r.left() + 2, r.bottom() - 15, r.width() - 4, 13),
                       Qt.AlignLeft | Qt.AlignVCenter, text)
        p.end()


class LunarCalendarDialog(theme.DragMixin, QDialog):
    """自绘万年历（农历 + 节气 + 节假日 + 重要纪念日）。"""
    resizable = False

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("万年历")
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint |
                            Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedSize(438, 540)

        today = datetime.date.today()
        self._today = today
        self._view_year = today.year
        self._view_month = today.month
        self._selected = today

        v = QVBoxLayout(self)
        v.setContentsMargins(14, 12, 14, 12)
        v.setSpacing(8)

        # 标题栏
        head = QHBoxLayout()
        head.setSpacing(6)
        bar = QWidget()
        bar.setFixedSize(3, 15)
        bar.setStyleSheet("background:%s;" % theme.ACCENT)
        head.addWidget(bar)
        title = QLabel("万年历")
        title.setStyleSheet("color:%s;font-family:'%s';font-size:10.5pt;"
                            "font-weight:600;background:transparent;"
                            % (theme.TEXT, theme.FONT))
        head.addWidget(title)
        head.addStretch()
        close = QPushButton("✕")
        close.setFixedSize(24, 22)
        close.setCursor(Qt.PointingHandCursor)
        close.setStyleSheet(
            "QPushButton{background:transparent;color:%s;border:none;"
            "font-size:10pt;padding:0;}"
            "QPushButton:hover{background:%s;color:%s;}"
            % (theme.TEXT_SEC, theme.BG_HOVER, theme.TEXT))
        close.clicked.connect(self.hide)
        head.addWidget(close)
        v.addLayout(head)

        # 年月导航
        nav = QHBoxLayout()
        nav.setSpacing(4)
        nav_qss = (
            "QPushButton{background:%s;color:%s;border:1px solid %s;"
            "border-radius:%s;padding:2px 8px;font-size:9pt;}"
            "QPushButton:hover{color:%s;border-color:%s;background:%s;}"
            % (theme.BG_CARD, theme.TEXT_SEC, theme.BORDER, theme.RADIUS,
               theme.TEXT, theme.ACCENT, theme.BG_HOVER))
        spin_qss = (
            "QSpinBox{background:%s;color:%s;border:1px solid %s;"
            "border-radius:%s;padding:2px 4px;font-family:'%s';font-size:9pt;}"
            % (theme.BG_INPUT, theme.TEXT, theme.BORDER, theme.RADIUS,
               theme.FONT_MONO))

        self.btn_prev = QPushButton("◀")
        self.btn_prev.setFixedSize(28, 26)
        self.btn_prev.setToolTip("上个月")
        self.btn_prev.setCursor(Qt.PointingHandCursor)
        self.btn_prev.setStyleSheet(nav_qss)
        self.btn_prev.clicked.connect(lambda: self._shift_month(-1))
        nav.addWidget(self.btn_prev)

        self.sp_year = QSpinBox()
        self.sp_year.setRange(1901, 2099)
        self.sp_year.setValue(today.year)
        self.sp_year.setButtonSymbols(QSpinBox.NoButtons)
        self.sp_year.setFixedSize(64, 26)
        self.sp_year.setStyleSheet(spin_qss)
        self.sp_year.setToolTip("可直接输入年份，或用滚轮 / 上下键切换")
        self.sp_year.valueChanged.connect(self._on_year_changed)
        nav.addWidget(self.sp_year)
        lb_y = QLabel("年")
        lb_y.setStyleSheet("color:%s;background:transparent;" % theme.TEXT_SEC)
        nav.addWidget(lb_y)

        self.sp_month = QSpinBox()
        self.sp_month.setRange(1, 12)
        self.sp_month.setValue(today.month)
        self.sp_month.setButtonSymbols(QSpinBox.NoButtons)
        self.sp_month.setFixedSize(46, 26)
        self.sp_month.setStyleSheet(spin_qss)
        self.sp_month.setToolTip("可直接输入月份，或用滚轮 / 上下键切换")
        self.sp_month.valueChanged.connect(self._on_month_changed)
        nav.addWidget(self.sp_month)
        lb_m = QLabel("月")
        lb_m.setStyleSheet("color:%s;background:transparent;" % theme.TEXT_SEC)
        nav.addWidget(lb_m)

        self.btn_next = QPushButton("▶")
        self.btn_next.setFixedSize(28, 26)
        self.btn_next.setToolTip("下个月")
        self.btn_next.setCursor(Qt.PointingHandCursor)
        self.btn_next.setStyleSheet(nav_qss)
        self.btn_next.clicked.connect(lambda: self._shift_month(1))
        nav.addWidget(self.btn_next)
        nav.addStretch()

        btn_today = QPushButton("今天")
        btn_today.setFixedHeight(26)
        btn_today.setCursor(Qt.PointingHandCursor)
        btn_today.setStyleSheet(nav_qss)
        btn_today.clicked.connect(self.go_today)
        nav.addWidget(btn_today)
        v.addLayout(nav)

        # 星期表头：周一 ~ 周日
        wk = QWidget()
        wk.setFixedHeight(24)
        wk.setStyleSheet("background:%s;border:none;" % theme.BG_PANEL)
        wl = QHBoxLayout(wk)
        wl.setContentsMargins(0, 0, 0, 0)
        wl.setSpacing(2)
        for i, name in enumerate(WEEKDAYS):
            lb = QLabel(name)
            lb.setAlignment(Qt.AlignCenter)
            color = "#e06c75" if i >= 5 else theme.TEXT_SEC
            lb.setStyleSheet("color:%s;font-family:'%s';font-size:8.5pt;"
                             "font-weight:600;background:transparent;"
                             % (color, theme.FONT))
            wl.addWidget(lb, 1)
        v.addWidget(wk)

        # 日历格子 6×7
        grid_w = QWidget()
        grid_w.setStyleSheet("background:transparent;border:none;")
        self.grid = QGridLayout(grid_w)
        self.grid.setContentsMargins(0, 0, 0, 0)
        self.grid.setSpacing(2)
        self.cells = []
        for i in range(42):
            cell = _DayCell(self)
            self.grid.addWidget(cell, i // 7, i % 7)
            self.cells.append(cell)
        v.addWidget(grid_w, 1)

        # 底部详情
        detail = QWidget()
        detail.setStyleSheet(
            "background:%s;border:1px solid %s;" % (theme.BG_CARD, theme.BORDER))
        dl = QVBoxLayout(detail)
        dl.setContentsMargins(9, 6, 9, 6)
        dl.setSpacing(2)
        self.lb_detail1 = QLabel("")
        self.lb_detail1.setStyleSheet(
            "color:%s;font-family:'%s';font-size:8.5pt;"
            "background:transparent;border:none;" % (theme.TEXT, theme.FONT))
        self.lb_detail2 = QLabel("")
        self.lb_detail2.setWordWrap(True)
        self.lb_detail2.setStyleSheet(
            "color:%s;font-family:'%s';font-size:8pt;"
            "background:transparent;border:none;" % (theme.TEXT_SEC, theme.FONT))
        dl.addWidget(self.lb_detail1)
        dl.addWidget(self.lb_detail2)
        v.addWidget(detail)

        self._refresh_grid()

    # ---- 数据 / 交互 ----
    def _refresh_grid(self):
        y, m = self._view_year, self._view_month
        first = datetime.date(y, m, 1)
        start = first - datetime.timedelta(days=first.weekday())
        for i, cell in enumerate(self.cells):
            d = start + datetime.timedelta(days=i)
            cell.set_date(d, d.month == m, d == self._selected,
                          d == self._today)
        self._update_detail()

    def _update_detail(self):
        info = _fmt_info(self._selected)
        l1, l2 = detail_lines(info)
        self.lb_detail1.setText(l1)
        self.lb_detail2.setText(l2)
        self.lb_detail2.setToolTip(l2)

    def _pick_date(self, d):
        self._selected = d
        self._refresh_grid()

    def _set_view(self, y, m):
        y = max(1901, min(2099, y))
        if m < 1:
            m, y = 12, y - 1
        elif m > 12:
            m, y = 1, y + 1
        self._view_year, self._view_month = y, m
        self.sp_year.blockSignals(True)
        self.sp_month.blockSignals(True)
        self.sp_year.setValue(y)
        self.sp_month.setValue(m)
        self.sp_year.blockSignals(False)
        self.sp_month.blockSignals(False)
        self._refresh_grid()

    def _shift_month(self, delta):
        total = self._view_year * 12 + (self._view_month - 1) + delta
        self._set_view(total // 12, total % 12 + 1)

    def _on_year_changed(self, val):
        self._set_view(int(val), self._view_month)

    def _on_month_changed(self, val):
        self._set_view(self._view_year, int(val))

    def go_today(self):
        today = datetime.date.today()
        self._today = today
        self._selected = today
        self._set_view(today.year, today.month)

    def reset_today(self):
        self.go_today()

    def paintEvent(self, e):
        p = QPainter(self)
        theme.draw_panel(p, self.rect())
