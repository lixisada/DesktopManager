# -*- coding: utf-8 -*-
"""生成在线更新用的版本清单（version.json）。

清单同时作为 GitHub Release 资产上传，客户端可：
  1) 直接读取该清单（config.update.manifest_url 直链），或
  2) 通过 GitHub Releases API 获取，并下载同名资产做精确校验。

用法::

    python scripts/make_manifest.py --installer dist/DesktopManager_Setup_vX.Y.Z.exe --repo owner/repo
    python scripts/make_manifest.py --installer ... --asset-url https://cdn.example.com/x.exe
"""
import argparse
import datetime
import hashlib
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from utils.version import APP_ID, APP_NAME, APP_VERSION, MANIFEST_ASSET_NAME  # noqa: E402


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def asset_url_for(repo, tag, asset_name):
    if not repo:
        return ""
    return "https://github.com/%s/releases/download/%s/%s" % (repo, tag, asset_name)


def build_manifest(installer_path, version=APP_VERSION, repo="", tag="",
                   notes="", channel="stable", release_page="", asset_url="",
                   asset_mirrors=None, published_at=None,
                   min_supported_version="", files=None, patches=None):
    installer_path = os.path.abspath(installer_path)
    if not os.path.isfile(installer_path):
        raise SystemExit("安装包不存在：%s" % installer_path)
    asset_name = os.path.basename(installer_path)
    tag = tag or ("v" + version)
    if not release_page and repo:
        release_page = "https://github.com/%s/releases/tag/%s" % (repo, tag)
    url = asset_url or asset_url_for(repo, tag, asset_name)
    asset = {
        "name": asset_name,
        "url": url,
        "size": os.path.getsize(installer_path),
        "sha256": sha256_file(installer_path),
    }
    mirrors = []
    for m in asset_mirrors or []:
        m = str(m or "").strip()
        if m and m != url and m not in mirrors:
            mirrors.append(m)
    if mirrors:
        asset["mirrors"] = mirrors
    manifest = {
        "app": APP_ID,
        "app_name": APP_NAME,
        "version": version,
        "tag": tag,
        "channel": channel,
        "published_at": published_at or datetime.datetime.now().astimezone()
                        .replace(microsecond=0).isoformat(),
        "release_page": release_page,
        "notes": notes or "",
        "min_supported_version": min_supported_version,
        "assets": {"windows-x64": asset},
    }
    # 可选字段：供后续版本生成增量补丁（旧客户端会忽略未知字段）
    if files:
        manifest["files"] = files
    if patches:
        manifest["patches"] = patches
    return manifest


def write_manifest(manifest, out_path):
    out_path = os.path.abspath(out_path)
    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)
    return out_path


def main(argv=None):
    ap = argparse.ArgumentParser(description="生成版本清单 version.json")
    ap.add_argument("--installer", required=True, help="安装包路径")
    ap.add_argument("--version", default=APP_VERSION)
    ap.add_argument("--repo", default=os.environ.get("DM_GITHUB_REPO", ""),
                    help="GitHub 仓库 owner/repo")
    ap.add_argument("--tag", default="", help="Release tag，默认 v<version>")
    ap.add_argument("--notes", default="", help="更新说明")
    ap.add_argument("--notes-file", default="", help="从文件读取更新说明")
    ap.add_argument("--channel", default="stable")
    ap.add_argument("--release-page", default="")
    ap.add_argument("--asset-url", default="", help="手动指定安装包下载直链")
    ap.add_argument("--min-supported-version", default="")
    ap.add_argument("--out", default=os.path.join(ROOT, "dist", "release", MANIFEST_ASSET_NAME))
    args = ap.parse_args(argv)

    notes = args.notes
    if args.notes_file:
        with open(args.notes_file, "r", encoding="utf-8") as f:
            notes = f.read()

    manifest = build_manifest(
        args.installer, version=args.version, repo=args.repo, tag=args.tag,
        notes=notes, channel=args.channel, release_page=args.release_page,
        asset_url=args.asset_url, min_supported_version=args.min_supported_version)
    out = write_manifest(manifest, args.out)

    print("版本清单已生成：%s" % out)
    print("  版本号   : %s" % manifest["version"])
    print("  安装包   : %s (%d 字节)" % (manifest["assets"]["windows-x64"]["name"],
                                      manifest["assets"]["windows-x64"]["size"]))
    print("  sha256   : %s" % manifest["assets"]["windows-x64"]["sha256"])
    print("  下载地址 : %s" % (manifest["assets"]["windows-x64"]["url"] or "(未填写)"))
    if not manifest["assets"]["windows-x64"]["url"]:
        print("警告：没有下载地址，请用 --repo 或 --asset-url 指定")
    return 0


if __name__ == "__main__":
    sys.exit(main())
