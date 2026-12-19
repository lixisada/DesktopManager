# -*- coding: utf-8 -*-
"""上传文件文本提取：纯文本 / 代码 / DOCX / XLSX / PPTX（仅标准库）。"""
import html as html_lib
import os
import re
import zipfile
import xml.etree.ElementTree as ET

MAX_FILE_BYTES = 10 * 1024 * 1024
TEXT_EXTS = {
    ".txt", ".md", ".markdown", ".json", ".csv", ".tsv", ".log", ".py",
    ".js", ".ts", ".jsx", ".tsx", ".html", ".htm", ".xml", ".yaml", ".yml",
    ".ini", ".cfg", ".conf", ".bat", ".cmd", ".ps1", ".sql", ".css", ".java",
    ".c", ".cpp", ".h", ".hpp", ".go", ".rs", ".toml", ".properties",
    ".rst", ".tex", ".env", ".gitignore",
}
W_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
S_NS = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
A_NS = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R_NS = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"


class DocError(Exception):
    """文件读取失败，可直接展示给用户。"""


def _decode(raw):
    for enc in ("utf-8-sig", "utf-8", "gb18030", "utf-16"):
        try:
            return raw.decode(enc)
        except Exception:
            continue
    return raw.decode("utf-8", "replace")


def _strip_html(text):
    text = re.sub(r"(?is)<(script|style|noscript)[^>]*>.*?</\1>", " ", text)
    text = re.sub(r"(?s)<[^>]+>", " ", text)
    text = html_lib.unescape(text).replace("\xa0", " ")
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n\n", text)
    return text.strip()


def _docx_text(path):
    try:
        with zipfile.ZipFile(path) as z:
            raw = z.read("word/document.xml")
    except Exception as e:
        raise DocError("无法读取 DOCX：%s" % e)
    try:
        root = ET.fromstring(raw)
    except Exception as e:
        raise DocError("DOCX 内容损坏：%s" % e)
    paras = []
    for p in root.iter(W_NS + "p"):
        txt = "".join(t.text or "" for t in p.iter(W_NS + "t"))
        paras.append(txt)
    return "\n".join(paras)


def _xlsx_shared(z):
    shared = []
    if "xl/sharedStrings.xml" not in z.namelist():
        return shared
    try:
        root = ET.fromstring(z.read("xl/sharedStrings.xml"))
    except Exception:
        return shared
    for si in root.iter(S_NS + "si"):
        shared.append("".join(t.text or "" for t in si.iter(S_NS + "t")))
    return shared


def _xlsx_text(path):
    try:
        with zipfile.ZipFile(path) as z:
            shared = _xlsx_shared(z)
            names = set(z.namelist())
            rels = {}
            if "xl/_rels/workbook.xml.rels" in names:
                try:
                    rroot = ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))
                    for rel in rroot:
                        rid = rel.attrib.get("Id")
                        target = rel.attrib.get("Target") or ""
                        if rid:
                            rels[rid] = target.lstrip("/")
                except Exception:
                    pass
            sheets = []
            if "xl/workbook.xml" in names:
                try:
                    wb = ET.fromstring(z.read("xl/workbook.xml"))
                    for sh in wb.iter(S_NS + "sheet"):
                        nm = sh.attrib.get("name") or "Sheet"
                        rid = sh.attrib.get(R_NS + "id") or ""
                        target = rels.get(rid, "")
                        if target and not target.startswith("xl/"):
                            target = "xl/" + target
                        if target in names:
                            sheets.append((nm, target))
                except Exception:
                    pass
            if not sheets:
                sheets = [(os.path.basename(n).replace(".xml", ""), n)
                          for n in sorted(names)
                          if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")]
            blocks = []
            for name, member in sheets:
                try:
                    root = ET.fromstring(z.read(member))
                except Exception:
                    continue
                rows = []
                for row in root.iter(S_NS + "row"):
                    vals = []
                    for c in row.findall(S_NS + "c"):
                        ctype = c.attrib.get("t")
                        v = c.find(S_NS + "v")
                        val = v.text if v is not None and v.text else ""
                        if ctype == "s":
                            try:
                                val = shared[int(val)]
                            except Exception:
                                val = ""
                        elif ctype == "inlineStr":
                            val = "".join(t.text or "" for t in c.iter(S_NS + "t"))
                        vals.append(val)
                    if any(x.strip() for x in vals):
                        rows.append("\t".join(vals))
                if rows:
                    blocks.append("[工作表：%s]\n%s" % (name, "\n".join(rows)))
            return "\n\n".join(blocks)
    except DocError:
        raise
    except Exception as e:
        raise DocError("无法读取 XLSX：%s" % e)


def _pptx_text(path):
    try:
        with zipfile.ZipFile(path) as z:
            slides = []
            for name in z.namelist():
                m = re.match(r"^ppt/slides/slide(\d+)\.xml$", name)
                if m:
                    slides.append((int(m.group(1)), name))
            slides.sort()
            blocks = []
            for idx, name in slides:
                try:
                    root = ET.fromstring(z.read(name))
                except Exception:
                    continue
                paras = []
                for p in root.iter(A_NS + "p"):
                    txt = "".join(t.text or "" for t in p.iter(A_NS + "t"))
                    if txt.strip():
                        paras.append(txt)
                if paras:
                    blocks.append("[幻灯片 %d]\n%s" % (idx, "\n".join(paras)))
            return "\n\n".join(blocks)
    except Exception as e:
        raise DocError("无法读取 PPTX：%s" % e)


def extract_text(path, max_chars=15000):
    """读取文件文本，返回 {"text", "chars", "truncated", "ext"}。"""
    if not os.path.isfile(path):
        raise DocError("文件不存在")
    size = os.path.getsize(path)
    if size > MAX_FILE_BYTES:
        raise DocError("文件过大（超过 %d MB），请缩减后重试"
                       % (MAX_FILE_BYTES // 1024 // 1024))
    ext = os.path.splitext(path)[1].lower()
    if ext == ".pdf":
        raise DocError("暂不支持直接读取 PDF，请先转为 DOCX / 文本 / 表格后上传")
    if ext in (".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp", ".ico"):
        raise DocError("当前模型为文本对话模式，暂不支持读取图片，请粘贴文字内容")
    if ext == ".docx":
        text = _docx_text(path)
    elif ext == ".xlsx":
        text = _xlsx_text(path)
    elif ext == ".pptx":
        text = _pptx_text(path)
    elif ext in (".html", ".htm"):
        with open(path, "rb") as f:
            text = _strip_html(_decode(f.read()))
    else:
        try:
            with open(path, "rb") as f:
                raw = f.read()
        except Exception as e:
            raise DocError("无法读取文件：%s" % e)
        if b"\x00" in raw[:2048] and ext not in TEXT_EXTS:
            raise DocError("暂不支持读取该文件类型（%s）" % (ext or "未知"))
        text = _decode(raw)
        if ext not in TEXT_EXTS and b"\x00" in raw[:2048]:
            raise DocError("暂不支持读取该文件类型（%s）" % (ext or "未知"))
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+\n", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if not text:
        raise DocError("文件内容为空或无法提取文字")
    total = len(text)
    truncated = total > max_chars
    if truncated:
        text = text[:max_chars] + "\n…（内容过长，已截断，仅保留前 %d 字）" % max_chars
    return {
        "text": text,
        "chars": total,
        "truncated": truncated,
        "ext": ext,
    }
