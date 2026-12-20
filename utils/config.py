# -*- coding: utf-8 -*-
"""配置管理：所有用户设置、快捷方式、便签数据持久化到 JSON。"""
import os
import json
import copy
from PyQt5.QtCore import QObject, pyqtSignal

CONFIG_DIR = os.path.join(
    os.environ.get("APPDATA", os.path.expanduser("~")), "DesktopManager"
)
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")

DEFAULT_CONFIG = {
    "first_run": True,
    "skin": "thinkpad",
    "rounded": False,
    "day_night": {
        "enabled": False,
        "day_start": "07:00",
        "day_end": "19:00",
        "night_start": "19:00",
        "night_end": "07:00",
    },
    "quick_launch": {
        "items": [],   # {name, path}
    },
    "dock_features": [],   # 用户自定义添加到工具条的推荐功能 id 列表
    "dock_auto_hide": False,  # 工具条贴靠屏幕顶端时自动隐藏
    "dock_locked": False,     # 锁定工具条（固定显示，不自动隐藏）
    "opacity": 1.0,        # 软件整体窗口透明度 0.35 ~ 1.0
    "weather": {
        "city": "",        # 留空则按网络出口自动定位
        "refresh_min": 30,
    },
    "eye_care": {
        "enabled": False,
        "color": "#FFB347",
        "opacity": 0.22,
    },
    "rest_reminder": {
        "enabled": False,
        "interval_min": 45,
    },
    "ai": {
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "system_prompt": "",
        "temperature": 0.7,
        "max_tokens": 2048,
        "web_search": True,
    },
    "mail": {
        "accounts": [],
        "active_id": "",
        "poll_interval_min": 2,
    },
    "update": {
        "enabled": True,
        "check_on_start": True,
        "check_interval_hours": 24,
        "channel": "stable",      # stable / beta
        "github_repo": "",        # 形如 owner/repo，留空则用 utils/version.py 的默认值
        "manifest_url": "",       # 可选：直链 version.json
        "last_check": 0,          # 上次检查时间戳（秒）
        "ignored_version": "",    # 用户点了“跳过此版本”
    },
}


def _deep_merge(base, override):
    for k, v in override.items():
        if isinstance(v, dict) and isinstance(base.get(k), dict):
            _deep_merge(base[k], v)
        else:
            base[k] = v
    return base


class Config(QObject):
    changed = pyqtSignal()

    def __init__(self):
        super().__init__()
        os.makedirs(CONFIG_DIR, exist_ok=True)
        self.data = self._load()

    def _load(self):
        data = copy.deepcopy(DEFAULT_CONFIG)
        if os.path.exists(CONFIG_FILE):
            try:
                with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                    saved = json.load(f)
                _deep_merge(data, saved)
            except Exception:
                pass
        return data

    def save(self, notify=True):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        tmp = CONFIG_FILE + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, CONFIG_FILE)
        except Exception:
            pass
        if notify:
            self.changed.emit()

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value
        self.save()

config = Config()
