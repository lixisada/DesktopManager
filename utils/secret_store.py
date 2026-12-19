# -*- coding: utf-8 -*-
"""AI API Key 安全存储：写入 Windows 凭据管理器，不保存到 config.json。"""
TARGET = "DesktopManager/AI_API_Key"


def _win32cred():
    import win32cred
    return win32cred


def get_api_key(target=TARGET):
    """读取已保存的 API Key；不存在或读取失败返回空字符串。"""
    try:
        wc = _win32cred()
        cred = wc.CredRead(target, wc.CRED_TYPE_GENERIC)
        blob = cred.get("CredentialBlob")
        if isinstance(blob, bytes):
            for enc in ("utf-16-le", "utf-8"):
                try:
                    return blob.decode(enc).rstrip("\x00")
                except Exception:
                    pass
        return str(blob or "")
    except Exception:
        return ""


def has_api_key(target=TARGET):
    return bool(get_api_key(target))


def set_api_key(key, target=TARGET):
    """保存 API Key；传空字符串等价于删除。返回是否成功。"""
    key = (key or "").strip()
    if not key:
        delete_api_key(target)
        return True
    try:
        wc = _win32cred()
        wc.CredWrite({
            "Type": wc.CRED_TYPE_GENERIC,
            "TargetName": target,
            "CredentialBlob": key,
            "Comment": "桌面管家 AI 助手 API Key",
            "Persist": wc.CRED_PERSIST_LOCAL_MACHINE,
            "UserName": "DesktopManager",
        }, 0)
        return True
    except Exception:
        return False


def delete_api_key(target=TARGET):
    try:
        wc = _win32cred()
        wc.CredDelete(target, wc.CRED_TYPE_GENERIC)
    except Exception:
        pass
    return True
