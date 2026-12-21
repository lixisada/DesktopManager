# -*- coding: utf-8 -*-
"""OpenAI 兼容协议的最小流式聊天客户端（仅依赖 Python 标准库）。

支持 DeepSeek、OpenAI、通义 DashScope 兼容模式、智谱、Ollama / LM Studio 等
提供 ``/chat/completions`` 且支持 SSE 流式输出的服务。
"""
import json
import socket
import ssl
import urllib.error
import urllib.request

HTTP_TIMEOUT = 60


class AIError(Exception):
    """可直接展示给用户的模型调用错误。"""


class AICancelled(Exception):
    """用户主动停止生成。"""


def normalize_endpoint(base_url):
    """把用户填写的服务地址规范化为 chat/completions 完整接口地址。"""
    base = (base_url or "").strip().rstrip("/")
    if not base:
        raise AIError("尚未配置模型服务地址")
    if not base.lower().startswith(("http://", "https://")):
        base = "https://" + base
    if base.lower().endswith("/chat/completions"):
        return base
    return base + "/chat/completions"


def _extract_text(value):
    """兼容 content 为字符串、数组或对象的情况，统一提取为纯文本。"""
    if isinstance(value, str):
        return value
    if isinstance(value, list):
        parts = []
        for item in value:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                txt = item.get("text")
                if txt is None:
                    txt = item.get("content")
                if isinstance(txt, str):
                    parts.append(txt)
        return "".join(parts)
    if isinstance(value, dict):
        txt = value.get("text")
        if txt is None:
            txt = value.get("content")
        return txt if isinstance(txt, str) else ""
    return ""


def _error_detail(raw):
    if not raw:
        return ""
    try:
        txt = raw.decode("utf-8", "replace")
        data = json.loads(txt)
        err = data.get("error") if isinstance(data, dict) else None
        if isinstance(err, dict):
            msg = err.get("message") or err.get("code") or ""
        elif isinstance(err, str):
            msg = err
        elif isinstance(data, dict):
            msg = data.get("message") or ""
        else:
            msg = ""
        return (msg or txt).strip()[:300]
    except Exception:
        return raw.decode("utf-8", "replace").strip()[:300]


def iter_chat_stream(base_url, api_key, model, messages,
                     temperature=0.7, max_tokens=0, cancel_event=None):
    """发起流式对话并逐段 yield 文本增量；取消时抛出 AICancelled。"""
    url = normalize_endpoint(base_url)
    model = (model or "").strip()
    if not model:
        raise AIError("尚未配置模型名称")

    payload = {
        "model": model,
        "messages": list(messages),
        "stream": True,
    }
    try:
        payload["temperature"] = float(temperature)
    except Exception:
        pass
    if max_tokens:
        try:
            payload["max_tokens"] = int(max_tokens)
        except Exception:
            pass
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream",
        "User-Agent": "DesktopManager-AI",
    }
    if (api_key or "").strip():
        headers["Authorization"] = "Bearer " + api_key.strip()
    req = urllib.request.Request(url, data=body, headers=headers, method="POST")

    if cancel_event is not None and cancel_event.is_set():
        raise AICancelled()

    try:
        resp = urllib.request.urlopen(req, timeout=HTTP_TIMEOUT,
                                      context=ssl.create_default_context())
    except urllib.error.HTTPError as e:
        detail = _error_detail(e.read())
        hints = {
            400: "请求被拒绝",
            401: "API Key 无效或未授权",
            403: "没有访问权限",
            404: "接口地址或模型不存在",
            429: "请求过于频繁或额度不足",
        }
        prefix = hints.get(e.code, "模型服务返回错误")
        raise AIError("%s（HTTP %d）%s"
                      % (prefix, e.code, ("：" + detail) if detail else ""))
    except urllib.error.URLError as e:
        raise AIError("网络连接失败：%s" % (e.reason,))
    except socket.timeout:
        raise AIError("请求超时，请检查网络或模型服务状态")
    except Exception as e:
        raise AIError("无法连接模型服务：%s" % e)

    try:
        ctype = (resp.headers.get("Content-Type") or "").lower()
        if "application/json" in ctype and "event-stream" not in ctype:
            # 兼容不支持流式的服务：一次性返回完整 JSON
            raw = resp.read()
            if cancel_event is not None and cancel_event.is_set():
                raise AICancelled()
            try:
                data = json.loads(raw.decode("utf-8-sig"))
            except Exception:
                raise AIError("模型服务返回了无法解析的内容")
            if isinstance(data, dict) and data.get("error"):
                raise AIError("模型服务返回错误：%s"
                              % _error_detail(raw))
            choices = data.get("choices") or [] if isinstance(data, dict) else []
            if choices:
                msg = choices[0].get("message") or {}
                txt = (_extract_text(msg.get("content"))
                       or _extract_text(msg.get("reasoning_content"))
                       or _extract_text(msg.get("reasoning")))
                if txt:
                    yield txt
            return

        got_content = False
        reasoning_parts = []
        for raw_line in resp:
            if cancel_event is not None and cancel_event.is_set():
                raise AICancelled()
            line = raw_line.decode("utf-8", "replace").strip()
            if not line or line.startswith(":"):
                continue
            if not line.startswith("data:"):
                continue
            data_str = line[5:].strip()
            if data_str == "[DONE]":
                break
            try:
                obj = json.loads(data_str)
            except Exception:
                continue
            if isinstance(obj, dict) and obj.get("error"):
                err = obj.get("error")
                msg = err.get("message") if isinstance(err, dict) else str(err)
                raise AIError("模型服务返回错误：%s" % msg)
            for ch in (obj.get("choices") or [] if isinstance(obj, dict) else []):
                delta = ch.get("delta") or {}
                txt = _extract_text(delta.get("content"))
                if txt:
                    got_content = True
                    yield txt
                else:
                    rtxt = (_extract_text(delta.get("reasoning_content"))
                            or _extract_text(delta.get("reasoning")))
                    if rtxt:
                        reasoning_parts.append(rtxt)
        # 部分推理模型只返回 reasoning_content（或输出受长度限制没有 content）：
        # 若最终没有任何正式回答，则把思考/推理内容作为回答兜底展示，避免界面空白
        if not got_content and reasoning_parts:
            yield "".join(reasoning_parts)
    except AICancelled:
        raise
    except AIError:
        raise
    except socket.timeout:
        raise AIError("读取模型响应超时，请稍后重试")
    except Exception as e:
        raise AIError("读取模型响应失败：%s" % e)
    finally:
        try:
            resp.close()
        except Exception:
            pass
