# -*- coding: utf-8 -*-
"""
剪映国内「文字成片」HTTP 客户端（无键鼠）。

已确认可连通：
  POST https://lv-pc-api.ulikecam.com/lv/v1/text_to_video/submit_generate_video_task
  POST https://lv-pc-api.ulikecam.com/lv/v1/text_to_video/query_generate_video_task
  POST https://lv-pc-api.ulikecam.com/lv/v1/capflow/submit
  ...

完整成片仍需：
  1) 登录 Cookie（sessionid 等）
  2) 一次真实「生成视频」抓包补全 body / 签名头

用法：
  set JY_SESSIONID=...
  python jy_text_to_video_api.py probe
  python jy_text_to_video_api.py submit --script ..\\..\\output\\script_os_live.txt
  python jy_text_to_video_api.py query --event-id 123
  python jy_text_to_video_api.py capcut-link --script ..\\..\\output\\script_os_live.txt
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

DEFAULT_HOST = "https://lv-pc-api.ulikecam.com"
CAPCUT_LINK = "https://www.capcut.com/lv/v1/draft/text_to_video/link"

SUBMIT_PATH = "/lv/v1/text_to_video/submit_generate_video_task"
QUERY_PATH = "/lv/v1/text_to_video/query_generate_video_task"
CAPFLOW_SUBMIT = "/lv/v1/capflow/submit"
CAPFLOW_QUERY = "/lv/v1/capflow/query"


def _device_id() -> str:
    tt = (
        Path(os.environ.get("LOCALAPPDATA", ""))
        / "JianyingPro"
        / "User Data"
        / "TTNet"
        / "tt_net_config.config"
    )
    if tt.exists():
        m = re.search(r"device_id\&#\*(\d+)", tt.read_text(encoding="utf-8", errors="ignore"))
        if m:
            return m.group(1)
    return os.environ.get("JY_DEVICE_ID", "0")


def _cookie_header() -> str:
    """优先环境变量；不把密钥写进仓库。"""
    parts: list[str] = []
    mapping = {
        "JY_SESSIONID": "sessionid",
        "JY_SESSIONID_SS": "sessionid_ss",
        "JY_SID_TT": "sid_tt",
        "JY_UID_TT": "uid_tt",
        "JY_ODIN_TT": "odin_tt",
        "JY_SID_GUARD": "sid_guard",
    }
    for env, name in mapping.items():
        v = os.environ.get(env, "").strip()
        if v:
            parts.append(f"{name}={v}")
    raw = os.environ.get("JY_COOKIE", "").strip()
    if raw:
        parts.append(raw)
    return "; ".join(parts)


def _headers() -> dict[str, str]:
    h = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": f"JianyingPro/11.3.0 (Windows; device_id:{_device_id()})",
    }
    cookie = _cookie_header()
    if cookie:
        h["Cookie"] = cookie
    return h


def post_json(url: str, payload: dict[str, Any], timeout: float = 30.0) -> dict[str, Any]:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=body, headers=_headers(), method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            return {"ret": str(e.code), "errmsg": raw[:500]}


def cmd_probe(_: argparse.Namespace) -> int:
    host = os.environ.get("JY_API_HOST", DEFAULT_HOST).rstrip("/")
    print("host:", host)
    print("device_id:", _device_id())
    print("cookie set:", bool(_cookie_header()))
    r = post_json(host + SUBMIT_PATH, {"script": "ping", "aspect_ratio": "9:16"})
    print("submit:", json.dumps(r, ensure_ascii=False)[:500])
    eid = (r.get("data") or {}).get("event_id")
    if eid:
        q = post_json(host + QUERY_PATH, {"event_id": eid})
        print("query:", json.dumps(q, ensure_ascii=False)[:500])
    c = post_json(host + CAPFLOW_SUBMIT, {"capflow_key": "web_article_video", "input": {}})
    print("capflow:", json.dumps(c, ensure_ascii=False)[:500])
    return 0


def cmd_submit(args: argparse.Namespace) -> int:
    host = os.environ.get("JY_API_HOST", DEFAULT_HOST).rstrip("/")
    script = Path(args.script).read_text(encoding="utf-8").strip()
    # 请求体仍是启发式；抓到真实包后替换这里
    payload = {
        "script": script,
        "aspect_ratio": args.ratio,
        "tone_type": 0,
    }
    if args.body_json:
        payload = json.loads(Path(args.body_json).read_text(encoding="utf-8"))
    r = post_json(host + SUBMIT_PATH, payload)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    eid = (r.get("data") or {}).get("event_id")
    if eid and args.poll:
        return cmd_query(argparse.Namespace(event_id=str(eid), times=args.poll))
    return 0 if str(r.get("ret")) in {"0", "success"} else 1


def cmd_query(args: argparse.Namespace) -> int:
    host = os.environ.get("JY_API_HOST", DEFAULT_HOST).rstrip("/")
    times = int(getattr(args, "times", 1) or 1)
    last: dict[str, Any] = {}
    import time

    for i in range(times):
        last = post_json(host + QUERY_PATH, {"event_id": int(args.event_id)})
        print(f"#{i}", json.dumps(last, ensure_ascii=False)[:600])
        data = last.get("data") or {}
        if data.get("video_url") or data.get("sect_infos"):
            break
        if times > 1:
            time.sleep(6)
    return 0


def cmd_capcut_link(args: argparse.Namespace) -> int:
    """国际版公开插件接口（英文效果更好）。"""
    script = Path(args.script).read_text(encoding="utf-8").strip()
    content = " ".join(script.replace("\r", "").split())
    if args.english:
        content = args.english
    if len(content) > 2800:
        content = content[:2800]
    payload = {
        "title": args.title or "koubo",
        "content": content,
        "aspect_ratio": args.ratio,
    }
    r = post_json(CAPCUT_LINK, payload)
    print(json.dumps(r, ensure_ascii=False, indent=2))
    link = (r.get("data") or {}).get("link")
    return 0 if link else 1


def main() -> int:
    p = argparse.ArgumentParser(description="Jianying text-to-video HTTP client")
    sub = p.add_subparsers(dest="cmd", required=True)

    sp = sub.add_parser("probe", help="连通性探测")
    sp.set_defaults(func=cmd_probe)

    ss = sub.add_parser("submit", help="提交生成（需补全真实 body）")
    ss.add_argument("--script", required=True)
    ss.add_argument("--ratio", default="9:16")
    ss.add_argument("--body-json", help="直接使用抓包得到的 JSON 文件")
    ss.add_argument("--poll", type=int, default=0, help="提交后轮询 query 次数")
    ss.set_defaults(func=cmd_submit)

    sq = sub.add_parser("query", help="查询任务")
    sq.add_argument("--event-id", required=True)
    sq.add_argument("--times", type=int, default=1)
    sq.set_defaults(func=cmd_query)

    sc = sub.add_parser("capcut-link", help="CapCut 国际公开 text_to_video/link")
    sc.add_argument("--script", required=True)
    sc.add_argument("--title", default="")
    sc.add_argument("--ratio", default="9:16")
    sc.add_argument("--english", default="", help="覆盖为英文正文")
    sc.set_defaults(func=cmd_capcut_link)

    args = p.parse_args()
    return int(args.func(args))


if __name__ == "__main__":
    sys.exit(main())
