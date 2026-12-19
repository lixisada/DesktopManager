# -*- coding: utf-8 -*-
"""邮箱协议客户端：IMAP 收信 + SMTP 发信（仅标准库）。

邮箱密码/授权码通过 Windows 凭据管理器保存（DesktopManager/Mail/<账号ID>）。
"""
import base64
import email
import imaplib
import mimetypes
import re
import smtplib
import ssl
import time
import uuid
from email import policy
from email.header import decode_header, make_header
from email.message import EmailMessage
from email.parser import BytesParser
from email.utils import (formataddr, formatdate, getaddresses, make_msgid,
                         parsedate_to_datetime)

from utils import secret_store

MAIL_TIMEOUT = 20
SMTP_TIMEOUT = 25

PRESETS = [
    {
        "name": "QQ 邮箱",
        "imap_host": "imap.qq.com", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "smtp.qq.com", "smtp_port": 465, "smtp_enc": "ssl",
        "hint": "QQ 邮箱需在网页版「设置 → 账户」开启 IMAP/SMTP，并使用授权码登录",
    },
    {
        "name": "网易 163 邮箱",
        "imap_host": "imap.163.com", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "smtp.163.com", "smtp_port": 465, "smtp_enc": "ssl",
        "hint": "163 邮箱需开启 IMAP/SMTP 并使用客户端授权码",
    },
    {
        "name": "网易 126 邮箱",
        "imap_host": "imap.126.com", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "smtp.126.com", "smtp_port": 465, "smtp_enc": "ssl",
        "hint": "126 邮箱需开启 IMAP/SMTP 并使用客户端授权码",
    },
    {
        "name": "阿里邮箱",
        "imap_host": "imap.aliyun.com", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "smtp.aliyun.com", "smtp_port": 465, "smtp_enc": "ssl",
        "hint": "阿里企业邮箱请把 IMAP/SMTP 改为 imap.qiye.aliyun.com / smtp.qiye.aliyun.com",
    },
    {
        "name": "Gmail",
        "imap_host": "imap.gmail.com", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "smtp.gmail.com", "smtp_port": 587, "smtp_enc": "starttls",
        "hint": "Gmail 通常需要开启两步验证并使用「应用专用密码」",
    },
    {
        "name": "Outlook / Office365",
        "imap_host": "outlook.office365.com", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "smtp.office365.com", "smtp_port": 587, "smtp_enc": "starttls",
        "hint": "微软已逐步关闭基础认证，若登录失败需改用支持 OAuth2 的客户端",
    },
    {
        "name": "自定义",
        "imap_host": "", "imap_port": 993, "imap_ssl": True,
        "smtp_host": "", "smtp_port": 465, "smtp_enc": "ssl",
        "hint": "手动填写 IMAP / SMTP 服务器地址与端口",
    },
]


class MailError(Exception):
    """可直接展示给用户的邮箱错误。"""


def preset_by_name(name):
    for p in PRESETS:
        if p["name"] == name:
            return dict(p)
    return dict(PRESETS[-1])


def credential_target(account_id):
    return "DesktopManager/Mail/%s" % account_id


def get_account_password(account_id):
    return secret_store.get_api_key(credential_target(account_id))


def set_account_password(account_id, password):
    return secret_store.set_api_key(password or "", credential_target(account_id))


def delete_account_password(account_id):
    return secret_store.delete_api_key(credential_target(account_id))


def new_account_id():
    return uuid.uuid4().hex[:12]


# ---------------------------------------------------------------- 工具函数
def decode_mutf7(s):
    """解码 IMAP 文件夹名使用的 modified UTF-7。"""
    out = []
    i = 0
    while i < len(s):
        c = s[i]
        if c == "&":
            j = s.find("-", i + 1)
            if j < 0:
                out.append("&")
                break
            chunk = s[i + 1:j]
            if not chunk:
                out.append("&")
            else:
                b64 = chunk.replace(",", "/")
                b64 += "=" * ((4 - len(b64) % 4) % 4)
                try:
                    raw = base64.b64decode(b64)
                    out.append(raw.decode("utf-16-be"))
                except Exception:
                    out.append(s[i:j + 1])
            i = j + 1
        else:
            out.append(c)
            i += 1
    return "".join(out)


def encode_mutf7(s):
    """把文件夹名编码为 IMAP modified UTF-7。"""
    res = []
    buf = []

    def flush():
        if not buf:
            return
        raw = "".join(buf).encode("utf-16-be")
        b64 = base64.b64encode(raw).decode("ascii").rstrip("=").replace("/", ",")
        res.append("&" + b64 + "-")
        buf.clear()

    for ch in s:
        if ch == "&":
            flush()
            res.append("&-")
        elif 0x20 <= ord(ch) <= 0x7E:
            flush()
            res.append(ch)
        else:
            buf.append(ch)
    flush()
    return "".join(res)


def decode_mime_header(value):
    if value is None:
        return ""
    try:
        return str(make_header(decode_header(str(value))))
    except Exception:
        return str(value)


def _decode_bytes(data):
    if isinstance(data, str):
        return data
    for enc in ("utf-8", "gb18030", "latin-1"):
        try:
            return data.decode(enc)
        except Exception:
            continue
    return data.decode("utf-8", "replace")


def _imap_error(data):
    if isinstance(data, (list, tuple)):
        return "；".join(_decode_bytes(x) for x in data if x)
    return _decode_bytes(data or b"")


def _folder_display(raw_name, flags=""):
    fl = (flags or "").lower()
    if raw_name.upper() == "INBOX":
        return "收件箱"
    if "\\sent" in fl:
        return "已发送"
    if "\\drafts" in fl:
        return "草稿箱"
    if "\\trash" in fl or "\\deleted" in fl:
        return "已删除"
    if "\\junk" in fl or "\\spam" in fl:
        return "垃圾邮件"
    return decode_mutf7(raw_name)


def _imap_connect(account, password):
    host = (account.get("imap_host") or "").strip()
    if not host:
        raise MailError("未配置 IMAP 服务器地址")
    if not password:
        raise MailError("未提供邮箱密码或授权码")
    port = int(account.get("imap_port") or 993)
    username = account.get("username") or account.get("email") or ""
    try:
        if account.get("imap_ssl", True):
            conn = imaplib.IMAP4_SSL(host, port,
                                     ssl_context=ssl.create_default_context(),
                                     timeout=MAIL_TIMEOUT)
        else:
            conn = imaplib.IMAP4(host, port, timeout=MAIL_TIMEOUT)
        typ, data = conn.login(username, password)
        if typ != "OK":
            try:
                conn.logout()
            except Exception:
                pass
            raise MailError("IMAP 登录失败：%s" % _imap_error(data))
        # QQ / 网易邮箱要求客户端声明 ID，否则可能返回 Unsafe Login
        try:
            if "ID" not in imaplib.Commands:
                imaplib.Commands["ID"] = ("AUTH",)
            conn._simple_command(
                "ID", '("name" "DesktopManager" "version" "2.4.1" '
                      '"vendor" "DesktopManager")')
        except Exception:
            pass
        return conn
    except MailError:
        raise
    except imaplib.IMAP4.error as e:
        raise MailError("IMAP 登录失败：%s" % _decode_bytes(str(e)))
    except ssl.SSLError as e:
        raise MailError("IMAP SSL 连接失败：%s" % e)
    except OSError as e:
        raise MailError("无法连接 IMAP 服务器 %s:%s：%s" % (host, port, e))


def _parse_list_line(line):
    m = re.match(r'^\(([^)]*)\)\s+(?:"[^"]*"|NIL)\s+(.*)$', line.strip())
    if not m:
        return None, None
    flags = m.group(1)
    name = m.group(2).strip()
    if name.startswith('"') and name.endswith('"'):
        name = name[1:-1].replace('\\"', '"').replace("\\\\", "\\")
    return flags, name


def _find_sent_folder(conn):
    try:
        typ, data = conn.list()
        if typ != "OK":
            return ""
        for raw in data or []:
            line = _decode_bytes(raw)
            flags, name = _parse_list_line(line)
            if not name:
                continue
            if "\\sent" in (flags or "").lower() or \
                    decode_mutf7(name).lower() in ("sent", "sent items", "sent messages", "已发送"):
                return name
    except Exception:
        pass
    return ""


def list_folders(account, password):
    conn = _imap_connect(account, password)
    try:
        typ, data = conn.list()
        if typ != "OK":
            raise MailError("读取文件夹失败：%s" % _imap_error(data))
        folders = []
        for raw in data or []:
            line = _decode_bytes(raw)
            flags, name = _parse_list_line(line)
            if not name or "\\noselect" in (flags or "").lower():
                continue
            folders.append({
                "raw": name,
                "name": decode_mutf7(name),
                "display": _folder_display(name, flags),
                "flags": flags or "",
            })
        if not any(f["raw"].upper() == "INBOX" for f in folders):
            folders.insert(0, {"raw": "INBOX", "name": "INBOX",
                               "display": "收件箱", "flags": ""})
        folders.sort(key=lambda f: (0 if f["raw"].upper() == "INBOX" else 1,
                                    f["display"]))
        return folders
    finally:
        try:
            conn.logout()
        except Exception:
            pass


def _summary_from_header(raw_header, uid, flags, size):
    msg = BytesParser(policy=policy.default).parsebytes(raw_header or b"")
    subject = decode_mime_header(msg.get("Subject")) or "(无主题)"
    from_ = decode_mime_header(msg.get("From"))
    to_ = decode_mime_header(msg.get("To"))
    date_raw = _decode_bytes(msg.get("Date") or "") if msg.get("Date") else ""
    ts = 0.0
    date_str = date_raw
    if date_raw:
        try:
            dt = parsedate_to_datetime(date_raw)
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=None)
                ts = dt.timestamp()
            else:
                ts = dt.timestamp()
                dt = dt.astimezone()
            date_str = dt.strftime("%Y-%m-%d %H:%M")
        except Exception:
            pass
    return {
        "uid": int(uid),
        "subject": subject,
        "from": from_,
        "to": to_,
        "date": date_str,
        "timestamp": ts,
        "seen": "\\Seen" in (flags or ""),
        "flags": flags or "",
        "size": int(size or 0),
    }


def parse_fetch_items(res, folder="INBOX"):
    """解析 imaplib UID FETCH 返回的头部数据，返回邮件摘要列表。"""
    found = {}
    for item in res or []:
        if not isinstance(item, tuple) or len(item) < 2:
            continue
        meta = _decode_bytes(item[0])
        raw = item[1] if isinstance(item[1], (bytes, bytearray)) else b""
        um = re.search(r"UID\s+(\d+)", meta)
        if not um:
            continue
        uid = um.group(1)
        fm = re.search(r"FLAGS\s+\(([^)]*)\)", meta)
        sm = re.search(r"RFC822\.SIZE\s+(\d+)", meta)
        entry = _summary_from_header(raw, uid,
                                     fm.group(1) if fm else "",
                                     sm.group(1) if sm else 0)
        entry["folder"] = folder
        found[int(uid)] = entry
    return sorted(found.values(), key=lambda m: m["uid"], reverse=True)


def list_messages(account, password, folder="INBOX", limit=60):
    conn = _imap_connect(account, password)
    try:
        typ, data = conn.select(folder, readonly=True)
        if typ != "OK":
            raise MailError("打开文件夹失败：%s" % _imap_error(data))
        typ, data = conn.uid("SEARCH", None, "ALL")
        if typ != "OK":
            raise MailError("搜索邮件失败：%s" % _imap_error(data))
        raw_uids = (data[0] if data else b"") or b""
        uids = raw_uids.split()[-int(limit):]
        if not uids:
            return []
        uidset = ",".join(_decode_bytes(u).strip() for u in uids)
        typ, res = conn.uid(
            "FETCH", uidset,
            "(UID FLAGS RFC822.SIZE BODY.PEEK[HEADER.FIELDS (FROM TO SUBJECT DATE)])")
        if typ != "OK":
            raise MailError("读取邮件列表失败：%s" % _imap_error(res))
        items = parse_fetch_items(res, folder=folder)
        return items
    finally:
        try:
            conn.logout()
        except Exception:
            pass


def _part_text(part):
    try:
        payload = part.get_payload(decode=True)
    except Exception:
        payload = None
    if payload is None:
        try:
            payload = str(part.get_payload() or "").encode("utf-8")
        except Exception:
            payload = b""
    charset = part.get_content_charset() or ""
    for enc in ([charset] if charset else []) + ["utf-8", "gb18030"]:
        try:
            return payload.decode(enc)
        except Exception:
            continue
    return payload.decode("utf-8", "replace")


def extract_message_data(msg):
    """从 email.message 中提取正文文本 / HTML 与附件列表（纯函数，便于测试）。"""
    body_text = ""
    body_html = ""
    attachments = []
    for part in msg.walk():
        if part.is_multipart():
            continue
        ctype = (part.get_content_type() or "").lower()
        filename = part.get_filename()
        if filename:
            filename = decode_mime_header(filename)
            data = part.get_payload(decode=True)
            if data is None:
                data = b""
            attachments.append({
                "filename": filename,
                "size": len(data),
                "content_type": ctype,
                "data": data,
            })
            continue
        if ctype == "text/plain" and not body_text:
            body_text = _part_text(part)
        elif ctype == "text/html" and not body_html:
            body_html = _part_text(part)
    return {
        "body_text": body_text,
        "body_html": body_html,
        "attachments": attachments,
    }


def fetch_message(account, password, folder, uid):
    conn = _imap_connect(account, password)
    try:
        typ, data = conn.select(folder, readonly=True)
        if typ != "OK":
            raise MailError("打开文件夹失败：%s" % _imap_error(data))
        typ, res = conn.uid("FETCH", str(uid), "(BODY.PEEK[])")
        raw = None
        if typ == "OK":
            for item in res or []:
                if isinstance(item, tuple) and len(item) >= 2:
                    raw = item[1]
                    break
        if raw is None:
            raise MailError("无法读取该邮件内容")
        msg = BytesParser(policy=policy.default).parsebytes(raw)
        data = extract_message_data(msg)
        summary = _summary_from_header(raw.split(b"\r\n\r\n", 1)[0], uid, "", 0)
        return {
            "uid": int(uid),
            "folder": folder,
            "subject": decode_mime_header(msg.get("Subject")) or "(无主题)",
            "from": decode_mime_header(msg.get("From")),
            "to": decode_mime_header(msg.get("To")),
            "cc": decode_mime_header(msg.get("Cc")),
            "date": summary["date"],
            "body_text": data["body_text"],
            "body_html": data["body_html"],
            "attachments": data["attachments"],
        }
    finally:
        try:
            conn.logout()
        except Exception:
            pass


def set_seen(account, password, folder, uid, seen=True):
    conn = _imap_connect(account, password)
    try:
        typ, data = conn.select(folder, readonly=False)
        if typ != "OK":
            raise MailError("打开文件夹失败：%s" % _imap_error(data))
        conn.uid("STORE", str(uid), "+FLAGS" if seen else "-FLAGS", "(\\Seen)")
    finally:
        try:
            conn.logout()
        except Exception:
            pass


# ---------------------------------------------------------------- SMTP 发信
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def parse_recipients(text):
    result = []
    for name, addr in getaddresses([text or ""]):
        addr = (addr or "").strip()
        if not addr:
            continue
        if not _EMAIL_RE.match(addr):
            raise MailError("邮箱地址格式不正确：%s" % addr)
        result.append((name.strip(), addr))
    return result


def build_message(account, to_text, cc_text, subject, body,
                  attachments=None):
    to_list = parse_recipients(to_text)
    cc_list = parse_recipients(cc_text) if (cc_text or "").strip() else []
    if not to_list and not cc_list:
        raise MailError("请填写至少一个收件人")
    email_addr = (account.get("email") or "").strip()
    if not email_addr:
        raise MailError("当前账号缺少邮箱地址")
    display = (account.get("display_name") or account.get("name") or "").strip()
    msg = EmailMessage(policy=policy.SMTP)
    msg["From"] = formataddr((display, email_addr)) if display else email_addr
    msg["To"] = ", ".join(formataddr(p) for p in to_list)
    if cc_list:
        msg["Cc"] = ", ".join(formataddr(p) for p in cc_list)
    msg["Subject"] = subject or "(无主题)"
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid()
    msg.set_content(body or "")
    for att in attachments or []:
        filename = att.get("filename") or "attachment.bin"
        data = att.get("data") or b""
        ctype = mimetypes.guess_type(filename)[0] or "application/octet-stream"
        maintype, subtype = ctype.split("/", 1)
        msg.add_attachment(data, maintype=maintype, subtype=subtype,
                           filename=filename)
    recipients = [addr for _n, addr in to_list + cc_list]
    return msg, email_addr, recipients


def _smtp_connect(account, password):
    host = (account.get("smtp_host") or "").strip()
    if not host:
        raise MailError("未配置 SMTP 服务器地址")
    if not password:
        raise MailError("未提供邮箱密码或授权码")
    port = int(account.get("smtp_port") or 25)
    enc = (account.get("smtp_enc") or ("ssl" if account.get("smtp_ssl", True)
                                      else "starttls")).lower()
    username = account.get("username") or account.get("email") or ""
    try:
        if enc == "ssl":
            server = smtplib.SMTP_SSL(host, port,
                                      context=ssl.create_default_context(),
                                      timeout=SMTP_TIMEOUT)
        else:
            server = smtplib.SMTP(host, port, timeout=SMTP_TIMEOUT)
            server.ehlo()
            if enc == "starttls":
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
        server.login(username, password)
        return server
    except smtplib.SMTPAuthenticationError:
        raise MailError("SMTP 登录失败：账号或密码/授权码不正确")
    except smtplib.SMTPException as e:
        raise MailError("SMTP 错误：%s" % e)
    except ssl.SSLError as e:
        raise MailError("SMTP SSL 连接失败：%s" % e)
    except OSError as e:
        raise MailError("无法连接 SMTP 服务器 %s:%s：%s" % (host, port, e))


def send_mail(account, password, to_text, cc_text, subject, body,
              attachments=None, save_sent=True):
    msg, from_addr, recipients = build_message(
        account, to_text, cc_text, subject, body, attachments)
    server = _smtp_connect(account, password)
    try:
        server.send_message(msg, from_addr=from_addr, to_addrs=recipients)
    except smtplib.SMTPException as e:
        raise MailError("发送失败：%s" % e)
    finally:
        try:
            server.quit()
        except Exception:
            pass
    if save_sent:
        try:
            conn = _imap_connect(account, password)
            try:
                sent = _find_sent_folder(conn)
                if sent:
                    conn.append(sent, "\\Seen",
                                imaplib.Time2Internaldate(time.time()),
                                msg.as_bytes())
            finally:
                try:
                    conn.logout()
                except Exception:
                    pass
        except Exception:
            # 已发送备份失败不影响发信结果
            pass


def test_account(account, password):
    msg = ""
    try:
        conn = _imap_connect(account, password)
        try:
            typ, _ = conn.list()
            if typ != "OK":
                raise MailError("IMAP 无法列出文件夹")
        finally:
            try:
                conn.logout()
            except Exception:
                pass
        msg = "IMAP 登录成功"
    except MailError as e:
        raise MailError("IMAP 检查失败：%s" % e)
    try:
        server = _smtp_connect(account, password)
        try:
            server.noop()
        finally:
            try:
                server.quit()
            except Exception:
                pass
    except MailError as e:
        raise MailError("%s；SMTP 检查失败：%s" % (msg, e))
    return msg + "，SMTP 登录成功"
