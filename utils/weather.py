# -*- coding: utf-8 -*-
"""极简天气获取（wttr.in，无需 API Key）。"""
import json
import ssl
import time
import urllib.parse
import urllib.request

_TIMEOUT = 12
_CACHE = {"key": None, "time": 0.0, "data": None}

_CODE_ZH = {
    113: "晴", 116: "局部多云", 119: "多云", 122: "阴", 143: "薄雾", 146: "烟霾",
    176: "局部有雨", 179: "局部有雪", 182: "局部雨夹雪", 185: "局部冻毛毛雨",
    200: "雷阵雨", 227: "吹雪", 230: "暴风雪", 248: "雾", 260: "冻雾",
    263: "局部小毛毛雨", 266: "毛毛雨", 281: "冻毛毛雨", 284: "强冻毛毛雨",
    293: "局部小雨", 296: "小雨", 299: "间歇中雨", 302: "中雨",
    305: "间歇大雨", 308: "大雨", 311: "小冻雨", 314: "中到大冻雨",
    317: "小雨夹雪", 320: "中到大雨夹雪", 323: "局部小雪", 326: "小雪",
    329: "局部中雪", 332: "中雪", 335: "局部大雪", 338: "大雪",
    350: "冰粒", 353: "小阵雨", 356: "中到大阵雨", 359: "暴雨",
    362: "小阵雨夹雪", 365: "中到大阵雨夹雪", 368: "小阵雪",
    371: "中到大阵雪", 374: "小冰粒阵雨", 377: "中到大冰粒阵雨",
    386: "局部雷阵雨", 389: "中到大雷阵雨", 392: "局部雷阵雪",
    395: "中到大雷阵雪",
}


class WeatherError(Exception):
    pass


def get_cached(city="", max_age=1800):
    key = (city or "").strip()
    if (_CACHE.get("data") and _CACHE.get("key") == key and
            time.time() - _CACHE.get("time", 0) <= max_age):
        return dict(_CACHE["data"])
    return None


def _translate(code, raw_desc, lang_value):
    raw = (raw_desc or "").strip()
    zh = (lang_value or "").strip()
    # wttr.in 的 lang_zh 部分天气有中文，若仍为纯英文则用本地映射
    if zh and any("\u4e00" <= ch <= "\u9fff" for ch in zh):
        return zh
    try:
        return _CODE_ZH[int(code)]
    except Exception:
        return raw or zh or "未知"


def fetch_weather(city=""):
    city = (city or "").strip()
    base = "https://wttr.in/"
    if city:
        url = base + urllib.parse.quote(city) + "?format=j1&lang=zh"
    else:
        url = base + "?format=j1&lang=zh"
    req = urllib.request.Request(url, headers={
        "User-Agent": "curl/8.0",
        "Accept": "application/json",
    })
    try:
        with urllib.request.urlopen(req, timeout=_TIMEOUT,
                                    context=ssl.create_default_context()) as r:
            raw = r.read()
    except Exception as e:
        raise WeatherError("无法连接天气服务：%s" % e)
    try:
        payload = json.loads(raw.decode("utf-8", "replace"))
        cond = (payload.get("current_condition") or [{}])[0]
        code = cond.get("weatherCode") or ""
        desc_list = cond.get("weatherDesc") or [{}]
        raw_desc = (desc_list[0] or {}).get("value", "")
        lang_list = cond.get("lang_zh") or [{}]
        lang_val = (lang_list[0] or {}).get("value", "")
        area_list = payload.get("nearest_area") or [{}]
        area_names = (area_list[0] or {}).get("areaName") or [{}]
        area = (area_names[0] or {}).get("value", "") or city or ""
        temp = int(round(float(cond.get("temp_C", "0"))))
        feels = int(round(float(cond.get("FeelsLikeC", temp))))
        humidity = str(cond.get("humidity", "") or "").strip()
        data = {
            "city": city if city else (area.strip() or "本地"),
            "desc": _translate(code, raw_desc, lang_val),
            "temp": temp,
            "feels": feels,
            "humidity": humidity,
            "code": str(code),
            "updated": time.time(),
        }
    except WeatherError:
        raise
    except Exception as e:
        raise WeatherError("天气数据解析失败：%s" % e)
    key = city
    _CACHE.update({"key": key, "time": time.time(), "data": dict(data)})
    return data
