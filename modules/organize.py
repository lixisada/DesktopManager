# -*- coding: utf-8 -*-
"""桌面文件分类与桌面抽屉归档逻辑（无界面）。

点击「整理」后，把桌面根目录中尚未归类的文件移入桌面上一个
隐藏的数据目录（.desktopmanager_drawers\\<分类>），由对应抽屉展示。
桌面本身不会再出现「桌面格子」之类多余的可见文件夹；退出程序时
自动把抽屉里的文件还原回桌面根目录。
"""
import os
import re
import shutil
import ctypes
import subprocess

from utils import win_api

CREATE_NO_WINDOW = 0x08000000
SHORTCUT_EXTS = (".lnk", ".url")

# 旧版本在桌面上创建的可见归类文件夹名，仅用于自动迁移
BOX_ROOT_NAME = "桌面格子"
# 新版本存放抽屉文件的数据目录（隐藏 + 系统属性，桌面不显示图标）
STORAGE_DIR_NAME = ".desktopmanager_drawers"
_HIDDEN_ATTR = 0x02 | 0x04   # FILE_ATTRIBUTE_HIDDEN | FILE_ATTRIBUTE_SYSTEM

CATEGORIES = [
    ("软件", (".lnk", ".exe")),
    ("文件夹", None),
    ("文档", (".doc", ".docx", ".xls", ".xlsx", ".ppt", ".pptx", ".pdf",
              ".txt", ".md", ".rtf", ".odt", ".csv")),
    ("图片", (".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".ico",
              ".svg", ".tiff", ".tif")),
    ("视频", (".mp4", ".avi", ".mkv", ".mov", ".wmv", ".flv", ".rmvb",
              ".m4v")),
    ("音乐", (".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a")),
    ("压缩包", (".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz")),
]
CAT_NAMES = [c[0] for c in CATEGORIES] + ["其他"]


def classify(path):
    if os.path.isdir(path):
        return "文件夹"
    ext = os.path.splitext(path)[1].lower()
    for name, exts in CATEGORIES:
        if exts and ext in exts:
            return name
    return "其他"


def unique_path(path):
    if not os.path.exists(path):
        return path
    base, ext = os.path.splitext(path)
    i = 1
    while True:
        cand = "%s (%d)%s" % (base, i, ext)
        if not os.path.exists(cand):
            return cand
        i += 1


def _desktop_root():
    dirs = win_api.get_desktop_dirs()
    return dirs[0] if dirs else os.path.expanduser("~")


def _desktop_dirs():
    dirs = []
    try:
        for d in win_api.get_desktop_dirs():
            if d and os.path.isdir(d) and d not in dirs:
                dirs.append(d)
    except Exception:
        pass
    if not dirs:
        dirs.append(_desktop_root())
    return dirs


def is_shortcut(path):
    return os.path.splitext(str(path))[1].lower() in SHORTCUT_EXTS


def _same_path(a, b):
    try:
        return os.path.normcase(os.path.abspath(a)) == \
            os.path.normcase(os.path.abspath(b))
    except Exception:
        return False


def _find_desktop_shortcut(name):
    """在用户桌面 + 公共桌面中查找同名文件（重装软件常写入公共桌面）。"""
    for d in _desktop_dirs():
        p = os.path.join(d, name)
        if os.path.isfile(p):
            return p
    return None


def _overwrite_move(src, dst):
    """用 src 覆盖 dst 并移除 src（支持跨盘）。"""
    try:
        os.replace(src, dst)
        return True
    except OSError:
        pass
    try:
        shutil.copy2(src, dst)
        os.remove(src)
        return True
    except Exception:
        return False


def _resolve_shortcut_targets(paths):
    """批量解析 .lnk 的目标与参数（用于识别同一个程序产生的重复快捷方式）。"""
    paths = [p for p in paths if os.path.isfile(p)]
    if not paths:
        return {}
    lines = ["[Console]::OutputEncoding = [System.Text.Encoding]::UTF8",
             "$sh = New-Object -ComObject WScript.Shell"]
    for p in paths:
        esc = p.replace("'", "''")
        lines.append(
            "try { $s=$sh.CreateShortcut('%s'); "
            "Write-Output ('%s' + \"`t\" + $s.TargetPath + \"`t\" + "
            "$s.Arguments) } catch {}" % (esc, esc))
    try:
        cp = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass",
             "-Command", "; ".join(lines)],
            capture_output=True, timeout=25, creationflags=CREATE_NO_WINDOW)
        text = cp.stdout.decode("utf-8", "replace")
    except Exception:
        return {}
    out = {}
    for line in text.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        p = parts[0].strip()
        target = parts[1].strip()
        args = parts[2].strip() if len(parts) > 2 else ""
        if p and target:
            out[os.path.normcase(os.path.abspath(p))] = (
                os.path.normcase(os.path.abspath(target)).lower(),
                args.lower())
    return out


def cleanup_duplicate_shortcuts():
    """清理历史遗留的重复快捷方式（同名跨桌面目录或 "xxx (1).lnk" 副本）。

    仅当多个快捷方式的目标与参数完全一致时才删除较旧的一份，避免误删。
    """
    try:
        migrate_legacy_root()
    except Exception:
        pass
    groups = []
    all_lnk = []
    scan_dirs = list(_desktop_dirs())
    root = box_root()
    if os.path.isdir(root):
        for cat in CAT_NAMES:
            cd = os.path.join(root, cat)
            if os.path.isdir(cd):
                scan_dirs.append(cd)
    for d in scan_dirs:
        try:
            for name in os.listdir(d):
                if name.lower().endswith(".lnk"):
                    p = os.path.join(d, name)
                    if os.path.isfile(p):
                        all_lnk.append(p)
        except Exception:
            pass
    # 1) 桌面（用户/公共）与抽屉中同名的快捷方式
    by_name = {}
    for p in all_lnk:
        by_name.setdefault(os.path.basename(p).lower(), []).append(p)
    for items in by_name.values():
        if len(items) > 1:
            groups.append(items)
    # 2) "名称 (1).lnk" 与 "名称.lnk" 同时存在
    by_lower = {}
    for p in all_lnk:
        by_lower.setdefault(os.path.basename(p).lower(), p)
    suffix_re = re.compile(r"^(.*) \((\d+)\)\.lnk$", re.IGNORECASE)
    for p in all_lnk:
        m = suffix_re.match(os.path.basename(p))
        if not m:
            continue
        base_name = (m.group(1) + ".lnk").lower()
        base = by_lower.get(base_name)
        if base:
            groups.append([base, p])
    if not groups:
        return 0
    paths = []
    for g in groups:
        for p in g:
            if p not in paths:
                paths.append(p)
    infos = _resolve_shortcut_targets(paths)
    removed = 0
    for items in groups:
        valid = []
        for p in items:
            info = infos.get(os.path.normcase(os.path.abspath(p)))
            if info:
                valid.append((p, info))
        if len(valid) < 2:
            continue
        sigs = {info for _p, info in valid}
        if len(sigs) != 1:
            continue
        # 保留最新的一份；时间相同时保留不带 (n) 后缀的
        def _mtime(p):
            try:
                return os.path.getmtime(p)
            except OSError:
                return 0.0
        valid.sort(key=lambda pair: (
            _mtime(pair[0]),
            " (" not in os.path.splitext(os.path.basename(pair[0]))[0]
        ), reverse=True)
        for p, _info in valid[1:]:
            try:
                if os.path.isfile(p):
                    os.remove(p)
                    removed += 1
            except Exception:
                pass
    if removed:
        _refresh_desktop()
    return removed


def box_root():
    return os.path.join(_desktop_root(), STORAGE_DIR_NAME)


def legacy_box_root():
    return os.path.join(_desktop_root(), BOX_ROOT_NAME)


def _hide(path):
    try:
        ctypes.windll.kernel32.SetFileAttributesW(str(path), _HIDDEN_ATTR)
    except Exception:
        pass


def _refresh_desktop():
    try:
        win_api.refresh_desktop()
    except Exception:
        pass


def _normalize_root(root):
    """把数据目录根部不属于分类子目录的杂项归入对应分类目录。"""
    moved = 0
    try:
        names = os.listdir(root)
    except Exception:
        return 0
    for name in names:
        src = os.path.join(root, name)
        if name in CAT_NAMES and os.path.isdir(src):
            continue
        cat = classify(src)
        dst_cd = os.path.join(root, cat)
        try:
            os.makedirs(dst_cd, exist_ok=True)
            shutil.move(src, unique_path(os.path.join(dst_cd, name)))
            moved += 1
        except Exception:
            pass
    return moved


def migrate_legacy_root():
    """把旧版本留在桌面上的「桌面格子」内容迁移到隐藏数据目录。

    同盘目录直接改名（瞬间完成）；若新目录已存在则逐项合并。
    返回迁移条目数（用于判断是否发生了迁移）。
    """
    legacy = legacy_box_root()
    root = box_root()
    if not os.path.isdir(legacy):
        if os.path.isdir(root):
            _hide(root)
            extra = _normalize_root(root)
            if extra:
                _refresh_desktop()
                return extra
        return 0
    if not os.path.exists(root):
        try:
            os.rename(legacy, root)
            _hide(root)
            _normalize_root(root)
            _refresh_desktop()
            return 1
        except Exception:
            pass
    try:
        os.makedirs(root, exist_ok=True)
        _hide(root)
    except Exception:
        return 0
    moved = 0
    for cat in CAT_NAMES:
        src_cd = os.path.join(legacy, cat)
        if not os.path.isdir(src_cd):
            continue
        dst_cd = os.path.join(root, cat)
        try:
            os.makedirs(dst_cd, exist_ok=True)
        except Exception:
            continue
        try:
            names = os.listdir(src_cd)
        except Exception:
            continue
        for name in names:
            src = os.path.join(src_cd, name)
            dst = unique_path(os.path.join(dst_cd, name))
            try:
                shutil.move(src, dst)
                moved += 1
            except Exception:
                pass
        try:
            if not os.listdir(src_cd):
                os.rmdir(src_cd)
        except Exception:
            pass
    # 旧目录里剩余的杂项（用户手动放入的非分类项）也一并迁入
    moved += _normalize_root(root)
    try:
        if os.path.isdir(legacy) and not os.listdir(legacy):
            os.rmdir(legacy)
    except Exception:
        pass
    _hide(root)
    if moved:
        _refresh_desktop()
    return moved


def scan_loose_desktop():
    """桌面根目录上尚未归类的文件（不含隐藏抽屉数据目录）。"""
    result = {n: [] for n in CAT_NAMES}
    seen = set()
    skip = (BOX_ROOT_NAME.lower(), STORAGE_DIR_NAME.lower())
    for d in win_api.get_desktop_dirs():
        try:
            for name in os.listdir(d):
                full = os.path.join(d, name)
                if full in seen:
                    continue
                seen.add(full)
                low = name.lower()
                if low in ("desktop.ini", ".ds_store"):
                    continue
                if low in skip:
                    continue
                result[classify(full)].append(full)
        except Exception:
            pass
    return result


def scan_desktop():
    """所有抽屉内容 = 隐藏数据目录里的已归类文件 + 桌面根目录未归类文件。"""
    migrate_legacy_root()
    result = {n: [] for n in CAT_NAMES}
    seen = set()
    root = box_root()
    if os.path.isdir(root):
        for cat in CAT_NAMES:
            cd = os.path.join(root, cat)
            if not os.path.isdir(cd):
                continue
            try:
                for name in os.listdir(cd):
                    full = os.path.join(cd, name)
                    if full in seen:
                        continue
                    seen.add(full)
                    result[cat].append(full)
            except Exception:
                pass
    loose = scan_loose_desktop()
    for cat, items in loose.items():
        for full in items:
            if full in seen:
                continue
            seen.add(full)
            result[cat].append(full)
    return result


def organize_now():
    """把桌面未归类文件移入对应分类抽屉，返回 (moved, failed)。"""
    migrate_legacy_root()
    root = box_root()
    try:
        os.makedirs(root, exist_ok=True)
        _hide(root)
    except Exception:
        pass
    loose = scan_loose_desktop()
    moved = 0
    failed = 0
    for cat, items in loose.items():
        if not items:
            continue
        cd = os.path.join(root, cat)
        try:
            os.makedirs(cd, exist_ok=True)
        except Exception:
            failed += len(items)
            continue
        for src in items:
            name = os.path.basename(src)
            dst = os.path.join(cd, name)
            if os.path.exists(dst) and is_shortcut(src) and is_shortcut(dst):
                # 重装/升级软件后同名快捷方式：保留较新的一份，不生成 "(1)" 副本
                try:
                    if os.path.getmtime(src) >= os.path.getmtime(dst):
                        if _overwrite_move(src, dst):
                            moved += 1
                    else:
                        os.remove(src)
                        moved += 1
                    continue
                except Exception:
                    pass
            dst = unique_path(dst)
            try:
                shutil.move(src, dst)
                moved += 1
            except Exception:
                failed += 1
    _hide(root)
    _refresh_desktop()
    return moved, failed


def restore_to_desktop():
    """把抽屉里的文件全部还原回桌面根目录，返回还原数量。"""
    migrate_legacy_root()
    root = box_root()
    if not os.path.isdir(root):
        return 0
    desktop = win_api.get_desktop_dirs()[0]
    restored = 0
    for cat in CAT_NAMES:
        cd = os.path.join(root, cat)
        if not os.path.isdir(cd):
            continue
        for name in os.listdir(cd):
            src = os.path.join(cd, name)
            if is_shortcut(src):
                existing = _find_desktop_shortcut(name)
                if existing:
                    # 桌面（含公共桌面）已有同名快捷方式：保留较新的，避免还原出两个图标
                    try:
                        if os.path.getmtime(src) > os.path.getmtime(existing) + 1:
                            if _overwrite_move(src, existing):
                                restored += 1
                        else:
                            os.remove(src)
                    except Exception:
                        pass
                    continue
            dst = unique_path(os.path.join(desktop, name))
            try:
                shutil.move(src, dst)
                restored += 1
            except Exception:
                pass
        try:
            if not os.listdir(cd):
                os.rmdir(cd)
        except Exception:
            pass
    try:
        if os.path.isdir(root) and not os.listdir(root):
            os.rmdir(root)
    except Exception:
        pass
    _refresh_desktop()
    return restored
