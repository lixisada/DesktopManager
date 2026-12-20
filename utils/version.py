# -*- coding: utf-8 -*-
"""版本与更新源的唯一来源。

发布脚本（scripts/release.py）会直接读取这里的 APP_VERSION 生成安装包与版本清单，
所以升级版本号时只改这一处。
"""

APP_ID = "DesktopManager"
APP_NAME = "桌面管家"
APP_VERSION = "3.1.1"

# GitHub 仓库作为备用更新源与发布记录；安装包与清单已同步到国内 OSS。
# 仓库地址形如 "owner/repo"，留空表示尚未配置。
# 也可以在 config.json 的 update.github_repo、或环境变量 DESKTOPMANAGER_UPDATE_REPO 中覆盖。
DEFAULT_GITHUB_REPO = "lixisada/DesktopManager"

# 国内下载源：阿里云 OSS（cn-chengdu）。清单与各版本产物都放在 DesktopManager/ 前缀下。
# 后续切换到 CDN 自定义域名时只需替换此地址；客户端清单中的资源 URL 仍带 GitHub 备用地址。
DEFAULT_CDN_BASE = "https://leeagent-desktopmanager-20261220.oss-cn-chengdu.aliyuncs.com/DesktopManager"

# 更新清单直链：优先走 OSS，失败时客户端自动回退 GitHub Releases API。
# 也可在 config.json 的 update.manifest_url 或环境变量 DESKTOPMANAGER_UPDATE_MANIFEST 中覆盖。
DEFAULT_MANIFEST_URL = DEFAULT_CDN_BASE + "/version.json"

# 更新清单文件名（作为 Release 资产上传，客户端据此校验安装包 sha256）
MANIFEST_ASSET_NAME = "version.json"
