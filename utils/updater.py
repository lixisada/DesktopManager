# -*- coding: utf-8 -*-
"""在线更新核心逻辑：检查版本清单 → 下载安装包 → 静默安装 → 重启。

不依赖 Qt，方便单独验证：

    python -m utils.updater --check
    python -m utils.updater --check --repo owner/repo
    python -m utils.updater --check --manifest https://example.com/version.json
"""
import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import time
import urllib.error
import urllib.request
import zipfile

from utils.version import (APP_ID, APP_VERSION, DEFAULT_GITHUB_REPO,
                           DEFAULT_MANIFEST_URL, MANIFEST_ASSET_NAME)

USER_AGENT = "%s/%s (Windows)" % (APP_ID, APP_VERSION)
GITHUB_API = "https://api.github.com"
HTTP_TIMEOUT = 20
CHUNK = 64 * 1024
LOG_MAX_BYTES = 1024 * 1024
PATCH_FORMAT = 1
PATCHER_ASSET_NAME = "DesktopManagerPatch.exe"


class UpdateError(Exception):
    """可直接展示给用户的错误（消息本身就是提示文案）。"""


class UpdateCancelled(Exception):
    pass


# ---------------------------------------------------------------- 路径 / 日志
def app_dir():
    """当前程序所在目录（打包后为安装目录，源码运行时为项目根目录）。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def data_dir():
    base = (os.environ.get("LOCALAPPDATA") or os.environ.get("APPDATA")
            or os.path.expanduser("~"))
    d = os.path.join(base, APP_ID)
    os.makedirs(d, exist_ok=True)
    return d


def update_dir():
    d = os.path.join(data_dir(), "update")
    os.makedirs(d, exist_ok=True)
    return d


def log_path():
    return os.path.join(data_dir(), "update.log")


def log(msg):
    line = "[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    try:
        p = log_path()
        if os.path.isfile(p) and os.path.getsize(p) > LOG_MAX_BYTES:
            os.replace(p, p + ".1")
        with open(p, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass
    try:
        print(line)
    except Exception:
        pass


# ---------------------------------------------------------------- 版本比较
def parse_version(text):
    nums = []
    for part in str(text or "").strip().lstrip("vV").split("."):
        m = re.match(r"\d+", part)
        if not m:
            break
        nums.append(int(m.group()))
    return tuple(nums)


def compare_version(a, b):
    va, vb = parse_version(a), parse_version(b)
    n = max(len(va), len(vb))
    va += (0,) * (n - len(va))
    vb += (0,) * (n - len(vb))
    return (va > vb) - (va < vb)


def is_newer(remote, local=None):
    return compare_version(remote, local or APP_VERSION) > 0


def is_frozen():
    return bool(getattr(sys, "frozen", False))


# ---------------------------------------------------------------- 更新源配置
def resolve_source(cfg=None):
    """合并 config.json / 环境变量 / utils/version.py 默认值。"""
    cfg = cfg or {}
    repo = (os.environ.get("DESKTOPMANAGER_UPDATE_REPO")
            or cfg.get("github_repo") or DEFAULT_GITHUB_REPO or "").strip()
    manifest_url = (os.environ.get("DESKTOPMANAGER_UPDATE_MANIFEST")
                    or cfg.get("manifest_url") or DEFAULT_MANIFEST_URL or "").strip()
    if repo.startswith("https://github.com/"):
        repo = repo[len("https://github.com/"):]
    repo = repo.strip("/")
    if repo.endswith(".git"):
        repo = repo[:-4]
    channel = str(cfg.get("channel") or "stable").strip().lower()
    return {"repo": repo, "manifest_url": manifest_url, "channel": channel}


def _http_get(url, timeout=HTTP_TIMEOUT):
    req = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "application/vnd.github+json, application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=timeout,
                                    context=ssl.create_default_context()) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise UpdateError("未找到更新清单（404），可能该版本尚未发布")
        if e.code in (403, 429):
            raise UpdateError("更新服务器访问受限（%d），请稍后再试" % e.code)
        raise UpdateError("更新服务器返回错误（HTTP %d）" % e.code)
    except urllib.error.URLError as e:
        raise UpdateError("网络连接失败：%s" % (e.reason,))
    except Exception as e:
        raise UpdateError("访问更新服务器失败：%s" % (e,))


def _loads(raw):
    try:
        return json.loads(raw.decode("utf-8-sig"))
    except Exception:
        raise UpdateError("版本清单内容不是合法的 JSON")


def _join_url(base, url):
    if not url:
        return ""
    if url.startswith("http://") or url.startswith("https://"):
        return url
    if not base:
        return url
    if url.startswith("/"):
        m = re.match(r"(https?://[^/]+)", base)
        return (m.group(1) if m else base.rstrip("/")) + url
    return base.rsplit("/", 1)[0] + "/" + url


def _fetch_release(repo, channel="stable"):
    if channel == "beta":
        url = "%s/repos/%s/releases?per_page=20" % (GITHUB_API, repo)
        releases = _loads(_http_get(url))
        if not isinstance(releases, list):
            raise UpdateError("GitHub 返回的版本列表格式不正确")
        for rel in releases:
            if not rel.get("draft"):
                return rel
        return None
    url = "%s/repos/%s/releases/latest" % (GITHUB_API, repo)
    try:
        return _loads(_http_get(url))
    except UpdateError as e:
        if "404" in str(e):
            return None   # 仓库还没有正式发布
        raise


def _pick_exe_asset(assets):
    cands = [a for a in assets
             if str(a.get("name", "")).lower().endswith(".exe")]
    if not cands:
        return None
    for a in cands:
        if "setup" in str(a.get("name", "")).lower():
            return a
    return cands[0]


def _normalize_mirrors(raw):
    """读取备用下载地址列表（mirrors / fallback_urls / mirror_urls）。"""
    items = (raw.get("mirrors") or raw.get("fallback_urls")
             or raw.get("mirror_urls") or [])
    if isinstance(items, (str, bytes)):
        items = [items]
    out = []
    for item in items or []:
        url = item.get("url") if isinstance(item, dict) else item
        url = str(url or "").strip()
        if url and url not in out:
            out.append(url)
    return out


def _normalize_asset(raw):
    name = raw.get("name") or raw.get("asset_name") or ""
    sha = (raw.get("sha256") or "").strip().lower()
    digest = (raw.get("digest") or "").strip().lower()
    if not sha and digest.startswith("sha256:"):
        sha = digest.split(":", 1)[1]
    return {
        "asset_name": name,
        "asset_url": raw.get("url") or raw.get("browser_download_url") or raw.get("download_url") or "",
        "asset_mirrors": _normalize_mirrors(raw),
        "sha256": sha,
        "size": int(raw.get("size") or raw.get("asset_size") or 0 or 0),
    }


def _abs_urls(base, urls):
    out = []
    for url in urls or []:
        full = _join_url(base, str(url or "").strip())
        if full and full not in out:
            out.append(full)
    return out


def _normalize_patches(raw, base_url=""):
    """规范化清单里的 patches（基准版本 -> 增量补丁资产）。"""
    out = {}
    if not isinstance(raw, dict):
        return out
    for key, val in raw.items():
        if not isinstance(val, dict):
            continue
        from_v = str(key or "").strip().lstrip("vV")
        if not from_v:
            continue
        info = _normalize_asset(val)
        info["asset_url"] = _join_url(base_url, info["asset_url"])
        info["asset_mirrors"] = _abs_urls(base_url, info.get("asset_mirrors"))
        info["file_count"] = int(val.get("file_count") or 0)
        info["removed_count"] = int(val.get("removed_count") or 0)
        if info["asset_url"]:
            out[from_v] = info
    return out


def normalize_manifest(raw, base_url=""):
    """同时兼容 GitHub Release 接口返回体和本项目生成的 version.json。"""
    if not isinstance(raw, dict):
        raise UpdateError("版本清单格式不正确")

    # GitHub Release 对象
    if "tag_name" in raw or isinstance(raw.get("assets"), list):
        assets = raw.get("assets") or []
        manifest_asset = None
        for a in assets:
            if str(a.get("name", "")).lower() == MANIFEST_ASSET_NAME.lower():
                manifest_asset = a
                break
        if manifest_asset:
            # 优先用清单里的精确信息（含 sha256），失败再退回 Release 资产
            try:
                inner_url = (manifest_asset.get("browser_download_url")
                             or manifest_asset.get("url") or "")
                inner = normalize_manifest(_loads(_http_get(inner_url)),
                                           base_url=inner_url)
                inner["release_page"] = inner.get("release_page") or raw.get("html_url") or ""
                return inner
            except Exception as e:
                log("读取 Release 内 version.json 失败，改用 Release 资产：%s" % (e,))
        exe = _pick_exe_asset(assets)
        if not exe:
            raise UpdateError("该版本未上传安装包（.exe）")
        info = _normalize_asset(exe)
        return {
            "version": str(raw.get("tag_name") or raw.get("name") or "").lstrip("vV"),
            "tag": raw.get("tag_name") or "",
            "notes": raw.get("body") or "",
            "release_page": raw.get("html_url") or "",
            "published_at": raw.get("published_at") or "",
            "channel": "beta" if raw.get("prerelease") else "stable",
            "min_supported_version": "",
            "asset_url": info["asset_url"],
            "asset_mirrors": info.get("asset_mirrors") or [],
            "asset_name": info["asset_name"],
            "sha256": info["sha256"],
            "size": info["size"],
            "patches": {},
        }

    # 本项目 version.json
    version = str(raw.get("version") or raw.get("tag") or "").lstrip("vV")
    if not version:
        raise UpdateError("版本清单缺少 version 字段")
    assets = raw.get("assets")
    info = {"asset_name": "", "asset_url": "", "sha256": "", "size": 0}
    if isinstance(assets, dict):
        pick = assets.get("windows-x64") or assets.get("windows") or {}
        if not pick:
            pick = next((v for v in assets.values() if isinstance(v, dict)), {})
        if isinstance(pick, str):
            pick = {"url": pick}
        info = _normalize_asset(pick)
    elif isinstance(assets, list):
        for a in assets:
            if str(a.get("name", "")).lower().endswith(".exe"):
                info = _normalize_asset(a)
                break
    else:
        info = _normalize_asset(raw)
    release_page = raw.get("release_page") or raw.get("html_url") or ""
    info["asset_url"] = _join_url(base_url or release_page, info["asset_url"])
    info["asset_mirrors"] = _abs_urls(base_url or release_page,
                                      info.get("asset_mirrors"))
    return {
        "version": version,
        "tag": raw.get("tag") or ("v" + version),
        "notes": raw.get("notes") or raw.get("changelog") or raw.get("body") or "",
        "release_page": release_page,
        "published_at": raw.get("published_at") or "",
        "channel": raw.get("channel") or "stable",
        "min_supported_version": raw.get("min_supported_version") or "",
        "asset_url": info["asset_url"],
        "asset_mirrors": info.get("asset_mirrors") or [],
        "asset_name": info["asset_name"],
        "sha256": info["sha256"],
        "size": info["size"],
        "patches": _normalize_patches(raw.get("patches"), base_url),
    }


def _manifest_from_repo(repo, channel="stable"):
    release = _fetch_release(repo, channel)
    if not release:
        return None
    return normalize_manifest(release)


def fetch_manifest(cfg=None):
    """拉取并规范化最新版本信息；没有可用版本时返回 None。

    优先读取默认/配置的清单直链（国内 OSS 源）；直链不可用或版本未更新时，
    自动回退 GitHub Releases 作为备用源，并取较新的版本。
    """
    src = resolve_source(cfg)
    manifest = None
    primary_err = None
    if src["manifest_url"]:
        try:
            manifest = normalize_manifest(_loads(_http_get(src["manifest_url"])),
                                          base_url=src["manifest_url"])
            manifest["manifest_url"] = src["manifest_url"]
        except UpdateError as e:
            primary_err = e
            log("读取主更新源清单失败，尝试 GitHub 备用源：%s" % e)
    need_backup = manifest is None or not is_newer(manifest.get("version"))
    if need_backup and src["repo"]:
        try:
            backup = _manifest_from_repo(src["repo"], src["channel"])
        except UpdateError as e:
            if manifest is None and primary_err is None:
                raise
            log("读取 GitHub 备用源失败：%s" % e)
            backup = None
        if backup and (manifest is None or compare_version(
                backup.get("version"), manifest.get("version")) > 0):
            manifest = backup
    if manifest is None:
        if primary_err is not None:
            raise primary_err
        if not src["repo"] and not src["manifest_url"]:
            raise UpdateError(
                "尚未配置更新源：请设置 config.json 的 update.github_repo "
                "或环境变量 DESKTOPMANAGER_UPDATE_REPO（形如 owner/repo）")
    return manifest


def mark_checked(config):
    try:
        config.data.setdefault("update", {})["last_check"] = int(time.time())
        config.save()
    except Exception:
        pass


def should_auto_check(cfg=None, now=None):
    cfg = cfg or {}
    if not cfg.get("enabled", True):
        return False
    if not cfg.get("check_on_start", True):
        return False
    if not is_frozen():
        return False      # 源码运行时不做在线更新
    hours = float(cfg.get("check_interval_hours") or 24)
    last = float(cfg.get("last_check") or 0)
    return (now or time.time()) - last >= hours * 3600


# ---------------------------------------------------------------- 增量补丁选择
def installed_info(target=None):
    target = target or app_dir()
    try:
        with open(os.path.join(target, "install_info.json"), "r",
                  encoding="utf-8-sig") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def installed_version(target=None):
    return str(installed_info(target).get("version") or "").strip()


def pick_patch(manifest, local_version=None, target=None):
    """挑选适用于当前已安装版本的增量补丁；没有可用补丁时返回 None。"""
    if not isinstance(manifest, dict):
        return None
    patches = manifest.get("patches")
    if not isinstance(patches, dict) or not patches:
        return None
    lv = str(local_version or installed_version(target) or APP_VERSION).strip()
    remote = str(manifest.get("version") or "").strip().lstrip("vV")
    if not remote or compare_version(remote, lv) <= 0:
        return None
    item = patches.get(lv)
    if item is None:
        item = patches.get("v" + lv)
    if not isinstance(item, dict):
        return None
    info = dict(item)
    info["from_version"] = lv
    info["to_version"] = remote
    if not info.get("asset_url") or not info.get("sha256"):
        return None
    return info


def patch_helper_path(target=None):
    target = target or app_dir()
    for cand in (os.path.join(target, PATCHER_ASSET_NAME),
                 os.path.join(target, "_internal", PATCHER_ASSET_NAME)):
        if os.path.isfile(cand):
            return cand
    return ""


def _safe_rel_path(rel):
    rel = str(rel or "").replace("\\", "/").strip()
    if not rel or rel.startswith("/") or ":" in rel:
        raise UpdateError("补丁中的文件路径不合法：%s" % rel)
    parts = []
    for part in rel.split("/"):
        if part in ("", "."):
            continue
        if part == "..":
            raise UpdateError("补丁中的文件路径不合法：%s" % rel)
        parts.append(part)
    if not parts:
        raise UpdateError("补丁中的文件路径不合法：%s" % rel)
    return "/".join(parts)


def validate_patch(patch_path, manifest=None, target=None, local_version=None):
    """在退出应用前预检补丁：版本、基线哈希、包内文件是否齐全。

    通过时返回 patch.json 解析结果；任何不匹配都会抛出 UpdateError，
    调用方据此回退到完整安装包。
    """
    target = target or app_dir()
    if not os.path.isfile(patch_path):
        raise UpdateError("补丁文件不存在：%s" % patch_path)
    try:
        with zipfile.ZipFile(patch_path) as zf:
            raw = zf.read("patch.json")
            names = set(zf.namelist())
    except KeyError:
        raise UpdateError("补丁文件缺少 patch.json")
    except Exception as e:
        raise UpdateError("补丁文件无效：%s" % e)
    try:
        meta = json.loads(raw.decode("utf-8-sig"))
    except Exception:
        raise UpdateError("补丁元数据不是合法的 JSON")
    if not isinstance(meta, dict):
        raise UpdateError("补丁元数据格式不正确")
    try:
        fmt = int(meta.get("format") or 0)
    except Exception:
        fmt = 0
    if fmt != PATCH_FORMAT:
        raise UpdateError("不支持的补丁格式：%s" % fmt)
    if meta.get("app") and meta.get("app") != APP_ID:
        raise UpdateError("补丁不属于本应用")
    lv = str(local_version or installed_version(target) or APP_VERSION).strip()
    if str(meta.get("from_version") or "").lstrip("vV") != lv:
        raise UpdateError("补丁基准版本与当前版本不一致")
    to_v = str(meta.get("to_version") or "").lstrip("vV")
    if compare_version(to_v, lv) <= 0:
        raise UpdateError("补丁目标版本无效：%s" % to_v)
    if manifest and str(manifest.get("version") or "").lstrip("vV") != to_v:
        raise UpdateError("补丁目标版本与版本清单不一致")
    files = meta.get("files")
    removed = meta.get("removed") or []
    if not isinstance(files, list) or not isinstance(removed, list):
        raise UpdateError("补丁元数据格式不正确")
    for item in files:
        if not isinstance(item, dict):
            raise UpdateError("补丁文件列表格式不正确")
        rel = _safe_rel_path(item.get("path"))
        base_sha = str(item.get("base_sha256") or "").lower()
        if base_sha:
            cur = os.path.join(target, *rel.split("/"))
            if not os.path.isfile(cur):
                raise UpdateError("当前版本缺少文件：%s" % rel)
            if sha256_file(cur) != base_sha:
                raise UpdateError("当前文件与补丁基线不一致：%s" % rel)
        if "files/" + rel not in names:
            raise UpdateError("补丁缺少文件内容：%s" % rel)
    for item in removed:
        if not isinstance(item, dict):
            raise UpdateError("补丁删除列表格式不正确")
        rel = _safe_rel_path(item.get("path"))
        base_sha = str(item.get("base_sha256") or "").lower()
        if base_sha:
            cur = os.path.join(target, *rel.split("/"))
            if not os.path.isfile(cur):
                raise UpdateError("当前版本缺少待删除文件：%s" % rel)
            if sha256_file(cur) != base_sha:
                raise UpdateError("待删除文件与补丁基线不一致：%s" % rel)
    return meta


# ---------------------------------------------------------------- 下载与校验
def sha256_file(path, progress=None, cancel=None):
    h = hashlib.sha256()
    total = os.path.getsize(path)
    done = 0
    with open(path, "rb") as f:
        while True:
            if cancel is not None and cancel.is_set():
                raise UpdateCancelled()
            buf = f.read(CHUNK)
            if not buf:
                break
            h.update(buf)
            done += len(buf)
            if progress:
                progress(done, total)
    return h.hexdigest()


def _purge_downloads(keep=None):
    d = update_dir()
    for name in os.listdir(d):
        p = os.path.join(d, name)
        if keep and os.path.abspath(p) == os.path.abspath(keep):
            continue
        try:
            if os.path.isfile(p):
                os.remove(p)
        except Exception:
            pass


def _asset_candidates(asset):
    """返回下载地址候选列表：主地址在前，备用地址在后（去重）。"""
    out = []
    for url in [asset.get("asset_url")] + list(asset.get("asset_mirrors") or []):
        url = str(url or "").strip()
        if url and url not in out:
            out.append(url)
    return out


def _download_candidates(candidates, dest, expected, size_hint, progress, cancel,
                         label, validator=None):
    """依次尝试多个下载源；单个源失败时自动切换到下一个备用源。"""
    tmp = dest + ".part"
    last_err = None
    for idx, url in enumerate(candidates):
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
        log("开始下载%s：%s" % (label, url))
        try:
            req = urllib.request.Request(url, headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/octet-stream, */*",
            })
            with urllib.request.urlopen(req, timeout=HTTP_TIMEOUT,
                                        context=ssl.create_default_context()) as r:
                total = int(r.headers.get("Content-Length") or size_hint or 0)
                done = 0
                with open(tmp, "wb") as f:
                    while True:
                        if cancel is not None and cancel.is_set():
                            raise UpdateCancelled()
                        buf = r.read(CHUNK)
                        if not buf:
                            break
                        f.write(buf)
                        done += len(buf)
                        if progress:
                            progress(done, total)
            if expected:
                actual = sha256_file(tmp)
                if actual != expected:
                    raise UpdateError(
                        "%s校验失败（sha256 不一致），已丢弃下载文件" % label)
            else:
                log("注意：清单未提供 sha256，跳过完整性校验")
            if validator is not None:
                validator(tmp)
            os.replace(tmp, dest)
            log("%s下载完成：%s" % (label, dest))
            return dest
        except UpdateCancelled:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        except urllib.error.HTTPError as e:
            last_err = UpdateError("下载%s失败（HTTP %d）" % (label, e.code))
        except urllib.error.URLError as e:
            last_err = UpdateError("下载%s失败：%s" % (label, e.reason))
        except OSError as e:
            last_err = UpdateError("写入%s失败：%s" % (label, e))
        except UpdateError as e:
            last_err = e
        except Exception as e:
            last_err = UpdateError("下载%s失败：%s" % (label, e))
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except OSError:
                pass
        if idx + 1 < len(candidates):
            log("%s，切换备用下载源重试" % last_err)
    raise last_err or UpdateError("没有可用的%s下载地址" % label)


def download_installer(manifest, progress=None, cancel=None):
    """下载并校验安装包（主源失败自动回退备用源），返回本地路径。"""
    version = manifest.get("version") or "unknown"
    name = manifest.get("asset_name") or ("%s_Setup_v%s.exe" % (APP_ID, version))
    name = os.path.basename(name)
    dest = os.path.join(update_dir(), name)
    expected = (manifest.get("sha256") or "").strip().lower()
    _purge_downloads(keep=dest)

    # 已完整下载过（例如上次安装被中断）就直接复用
    if os.path.isfile(dest) and expected:
        try:
            if sha256_file(dest) == expected:
                log("复用已下载的安装包：%s" % dest)
                return dest
        except Exception:
            pass

    candidates = _asset_candidates(manifest)
    if not candidates:
        raise UpdateError("版本清单里没有安装包下载地址")

    def validate(path):
        with open(path, "rb") as f:
            if f.read(2) != b"MZ":
                raise UpdateError("下载到的文件不是有效的 Windows 安装程序")

    return _download_candidates(candidates, dest, expected,
                                manifest.get("size") or 0, progress, cancel,
                                "安装包", validate)


def download_patch(manifest, patch, progress=None, cancel=None):
    """下载增量补丁 zip 并校验 sha256（支持备用下载源），返回本地路径。"""
    version = patch.get("to_version") or manifest.get("version") or "unknown"
    name = patch.get("asset_name") or ("%s_Patch_v%s.zip" % (APP_ID, version))
    name = os.path.basename(name)
    dest = os.path.join(update_dir(), name)
    expected = str(patch.get("sha256") or "").strip().lower()
    if not expected:
        raise UpdateError("补丁清单未提供 sha256，跳过增量更新")
    _purge_downloads(keep=dest)

    if os.path.isfile(dest):
        try:
            if sha256_file(dest) == expected:
                log("复用已下载的增量补丁：%s" % dest)
                return dest
        except Exception:
            pass

    candidates = _asset_candidates(patch)
    if not candidates:
        raise UpdateError("补丁清单里没有下载地址")

    def validate(path):
        try:
            with zipfile.ZipFile(path) as zf:
                if "patch.json" not in zf.namelist():
                    raise UpdateError("增量补丁缺少 patch.json")
        except UpdateError:
            raise
        except Exception as e:
            raise UpdateError("下载到的文件不是有效的增量补丁：%s" % e)

    return _download_candidates(candidates, dest, expected,
                                patch.get("size") or 0, progress, cancel,
                                "增量补丁", validate)


def prepare_update(manifest, progress=None, cancel=None, target=None):
    """准备更新：优先增量补丁，不可用时自动回退完整安装包。

    返回 {"kind": "patch"|"installer", "path": 本地文件路径, ...}。
    """
    patch = pick_patch(manifest, target=target)
    if patch:
        try:
            log("尝试增量更新：v%s -> v%s（%s）"
                % (patch["from_version"], patch["to_version"],
                   patch.get("asset_name") or ""))
            path = download_patch(manifest, patch, progress=progress,
                                  cancel=cancel)
            meta = validate_patch(path, manifest=manifest, target=target)
            if not patch_helper_path(target):
                raise UpdateError("当前安装缺少补丁助手，改用完整安装包")
            size = os.path.getsize(path)
            log("增量补丁已就绪：%s（%.2f MB）" % (path, size / 1024 / 1024))
            return {"kind": "patch", "path": path, "meta": meta, "patch": patch}
        except UpdateCancelled:
            raise
        except Exception as e:
            log("增量更新不可用，回退完整安装包：%s" % e)
    path = download_installer(manifest, progress=progress, cancel=cancel)
    return {"kind": "installer", "path": path}


# ---------------------------------------------------------------- 静默安装
def installer_command(installer_path, install_dir=None):
    return [
        installer_path,
        "--silent",
        "--restart",
        "--dir", install_dir or app_dir(),
        "--from-update", APP_VERSION,
        "--log", os.path.join(data_dir(), "installer.log"),
    ]


def launch_installer(installer_path, install_dir=None):
    """启动安装程序后由调用方退出应用；安装器会等待本进程结束再替换文件。"""
    if not os.path.isfile(installer_path):
        raise UpdateError("安装包不存在：%s" % installer_path)
    args = installer_command(installer_path, install_dir)
    flags = 0
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        subprocess.Popen(args, close_fds=True, creationflags=flags,
                         cwd=os.path.dirname(installer_path) or None)
    except OSError as e:
        raise UpdateError("无法启动安装程序：%s" % (e,))
    log("已启动静默安装：%s" % " ".join(args))


def launch_patch(patch_path, target=None):
    """把补丁助手复制到更新目录后启动，由它等待本进程退出并应用补丁。"""
    if not os.path.isfile(patch_path):
        raise UpdateError("补丁文件不存在：%s" % patch_path)
    target = os.path.abspath(target or app_dir())
    helper = patch_helper_path(target)
    if not helper:
        raise UpdateError("当前安装缺少补丁助手（%s）" % PATCHER_ASSET_NAME)
    dest_dir = update_dir()
    helper_copy = os.path.join(dest_dir, PATCHER_ASSET_NAME)
    try:
        if os.path.abspath(helper) != os.path.abspath(helper_copy):
            tmp = helper_copy + ".tmp"
            if os.path.exists(tmp):
                os.remove(tmp)
            shutil.copy2(helper, tmp)
            os.replace(tmp, helper_copy)
    except Exception as e:
        raise UpdateError("准备补丁助手失败：%s" % e)
    args = [
        helper_copy,
        "--silent",
        "--restart",
        "--patch", os.path.abspath(patch_path),
        "--dir", target,
        "--from-update", APP_VERSION,
        "--log", os.path.join(data_dir(), "installer.log"),
    ]
    flags = 0
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP
    try:
        subprocess.Popen(args, close_fds=True, creationflags=flags,
                         cwd=dest_dir)
    except OSError as e:
        raise UpdateError("无法启动补丁安装程序：%s" % e)
    log("已启动增量补丁安装：%s" % " ".join(args))


def manual_download_url(cfg=None):
    src = resolve_source(cfg)
    if src["repo"]:
        return "https://github.com/%s/releases" % src["repo"]
    if src["manifest_url"]:
        return src["manifest_url"]
    return ""


# ---------------------------------------------------------------- 命令行验证
def _main(argv):
    cfg = {}
    if "--repo" in argv:
        cfg["github_repo"] = argv[argv.index("--repo") + 1]
    if "--manifest" in argv:
        cfg["manifest_url"] = argv[argv.index("--manifest") + 1]
    try:
        m = fetch_manifest(cfg)
    except UpdateError as e:
        log("检查失败：%s" % e)
        return 2
    if not m:
        log("远端还没有可用版本")
        return 1
    log("远端版本：%s" % json.dumps(m, ensure_ascii=False, indent=2))
    log("有可用更新" if is_newer(m.get("version")) else "已是最新版本")
    if "--download" in argv:
        try:
            path = download_installer(m, progress=lambda d, t: None)
        except (UpdateError, UpdateCancelled) as e:
            log("下载失败：%s" % e)
            return 3
        log("安装包：%s" % path)
    return 0


if __name__ == "__main__":
    sys.exit(_main(sys.argv[1:]))
