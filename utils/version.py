# -*- coding: utf-8 -*-
"""版本与更新源的唯一来源。

发布脚本（scripts/release.py）会直接读取这里的 APP_VERSION 生成安装包与版本清单，
所以升级版本号时只改这一处。
"""

APP_ID = "DesktopManager"
APP_NAME = "桌面管家"
APP_VERSION = "2.4.1"

# 更新源：安装包托管在 GitHub Releases。
# 仓库地址形如 "owner/repo"，留空表示尚未配置（客户端会提示“未配置更新源”）。
# 也可以在 config.json 的 update.github_repo、或环境变量 DESKTOPMANAGER_UPDATE_REPO 中覆盖。
DEFAULT_GITHUB_REPO = "lixisada/DesktopManager"

# 可选：直接指向清单文件（例如 Releases 里的 version.json）的直链。
# 配置后会优先使用该直链，不再走 GitHub API（省去 API 限流问题）。
DEFAULT_MANIFEST_URL = ""

# 更新清单文件名（作为 Release 资产上传，客户端据此校验安装包 sha256）
MANIFEST_ASSET_NAME = "version.json"
