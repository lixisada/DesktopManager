# -*- coding: utf-8 -*-
"""在线更新界面与调度：检查版本 → 下载安装包 → 静默安装 → 重启应用。

失败时保留当前版本并提示原因，安装包留在本地可手动运行；
安装器自身也会在写入失败时回退到旧版本。
"""
import os
import threading

from PyQt5.QtCore import Qt, QThread, QTimer, pyqtSignal
from PyQt5.QtWidgets import (QWidget, QLabel, QPushButton, QVBoxLayout,
                             QHBoxLayout, QProgressBar, QTextBrowser,
                             QApplication)

from utils import theme, win_api, updater
from utils.version import APP_VERSION


def _mb(n):
    return "%.1f MB" % (n / 1024.0 / 1024.0)


class _CheckWorker(QThread):
    ok = pyqtSignal(object)
    fail = pyqtSignal(str)

    def __init__(self, cfg):
        super().__init__()
        self.cfg = dict(cfg or {})

    def run(self):
        try:
            self.ok.emit(updater.fetch_manifest(self.cfg))
        except Exception as e:
            self.fail.emit(str(e))


class _DownloadWorker(QThread):
    progress = pyqtSignal(int, int)
    ok = pyqtSignal(object)
    fail = pyqtSignal(str)
    cancelled = pyqtSignal()

    def __init__(self, manifest):
        super().__init__()
        self.manifest = manifest
        self._cancel = threading.Event()

    def cancel(self):
        self._cancel.set()

    def run(self):
        try:
            result = updater.prepare_update(
                self.manifest,
                progress=lambda d, t: self.progress.emit(d, t),
                cancel=self._cancel)
            self.ok.emit(result)
        except updater.UpdateCancelled:
            self.cancelled.emit()
        except Exception as e:
            self.fail.emit(str(e))


class UpdateDialog(QWidget):
    """无边框更新面板：检查中 / 发现新版本 / 下载中 / 安装中 / 失败。"""

    def __init__(self, manager):
        super().__init__()
        self.manager = manager
        self.mode = ""
        self.setWindowFlags(Qt.Dialog | Qt.FramelessWindowHint |
                            Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setFixedWidth(500)
        self.setStyleSheet("QLabel{background:transparent;}")

        v = QVBoxLayout(self)
        v.setContentsMargins(20, 16, 20, 16)
        v.setSpacing(10)

        head = QHBoxLayout()
        head.setSpacing(8)
        self.lb_title = QLabel("检查更新")
        self.lb_title.setStyleSheet("font-size:13pt;font-weight:600;color:%s;"
                                    % theme.TEXT)
        head.addWidget(self.lb_title)
        head.addStretch()
        close = QPushButton("✕")
        close.setFixedSize(26, 24)
        close.setCursor(Qt.PointingHandCursor)
        close.setToolTip("关闭")
        close.setStyleSheet(
            "QPushButton{background:transparent;border:none;color:%s;"
            "font-size:11pt;padding:0;}"
            "QPushButton:hover{background:%s;color:%s;}"
            % (theme.TEXT_SEC, theme.BG_HOVER, theme.TEXT))
        close.clicked.connect(self.close)
        head.addWidget(close)
        v.addLayout(head)

        self.lb_info = QLabel("")
        self.lb_info.setWordWrap(True)
        self.lb_info.setStyleSheet("color:%s;font-size:9pt;" % theme.TEXT_SEC)
        v.addWidget(self.lb_info)

        self.notes = QTextBrowser()
        self.notes.setFixedHeight(170)
        self.notes.setOpenExternalLinks(True)
        self.notes.setStyleSheet(
            "QTextBrowser{background:%s;border:1px solid %s;color:%s;"
            "font-size:9pt;padding:6px;}"
            % (theme.BG_INPUT, theme.BORDER, theme.TEXT))
        v.addWidget(self.notes)

        self.bar = QProgressBar()
        self.bar.setFixedHeight(6)
        self.bar.setTextVisible(False)
        self.bar.setStyleSheet(
            "QProgressBar{background:%s;border:none;}"
            "QProgressBar::chunk{background:%s;}"
            % (theme.BG_HOVER, theme.ACCENT))
        v.addWidget(self.bar)

        self.lb_status = QLabel("")
        self.lb_status.setWordWrap(True)
        self.lb_status.setStyleSheet("color:%s;font-size:8.5pt;"
                                     % theme.TEXT_SEC)
        v.addWidget(self.lb_status)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.btn_page = QPushButton("手动下载")
        self.btn_page.setObjectName("ghost")
        self.btn_page.setFixedHeight(29)
        self.btn_page.setCursor(Qt.PointingHandCursor)
        self.btn_page.clicked.connect(self.manager.open_download_page)

        self.btn_skip = QPushButton("跳过此版本")
        self.btn_skip.setObjectName("ghost")
        self.btn_skip.setFixedHeight(29)
        self.btn_skip.setCursor(Qt.PointingHandCursor)
        self.btn_skip.clicked.connect(self.manager.ignore_version)

        self.btn_later = QPushButton("稍后")
        self.btn_later.setObjectName("ghost")
        self.btn_later.setFixedHeight(29)
        self.btn_later.setCursor(Qt.PointingHandCursor)
        self.btn_later.clicked.connect(self.close)

        self.btn_action = QPushButton("立即更新")
        self.btn_action.setObjectName("primary")
        self.btn_action.setFixedHeight(29)
        self.btn_action.setMinimumWidth(88)
        self.btn_action.setCursor(Qt.PointingHandCursor)
        self.btn_action.clicked.connect(self.manager.on_action_clicked)

        row.addWidget(self.btn_page)
        row.addStretch()
        row.addWidget(self.btn_skip)
        row.addWidget(self.btn_later)
        row.addWidget(self.btn_action)
        v.addLayout(row)

        for b in (self.btn_page, self.btn_skip, self.btn_later, self.btn_action):
            b.hide()

    # ---------------------------------------------------------------- 绘制
    def paintEvent(self, e):
        from PyQt5.QtGui import QPainter
        p = QPainter(self)
        theme.draw_panel(p, self.rect())

    def center_show(self):
        self.layout().activate()
        self.adjustSize()
        scr = QApplication.primaryScreen().availableGeometry()
        self.move(scr.center().x() - self.width() // 2,
                  scr.center().y() - self.height() // 2)
        self.show()
        self.raise_()
        self.activateWindow()

    # ---------------------------------------------------------------- 状态
    def _buttons(self, page=False, skip=False, later=False, action=None):
        self.btn_page.setVisible(page)
        self.btn_skip.setVisible(skip)
        self.btn_later.setVisible(later)
        self.btn_action.setVisible(bool(action))
        if action:
            self.btn_action.setText(action)

    def show_checking(self):
        self.mode = "checking"
        self.lb_title.setText("检查更新")
        self.lb_info.setText("当前版本 v%s，正在检查新版本…" % APP_VERSION)
        self.notes.hide()
        self.bar.hide()
        self.lb_status.setText("")
        self._buttons(later=True)
        self.center_show()

    def show_latest(self):
        self.mode = "latest"
        self.lb_title.setText("已是最新版本")
        self.lb_info.setText("当前版本 v%s" % APP_VERSION)
        self.notes.hide()
        self.bar.hide()
        self.lb_status.setText("")
        self._buttons(page=bool(updater.manual_download_url(self.manager.cfg())),
                      later=True)
        self.btn_later.setText("关闭")
        self.center_show()

    def show_update(self, manifest):
        self.mode = "available"
        self.lb_title.setText("发现新版本 v%s" % manifest.get("version", ""))
        info = "当前版本 v%s　→　新版本 v%s" % (APP_VERSION,
                                          manifest.get("version", ""))
        if manifest.get("published_at"):
            info += "　·　%s" % str(manifest["published_at"])[:10]
        size = manifest.get("size") or 0
        if size:
            info += "　·　安装包 %s" % _mb(size)
        try:
            patch = updater.pick_patch(manifest)
        except Exception:
            patch = None
        if patch and patch.get("size"):
            info += "（增量补丁约 %s）" % _mb(patch["size"])
        self.lb_info.setText(info)
        notes = (manifest.get("notes") or "").strip() or "该版本暂无更新说明。"
        self.notes.show()
        if hasattr(self.notes, "setMarkdown"):
            try:
                self.notes.setMarkdown(notes)
            except Exception:
                self.notes.setPlainText(notes)
        else:
            self.notes.setPlainText(notes)
        self.bar.hide()
        self.lb_status.setText("更新过程中桌面管家会自动退出并在安装完成后重启。")
        self._buttons(page=bool(manifest.get("release_page")), skip=True,
                      later=True, action="立即更新")
        self.btn_later.setText("稍后")
        self.center_show()

    def show_downloading(self):
        self.mode = "downloading"
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.show()
        self.lb_status.setText("正在下载更新包…")
        self._buttons(action="取消")
        self.center_show()

    def set_progress(self, done, total):
        if total > 0:
            self.bar.setRange(0, 100)
            self.bar.setValue(min(100, int(done * 100 / total)))
            self.lb_status.setText("正在下载更新包… %s / %s（%d%%）"
                                   % (_mb(done), _mb(total),
                                      int(done * 100 / total)))
        else:
            self.bar.setRange(0, 0)
            self.lb_status.setText("正在下载更新包… %s" % _mb(done))

    def show_installing(self, kind="安装包"):
        self.mode = "installing"
        self.bar.setRange(0, 0)
        self.bar.show()
        if kind == "增量补丁":
            self.lb_status.setText("增量补丁已下载并校验完成，正在启动补丁安装程序…"
                                   "桌面管家即将退出，安装完成后会自动重启。")
        else:
            self.lb_status.setText("安装包已下载并校验完成，正在启动安装程序…"
                                   "桌面管家即将退出，安装完成后会自动重启。")
        self._buttons()

    def show_error(self, msg):
        self.mode = "error"
        self.lb_title.setText("更新未完成")
        self.lb_info.setText("当前版本 v%s 仍可正常使用。" % APP_VERSION)
        self.notes.show()
        self.notes.setPlainText(msg)
        self.bar.hide()
        self.lb_status.setText("可以稍后重试，或手动下载安装包覆盖安装。")
        self._buttons(page=bool(updater.manual_download_url(self.manager.cfg())),
                      later=True, action="重试")
        self.btn_later.setText("关闭")
        self.center_show()


class UpdateManager:
    def __init__(self, app):
        self.app = app
        self.config = app.config
        self.dialog = None
        self.manifest = None
        self._check_worker = None
        self._dl_worker = None
        self._interactive = False
        self._downloaded_path = ""
        self._prepared = None

    def cfg(self):
        return dict(self.config.get("update") or {})

    def _ensure_dialog(self):
        if self.dialog is None:
            self.dialog = UpdateDialog(self)
        return self.dialog

    # ---------------------------------------------------------------- 检查
    def schedule_startup_check(self, delay_ms=8000):
        QTimer.singleShot(delay_ms, self.check_quietly)

    def check_quietly(self):
        src = updater.resolve_source(self.cfg())
        if not (src["repo"] or src["manifest_url"]):
            return      # 未配置更新源，不做后台检查
        if not updater.should_auto_check(self.cfg()):
            return
        self._interactive = False
        self._start_check()

    def check_manually(self):
        self._interactive = True
        self._ensure_dialog().show_checking()
        self._start_check()

    def _start_check(self):
        if self._check_worker is not None and self._check_worker.isRunning():
            return
        self._check_worker = _CheckWorker(self.cfg())
        self._check_worker.ok.connect(self._on_checked)
        self._check_worker.fail.connect(self._on_check_failed)
        self._check_worker.start()

    def _on_checked(self, manifest):
        updater.mark_checked(self.config)
        interactive = self._interactive
        self._interactive = False
        if not manifest:
            if interactive and self.dialog is not None:
                self.dialog.show_latest()
            return
        if not updater.is_newer(manifest.get("version")):
            if interactive and self.dialog is not None:
                self.dialog.show_latest()
            return
        self.manifest = manifest
        version = manifest.get("version", "")
        self.app.set_update_hint("升级到 v%s…" % version)
        if interactive and self.dialog is not None:
            self.dialog.show_update(manifest)
            return
        if version == self.cfg().get("ignored_version"):
            return
        self.app.notify("发现新版本 v%s" % version,
                        "点击托盘菜单「升级到 v%s…」即可更新" % version)

    def _on_check_failed(self, msg):
        updater.log("检查更新失败：%s" % msg)
        if self.dialog is not None and self.dialog.isVisible():
            self.dialog.show_error("检查更新失败：%s" % msg)

    # ---------------------------------------------------------------- 交互
    def on_update_action(self):
        """托盘菜单「检查更新 / 升级到 vX」入口。"""
        if self.manifest and updater.is_newer(self.manifest.get("version")):
            self._ensure_dialog().show_update(self.manifest)
        else:
            self.check_manually()

    def on_action_clicked(self):
        dlg = self.dialog
        if dlg is None:
            return
        if dlg.mode == "downloading":
            if self._dl_worker is not None:
                self._dl_worker.cancel()
            return
        if dlg.mode == "error" and self._downloaded_path and \
                os.path.isfile(self._downloaded_path):
            target = self._prepared or {"kind": "installer",
                                        "path": self._downloaded_path}
            self._install(target)
            return
        self.start_download()

    def ignore_version(self):
        if not self.manifest:
            self.close_dialog()
            return
        upd = self.config.get("update")
        upd["ignored_version"] = self.manifest.get("version", "")
        self.config.save()
        self.app.set_update_hint(None)
        self.close_dialog()

    def close_dialog(self):
        if self.dialog is not None:
            self.dialog.close()

    def open_download_page(self):
        url = ""
        if self.manifest:
            url = self.manifest.get("release_page") or ""
        url = url or updater.manual_download_url(self.cfg())
        if url:
            win_api.launch(url)

    # ---------------------------------------------------------------- 下载
    def start_download(self):
        if not self.manifest:
            self.check_manually()
            return
        self._downloaded_path = ""
        self._prepared = None
        self._ensure_dialog().show_downloading()
        self._dl_worker = _DownloadWorker(self.manifest)
        self._dl_worker.progress.connect(self._on_progress)
        self._dl_worker.ok.connect(self._on_downloaded)
        self._dl_worker.fail.connect(self._on_download_failed)
        self._dl_worker.cancelled.connect(self._on_download_cancelled)
        self._dl_worker.start()

    def _on_progress(self, done, total):
        if self.dialog is not None:
            self.dialog.set_progress(done, total)

    def _on_downloaded(self, result):
        self._prepared = result
        path = result.get("path", "") if isinstance(result, dict) else str(result or "")
        self._downloaded_path = path
        kind = result.get("kind", "installer") if isinstance(result, dict) else "installer"
        updater.log("%s准备就绪：%s"
                    % ("增量补丁" if kind == "patch" else "安装包", path))
        self._ensure_dialog().show_installing(
            "增量补丁" if kind == "patch" else "安装包")
        QTimer.singleShot(600, lambda: self._install(result))

    def _on_download_failed(self, msg):
        updater.log("下载更新失败：%s" % msg)
        self._downloaded_path = ""
        self._prepared = None
        if self.dialog is not None:
            self.dialog.show_error("下载或校验失败：%s" % msg)

    def _on_download_cancelled(self):
        if self.dialog is not None and self.manifest:
            self.dialog.show_update(self.manifest)

    def _install(self, prepared):
        kind = prepared.get("kind", "installer") if isinstance(prepared, dict) else "installer"
        path = prepared.get("path", "") if isinstance(prepared, dict) else str(prepared or "")
        if not updater.is_frozen():
            if self.dialog is not None:
                self.dialog.show_error("当前为源码运行模式，在线更新只在安装版中生效。"
                                       "\n更新文件已保存到：%s" % path)
            return
        try:
            if kind == "patch":
                updater.launch_patch(path)
            else:
                updater.launch_installer(path)
        except updater.UpdateError as e:
            updater.log("启动更新程序失败：%s" % e)
            if self.dialog is not None:
                self.dialog.show_error("%s\n\n更新文件已保存到：%s\n可手动安装。"
                                       % (e, path))
            return
        self.app.quit_for_update()
