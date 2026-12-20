# -*- coding: utf-8 -*-
"""一键发布：编译 → 生成安装包 → 生成版本清单 → 上传 GitHub Releases。

示例::

    # 完整发布（会执行 PyInstaller 构建、打安装包、生成清单并上传）
    python scripts/release.py --repo owner/repo --notes-file notes.md

    # 只构建和生成清单，不联网上传（产物在 dist/ 下）
    python scripts/release.py --dry-run

    # 复用已构建的安装包，只重新生成清单并上传
    python scripts/release.py --repo owner/repo --skip-build

发布前请先把 utils/version.py 里的 APP_VERSION 改成新版本号。
"""
import argparse
import base64
import datetime
import email.utils
import hashlib
import hmac
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import time
import urllib.parse
import urllib.request
import urllib.error
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from utils.version import (APP_ID, APP_NAME, APP_VERSION, DEFAULT_CDN_BASE,  # noqa: E402
                           MANIFEST_ASSET_NAME)
from utils.updater import compare_version  # noqa: E402

sys.path.insert(0, os.path.join(ROOT, "scripts"))
import make_manifest as manifest_tool  # noqa: E402

DIST = os.path.join(ROOT, "dist")
APP_DIST = os.path.join(DIST, APP_ID)
RELEASE_DIR = os.path.join(DIST, "release")
PAYLOAD_ZIP = os.path.join(RELEASE_DIR, "payload.zip")
BUILD_DIR = os.path.join(ROOT, "build")
VERSION_INFO = os.path.join(BUILD_DIR, "version_info.txt")
ICON = os.path.join(ROOT, "assets", "app.ico")
SNAPSHOT_DIR = os.path.join(RELEASE_DIR, "snapshots")
PATCHER_NAME = "DesktopManagerPatch"
PATCH_FORMAT = 1
# 这些文件不参与增量补丁对比：install_info 由安装器生成，补丁助手自身保持旧版可用
PATCH_EXCLUDE = {"install_info.json", PATCHER_NAME + ".exe"}

# 国内 OSS 下载源（阿里云 cn-chengdu）。可用环境变量覆盖：
#   DM_OSS_ENDPOINT / DM_OSS_BUCKET / DM_OSS_PREFIX / DM_OSS_BASE
#   OSS_ACCESS_KEY_ID / OSS_ACCESS_KEY_SECRET（或 ALIBABA_CLOUD_ACCESS_KEY_ID/SECRET）
OSS_BUCKET = os.environ.get("DM_OSS_BUCKET", "leeagent-desktopmanager-20261220").strip()
OSS_ENDPOINT = os.environ.get("DM_OSS_ENDPOINT", "oss-cn-chengdu.aliyuncs.com").strip()
OSS_PREFIX = os.environ.get("DM_OSS_PREFIX", "DesktopManager").strip("/")
OSS_BASE_URL = os.environ.get("DM_OSS_BASE", "").strip().rstrip("/")
if not OSS_BASE_URL:
    OSS_BASE_URL = DEFAULT_CDN_BASE.rstrip("/")

VERSION_INFO_TEMPLATE = """# UTF-8
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers=({a}, {b}, {c}, {d}),
    prodvers=({a}, {b}, {c}, {d}),
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([StringTable('080404B0', [
      StringStruct('CompanyName', '{company}'),
      StringStruct('FileDescription', '{desc}'),
      StringStruct('FileVersion', '{version}'),
      StringStruct('InternalName', '{internal}'),
      StringStruct('OriginalFilename', '{filename}'),
      StringStruct('ProductName', '{product}'),
      StringStruct('ProductVersion', '{version}')
    ])]),
    VarFileInfo([VarStruct('Translation', [2052, 1200])])
  ]
)
"""


def say(msg):
    print("[release] %s" % msg, flush=True)


def run(cmd, cwd=None, env=None):
    say("执行：%s" % " ".join(cmd))
    full_env = os.environ.copy()
    if env:
        full_env.update(env)
    proc = subprocess.run(cmd, cwd=cwd or ROOT, env=full_env)
    if proc.returncode != 0:
        raise SystemExit("命令失败（退出码 %d）：%s" % (proc.returncode, " ".join(cmd)))
    return proc


def version_tuple(version):
    parts = [int(x) for x in version.split(".") if x.isdigit()]
    parts += [0] * (4 - len(parts))
    return parts[:4]


def write_version_info(version, desc, internal, filename):
    a, b, c, d = version_tuple(version)
    text = VERSION_INFO_TEMPLATE.format(
        a=a, b=b, c=c, d=d, version=version, desc=desc,
        internal=internal, filename=filename,
        company="DesktopManager", product=APP_NAME)
    os.makedirs(os.path.dirname(VERSION_INFO), exist_ok=True)
    with open(VERSION_INFO, "w", encoding="utf-8") as f:
        f.write(text)
    return VERSION_INFO


def build_app(version):
    say("步骤 1/5：编译桌面管家（PyInstaller onedir）")
    exe = os.path.join(APP_DIST, "%s.exe" % APP_ID)
    if os.path.isdir(APP_DIST):
        shutil.rmtree(APP_DIST, ignore_errors=True)
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
         "DesktopManager.spec"], env={"DM_VERSION_FILE": write_version_info(
             version, APP_NAME, APP_ID, "%s.exe" % APP_ID)})
    if not os.path.isfile(exe):
        raise SystemExit("编译失败：找不到 %s" % exe)
    return exe


def build_patcher(version):
    """编译增量补丁安装助手，并放入程序目录随主程序一起分发。"""
    say("步骤 2/5：编译增量补丁助手")
    name = PATCHER_NAME
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
         "--distpath", DIST,
         "--workpath", os.path.join(BUILD_DIR, "patcher"),
         os.path.join("installer", "DesktopManagerPatcher.spec")],
        env={"DM_PATCHER_NAME": name,
             "DM_VERSION_FILE": write_version_info(
                 version, "%s 补丁安装助手" % APP_NAME, name, name + ".exe"),
             "DM_ICON": ICON})
    helper = os.path.join(DIST, name + ".exe")
    if not os.path.isfile(helper):
        raise SystemExit("编译补丁助手失败：找不到 %s" % helper)
    dest = os.path.join(APP_DIST, name + ".exe")
    shutil.copy2(helper, dest)
    say("补丁助手：%s（%.1f MB）" % (dest, os.path.getsize(dest) / 1024 / 1024))
    return dest


def collect_app_files(app_dist=APP_DIST):
    """收集程序目录内所有文件的相对路径与 sha256（忽略补丁自身与安装信息）。"""
    files = {}
    for base, _dirs, names in os.walk(app_dist):
        for fn in names:
            full = os.path.join(base, fn)
            rel = os.path.relpath(full, app_dist).replace(os.sep, "/")
            if rel in PATCH_EXCLUDE:
                continue
            files[rel] = manifest_tool.sha256_file(full)
    return files


def snapshot_path(version):
    return os.path.join(SNAPSHOT_DIR, "v%s.json" % version)


def write_snapshot(version, files):
    os.makedirs(SNAPSHOT_DIR, exist_ok=True)
    path = snapshot_path(version)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"version": version, "files": files}, f,
                  ensure_ascii=False, indent=2)
    return path


def load_snapshot(version):
    path = snapshot_path(version)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f) or {}
        files = data.get("files")
        return files if isinstance(files, dict) else None
    except Exception as e:
        say("读取历史文件基线失败（%s）：%s" % (path, e))
        return None


def _fetch_published_files(repo, release_part="latest/download"):
    """从已发布的 version.json 读取文件基线（用于跨机器发布时生成补丁）。"""
    if not repo:
        return "", {}
    url = "https://github.com/%s/releases/%s/%s" % (
        repo, release_part, MANIFEST_ASSET_NAME)
    req = urllib.request.Request(url, headers={"User-Agent": "DesktopManager-Release"})
    try:
        with urllib.request.urlopen(req, timeout=20,
                                    context=ssl.create_default_context()) as r:
            data = json.loads(r.read().decode("utf-8-sig"))
        files = data.get("files")
        if isinstance(files, dict) and files:
            return str(data.get("version") or "").lstrip("vV"), files
    except Exception as e:
        say("读取线上版本文件清单失败（%s）：%s" % (url, e))
    return "", {}


def find_patch_base(version, repo="", patch_from=""):
    """查找用于生成增量补丁的上一版本文件基线，返回 (版本号, 文件哈希表)。"""
    if patch_from:
        from_v = str(patch_from).lstrip("vV")
        files = load_snapshot(from_v)
        if files is None:
            fetched_ver, files = _fetch_published_files(
                repo, "download/v" + from_v)
            files = files or None
            if files is not None and fetched_ver:
                from_v = fetched_ver
        if files is None:
            raise SystemExit(
                "找不到基准版本 v%s 的文件清单：请确认 %s 存在，"
                "或从包含该版本 file 基线的发布环境执行。"
                % (from_v, snapshot_path(from_v)))
        return from_v, files

    candidates = []
    if os.path.isdir(SNAPSHOT_DIR):
        for fn in os.listdir(SNAPSHOT_DIR):
            m = re.match(r"^v(.+)\.json$", fn)
            if not m:
                continue
            ver = m.group(1)
            if compare_version(ver, version) < 0:
                candidates.append(ver)
    if candidates:
        best = candidates[0]
        for ver in candidates[1:]:
            if compare_version(ver, best) > 0:
                best = ver
        files = load_snapshot(best)
        if files:
            return best, files

    pub_ver, pub_files = _fetch_published_files(repo, "latest/download")
    if pub_ver and pub_files and compare_version(pub_ver, version) < 0:
        return pub_ver, pub_files
    return "", {}


def build_patch(from_version, base_files, version, channel, built_at,
                app_dist=APP_DIST, repo="", tag=""):
    """生成文件级增量补丁 zip（仅含变更/新增/删除的文件）。"""
    new_files = collect_app_files(app_dist)
    changed = sorted(rel for rel, digest in new_files.items()
                     if base_files.get(rel) != digest)
    removed = sorted(rel for rel in base_files if rel not in new_files)
    if not changed and not removed:
        say("程序文件相对 v%s 没有变化，跳过增量补丁" % from_version)
        return "", None

    patch_name = "%s_Patch_v%s_from_v%s.zip" % (APP_ID, version, from_version)
    patch_path = os.path.join(RELEASE_DIR, patch_name)
    os.makedirs(RELEASE_DIR, exist_ok=True)
    install_info = {
        "app": APP_ID,
        "app_name": APP_NAME,
        "version": version,
        "channel": channel,
        "built_at": built_at,
    }
    meta = {
        "format": PATCH_FORMAT,
        "app": APP_ID,
        "app_name": APP_NAME,
        "from_version": from_version,
        "to_version": version,
        "channel": channel,
        "built_at": built_at,
        "install_info": install_info,
        "files": [
            {
                "path": rel,
                "size": os.path.getsize(os.path.join(app_dist, rel.replace("/", os.sep))),
                "sha256": new_files[rel],
                "base_sha256": base_files.get(rel),
            }
            for rel in changed
        ],
        "removed": [
            {"path": rel, "base_sha256": base_files[rel]}
            for rel in removed
        ],
    }
    with zipfile.ZipFile(patch_path, "w", zipfile.ZIP_DEFLATED,
                         compresslevel=9) as z:
        z.writestr("patch.json", json.dumps(meta, ensure_ascii=False, indent=2))
        for rel in changed:
            full = os.path.join(app_dist, rel.replace("/", os.sep))
            z.write(full, "files/" + rel)
    size = os.path.getsize(patch_path)
    say("增量补丁：%s（%.2f MB，变更 %d 个文件，删除 %d 个文件）"
        % (patch_path, size / 1024 / 1024, len(changed), len(removed)))
    asset = {
        "name": patch_name,
        "url": manifest_tool.asset_url_for(repo, tag, patch_name),
        "size": size,
        "sha256": manifest_tool.sha256_file(patch_path),
        "file_count": len(changed),
        "removed_count": len(removed),
    }
    return patch_path, asset


def make_payload(version, channel="stable", built_at=None):
    say("步骤 3/5：打包程序目录 payload.zip")
    os.makedirs(RELEASE_DIR, exist_ok=True)
    if os.path.exists(PAYLOAD_ZIP):
        os.remove(PAYLOAD_ZIP)
    info = {
        "app": APP_ID,
        "app_name": APP_NAME,
        "version": version,
        "channel": channel,
        "built_at": built_at or datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
    }
    with zipfile.ZipFile(PAYLOAD_ZIP, "w", zipfile.ZIP_DEFLATED,
                         compresslevel=9) as z:
        z.writestr("install_info.json",
                   json.dumps(info, ensure_ascii=False, indent=2))
        for base, _dirs, files in os.walk(APP_DIST):
            for fn in files:
                full = os.path.join(base, fn)
                rel = os.path.relpath(full, APP_DIST)
                z.write(full, rel)
    say("payload.zip 大小：%.1f MB" % (os.path.getsize(PAYLOAD_ZIP) / 1024 / 1024))
    return PAYLOAD_ZIP


def build_installer(version):
    say("步骤 4/5：生成安装包")
    name = "%s_Setup_v%s" % (APP_ID, version)
    run([sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
         "--distpath", DIST,
         "--workpath", os.path.join(BUILD_DIR, "installer"),
         os.path.join("installer", "DesktopManagerInstaller.spec")],
        env={"DM_PAYLOAD_ZIP": PAYLOAD_ZIP,
             "DM_APP_VERSION": version,
             "DM_INSTALLER_NAME": name,
             "DM_VERSION_FILE": write_version_info(
                 version, "%s 安装程序" % APP_NAME, name, name + ".exe"),
             "DM_ICON": ICON})
    installer = os.path.join(DIST, name + ".exe")
    if not os.path.isfile(installer):
        raise SystemExit("生成安装包失败：找不到 %s" % installer)
    say("安装包：%s（%.1f MB）" % (installer, os.path.getsize(installer) / 1024 / 1024))
    return installer


def make_manifest_file(installer, version, repo, tag, notes, channel,
                       files=None, patches=None, asset_url="", asset_mirrors=None):
    say("步骤 5/5：生成版本清单")
    manifest = manifest_tool.build_manifest(
        installer, version=version, repo=repo, tag=tag, notes=notes,
        channel=channel, files=files, patches=patches, asset_url=asset_url,
        asset_mirrors=asset_mirrors)
    out = manifest_tool.write_manifest(
        manifest, os.path.join(RELEASE_DIR, MANIFEST_ASSET_NAME))
    say("清单：%s" % out)
    say("sha256：%s" % manifest["assets"]["windows-x64"]["sha256"])
    if not manifest["assets"]["windows-x64"]["url"]:
        say("警告：清单里的下载地址为空（未指定 --repo / --asset-url），"
            "客户端将无法下载")
    return out, manifest


# ---------------------------------------------------------------- 阿里云 OSS
def oss_asset_url(version, name):
    return "%s/%s/%s" % (OSS_BASE_URL, version, os.path.basename(name))


def github_asset_url(repo, tag, name):
    if not repo:
        return ""
    return "https://github.com/%s/releases/download/%s/%s" % (
        repo, tag, os.path.basename(name))


def oss_credentials():
    ak = (os.environ.get("OSS_ACCESS_KEY_ID")
          or os.environ.get("ALIBABA_CLOUD_ACCESS_KEY_ID") or "").strip()
    sk = (os.environ.get("OSS_ACCESS_KEY_SECRET")
          or os.environ.get("ALIBABA_CLOUD_ACCESS_KEY_SECRET") or "").strip()
    return ak, sk


def _oss_content_type(path):
    ext = os.path.splitext(path)[1].lower()
    return {
        ".json": "application/json; charset=utf-8",
        ".txt": "text/plain; charset=utf-8",
        ".zip": "application/zip",
        ".exe": "application/octet-stream",
    }.get(ext, "application/octet-stream")


def oss_put_object(key, path, cache_control=""):
    """用 OSS REST API（HMAC-SHA1 签名）上传单个对象，仅依赖标准库。"""
    ak, sk = oss_credentials()
    if not ak or not sk:
        raise RuntimeError("未配置 OSS_ACCESS_KEY_ID / OSS_ACCESS_KEY_SECRET")
    key = key.lstrip("/")
    endpoint = re.sub(r"^https?://", "", OSS_ENDPOINT).rstrip("/")
    with open(path, "rb") as f:
        raw = f.read()
    content_type = _oss_content_type(path)
    content_md5 = base64.b64encode(hashlib.md5(raw).digest()).decode("ascii")
    date = email.utils.formatdate(usegmt=True)
    string_to_sign = "PUT\n%s\n%s\n%s\n/%s/%s" % (
        content_md5, content_type, date, OSS_BUCKET, key)
    signature = base64.b64encode(hmac.new(
        sk.encode("utf-8"), string_to_sign.encode("utf-8"),
        hashlib.sha1).digest()).decode("ascii")
    headers = {
        "Date": date,
        "Content-Type": content_type,
        "Content-MD5": content_md5,
        "Authorization": "OSS %s:%s" % (ak, signature),
    }
    if cache_control:
        headers["Cache-Control"] = cache_control
    url = "https://%s.%s/%s" % (OSS_BUCKET, endpoint,
                                urllib.parse.quote(key, safe="/-_.~"))
    req = urllib.request.Request(url, data=raw, headers=headers, method="PUT")
    try:
        with urllib.request.urlopen(req, timeout=120,
                                    context=ssl.create_default_context()) as r:
            status = getattr(r, "status", None)
            if status is None:
                status = r.getcode()
            if not (200 <= int(status) < 300):
                raise RuntimeError("OSS 返回 HTTP %s" % status)
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "replace")[:300]
        except Exception:
            pass
        raise RuntimeError("OSS 上传失败（HTTP %d）：%s" % (e.code, detail))
    except urllib.error.URLError as e:
        raise RuntimeError("OSS 上传失败：%s" % (e.reason,))


def oss_upload_release(version, asset_paths, manifest_path, checksum_path=""):
    """把本版本产物上传到 OSS 的 DesktopManager/<version>/，最后刷新版本清单。"""
    ak, sk = oss_credentials()
    if not ak or not sk:
        say("未配置 OSS_ACCESS_KEY_ID / OSS_ACCESS_KEY_SECRET，跳过 OSS 上传")
        return False
    say("上传国内 OSS 源：https://%s.%s/%s" % (OSS_BUCKET, OSS_ENDPOINT, OSS_PREFIX))
    long_cache = "public, max-age=31536000, immutable"
    keys = []
    for path in list(asset_paths) + list([checksum_path]):
        if not path or not os.path.isfile(path):
            continue
        key = "%s/%s/%s" % (OSS_PREFIX, version, os.path.basename(path))
        keys.append((key, path, long_cache))
    version_manifest_key = "%s/%s/%s" % (OSS_PREFIX, version, MANIFEST_ASSET_NAME)
    latest_manifest_key = "%s/%s" % (OSS_PREFIX, MANIFEST_ASSET_NAME)
    keys.append((version_manifest_key, manifest_path,
                 "public, max-age=60, must-revalidate"))
    seen = set()
    ordered = []
    for key, path, cc in keys:
        if key in seen:
            continue
        seen.add(key)
        ordered.append((key, path, cc))
    # 先上传版本化文件与 version.json，最后刷新顶层最新清单，避免客户端读到半成品
    ordered.append((latest_manifest_key, manifest_path,
                    "public, max-age=60, must-revalidate"))
    for key, path, cc in ordered:
        size_mb = os.path.getsize(path) / 1024.0 / 1024.0
        last = None
        for attempt in range(1, 3):
            try:
                oss_put_object(key, path, cache_control=cc)
                say("OSS 已上传：%s（%.2f MB）" % (key, size_mb))
                last = None
                break
            except Exception as e:
                last = e
                if attempt < 2:
                    say("OSS 上传重试（%s）：%s" % (os.path.basename(path), e))
                    time.sleep(2)
        if last is not None:
            raise last
    say("OSS 发布完成：%s/version.json" % OSS_BASE_URL)
    return True


def write_checksums(asset_paths):
    """生成 SHA256SUMS.txt，列出本次发布所有产物的 sha256 校验值。"""
    out = os.path.join(RELEASE_DIR, "SHA256SUMS.txt")
    lines = []
    for path in sorted(set(asset_paths), key=lambda p: os.path.basename(p).lower()):
        lines.append("%s  %s" % (manifest_tool.sha256_file(path),
                                 os.path.basename(path)))
    os.makedirs(RELEASE_DIR, exist_ok=True)
    with open(out, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")
    say("校验清单：%s（%d 个文件）" % (out, len(lines)))
    return out


def gh_upload(repo, tag, asset_paths, title, notes, notes_file):
    gh = shutil.which("gh")
    if not gh:
        raise SystemExit(
            "未找到 GitHub CLI（gh）。请先安装并登录：https://cli.github.com/\n"
            "也可以手动把下面文件上传到 Release %s：\n  %s"
            % (tag, "\n  ".join(asset_paths)))
    view = subprocess.run([gh, "release", "view", tag, "-R", repo],
                          capture_output=True, text=True)
    if view.returncode == 0:
        say("Release %s 已存在，覆盖上传资产" % tag)
        run([gh, "release", "upload", tag] + list(asset_paths) +
            ["--clobber", "-R", repo])
    else:
        say("创建 Release %s" % tag)
        cmd = [gh, "release", "create", tag] + list(asset_paths) + [
            "--title", title, "-R", repo]
        if notes_file:
            cmd += ["--notes-file", notes_file]
        else:
            cmd += ["--notes", notes or ""]
        run(cmd)
    say("发布完成：https://github.com/%s/releases/tag/%s" % (repo, tag))


def main(argv=None):
    ap = argparse.ArgumentParser(description="桌面管家发布流水线")
    ap.add_argument("--repo", default=os.environ.get("DM_GITHUB_REPO", ""),
                    help="GitHub 仓库 owner/repo（也可用环境变量 DM_GITHUB_REPO）")
    ap.add_argument("--version", default=APP_VERSION,
                    help="版本号，必须与 utils/version.py 中的 APP_VERSION 一致")
    ap.add_argument("--tag", default="", help="Release tag，默认 v<version>")
    ap.add_argument("--channel", default="stable", choices=["stable", "beta"])
    ap.add_argument("--notes", default="", help="更新说明（纯文本）")
    ap.add_argument("--notes-file", default="", help="更新说明文件（markdown）")
    ap.add_argument("--skip-build", action="store_true",
                    help="跳过编译与安装包构建，复用 dist/ 下已有安装包")
    ap.add_argument("--skip-upload", action="store_true", help="不执行上传")
    ap.add_argument("--dry-run", action="store_true",
                    help="只构建并生成清单，不上传")
    ap.add_argument("--keep-payload", action="store_true",
                    help="保留中间产物 payload.zip")
    ap.add_argument("--patch-from", default="",
                    help="指定生成增量补丁的基准版本（默认自动选择最近的历史基线）")
    ap.add_argument("--no-patch", action="store_true",
                    help="不生成增量补丁，只发布完整安装包")
    ap.add_argument("--no-oss", action="store_true",
                    help="不上传阿里云 OSS（仅在 GitHub 发布，清单也不写 OSS 地址）")
    ap.add_argument("--oss-only", action="store_true",
                    help="不构建、不发布 GitHub，只把 dist/release 现有产物上传到 OSS")
    args = ap.parse_args(argv)

    if args.version != APP_VERSION:
        raise SystemExit(
            "版本号不一致：--version=%s，utils/version.py=%s。\n"
            "请先修改 utils/version.py 里的 APP_VERSION，保证客户端版本判断正确。"
            % (args.version, APP_VERSION))

    tag = args.tag or ("v" + args.version)
    notes = args.notes
    if args.notes_file:
        with open(args.notes_file, "r", encoding="utf-8") as f:
            notes = f.read()
    repo = args.repo
    use_oss = not args.no_oss

    if args.oss_only:
        installer = os.path.join(DIST, "%s_Setup_v%s.exe" % (APP_ID, args.version))
        manifest_path = os.path.join(RELEASE_DIR, MANIFEST_ASSET_NAME)
        checksum_path = os.path.join(RELEASE_DIR, "SHA256SUMS.txt")
        if not os.path.isfile(installer) or not os.path.isfile(manifest_path):
            raise SystemExit("缺少已有发布产物：请先完成一次构建与清单生成")
        assets = [installer, manifest_path]
        if os.path.isdir(RELEASE_DIR):
            prefix = "%s_Patch_v%s_from_" % (APP_ID, args.version)
            for fn in sorted(os.listdir(RELEASE_DIR)):
                if fn.startswith(prefix) and fn.endswith(".zip"):
                    assets.append(os.path.join(RELEASE_DIR, fn))
        if os.path.isfile(checksum_path):
            assets.append(checksum_path)
        oss_upload_release(args.version, assets, manifest_path)
        return 0

    say("发布 %s %s（渠道 %s，仓库 %s，国内源 %s）"
        % (APP_NAME, args.version, args.channel, repo or "未指定",
           OSS_BASE_URL if use_oss else "不使用 OSS"))

    built_at = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if args.skip_build:
        installer = os.path.join(DIST, "%s_Setup_v%s.exe" % (APP_ID, args.version))
        if not os.path.isfile(installer):
            raise SystemExit("找不到已有安装包：%s" % installer)
        say("跳过构建，复用：%s" % installer)
    else:
        build_app(args.version)
        build_patcher(args.version)
        make_payload(args.version, args.channel, built_at)
        installer = build_installer(args.version)

    # 记录当前版本文件基线，并生成相对上一版本的增量补丁
    app_files = None
    patch_path = ""
    patches = {}
    if os.path.isdir(APP_DIST):
        app_files = collect_app_files()
        snap = write_snapshot(args.version, app_files)
        say("文件基线：%s（%d 个文件）" % (snap, len(app_files)))
        if args.no_patch:
            say("已指定 --no-patch，跳过增量补丁")
        else:
            from_ver, base_files = find_patch_base(
                args.version, repo=repo, patch_from=args.patch_from)
            if from_ver:
                patch_path, patch_asset = build_patch(
                    from_ver, base_files, args.version, args.channel,
                    built_at, repo=repo, tag=tag)
                if patch_asset:
                    if use_oss:
                        gh_url = patch_asset.get("url") or ""
                        patch_asset["url"] = oss_asset_url(
                            args.version, patch_asset["name"])
                        if gh_url and gh_url != patch_asset["url"]:
                            patch_asset["mirrors"] = [gh_url]
                    patches[from_ver] = patch_asset
            else:
                say("未找到更早版本的文件基线，跳过增量补丁（仅发布完整安装包）")
    else:
        say("警告：找不到程序目录 %s，跳过文件基线与增量补丁" % APP_DIST)

    installer_name = os.path.basename(installer)
    gh_installer_url = github_asset_url(repo, tag, installer_name)
    asset_url = oss_asset_url(args.version, installer_name) if use_oss else ""
    asset_mirrors = [gh_installer_url] if (use_oss and gh_installer_url) else []
    manifest_path, manifest = make_manifest_file(
        installer, args.version, repo, tag, notes, args.channel,
        files=app_files, patches=patches, asset_url=asset_url,
        asset_mirrors=asset_mirrors)

    checksum_assets = [installer, manifest_path]
    if patch_path and os.path.isfile(patch_path):
        checksum_assets.append(patch_path)
    checksum_path = write_checksums(checksum_assets)

    if not args.keep_payload and not args.skip_build:
        try:
            os.remove(PAYLOAD_ZIP)
        except OSError:
            pass

    if args.dry_run or args.skip_upload:
        say("已跳过上传。产物：")
        say("  安装包：%s" % installer)
        say("  清单  ：%s" % manifest_path)
        if patch_path:
            say("  补丁  ：%s" % patch_path)
        say("  校验  ：%s" % checksum_path)
        return 0

    assets = list(checksum_assets) + [checksum_path]
    oss_ok = False
    if use_oss:
        oss_assets = [installer]
        if patch_path and os.path.isfile(patch_path):
            oss_assets.append(patch_path)
        oss_assets.append(checksum_path)
        try:
            oss_ok = oss_upload_release(args.version, oss_assets, manifest_path)
        except Exception as e:
            say("警告：OSS 上传失败，继续发布 GitHub 备用源：%s" % e)
    if not repo:
        if oss_ok:
            say("未指定 --repo，本次仅发布到 OSS")
            return 0
        raise SystemExit("未指定 --repo（或环境变量 DM_GITHUB_REPO），无法上传")
    gh_upload(repo, tag, assets,
              "%s %s" % (APP_NAME, args.version), notes, args.notes_file)
    return 0


if __name__ == "__main__":
    sys.exit(main())
