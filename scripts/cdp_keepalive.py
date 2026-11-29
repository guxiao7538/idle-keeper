#!/usr/bin/env python3
"""方案 B 保活脚本模板：通过 CDP 让服务器上的 Chrome 访问游戏首页。

前置：Chrome 已用 --remote-debugging-port=9222 启动，且已手动登录过一次。
依赖：pip3 install websocket-client requests
"""
import json
import os
import re
import sys
import time
from datetime import datetime
from urllib.parse import urlparse

import requests
from websocket import create_connection

CDP_HOST = os.getenv("IDLE_CDP_HOST", "127.0.0.1")
CDP_PORT = os.getenv("IDLE_CDP_PORT", "9222")
SITE = "https://www.idleinfinity.cn/Home/Index"
LOG_FILE = os.path.expanduser("~/idle-keeper/keepalive.log")
USERNAME = os.getenv("IDLE_USERNAME", "")  # 可选，用于校验登录态


def log(msg):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def cdp_call(ws, method, params=None, msg_id=1):
    ws.send(json.dumps({"id": msg_id, "method": method, "params": params or {}}))
    while True:
        resp = json.loads(ws.recv())
        if resp.get("id") == msg_id:
            return resp


def main():
    targets = requests.get(f"http://{CDP_HOST}:{CDP_PORT}/json", timeout=10).json()
    pages = [t for t in targets if t.get("type") == "page"]

    # 复用已有游戏 tab，或新建一个
    game_tab = next((t for t in pages if "idleinfinity.cn" in t.get("url", "")), None)
    if game_tab:
        ws_url = game_tab["webSocketDebuggerUrl"]
        log("复用已有游戏标签页")
    else:
        ws_url = next((t["webSocketDebuggerUrl"] for t in pages if t.get("url") == "about:blank"), None)
        if not ws_url:
            log("ERROR: 找不到可用标签页，检查 Chrome 是否运行")
            sys.exit(1)
        log("使用空白标签页导航到游戏")

    ws = create_connection(ws_url, timeout=30)
    cdp_call(ws, "Page.enable", msg_id=1)
    cdp_call(ws, "Page.navigate", {"url": SITE}, msg_id=2)
    time.sleep(3)

    result = cdp_call(ws, "Runtime.evaluate", {
        "expression": "document.body.innerText",
        "returnByValue": True,
    }, msg_id=3)
    text = result.get("result", {}).get("result", {}).get("value", "")

    if USERNAME and USERNAME not in text:
        log("WARN: 页面里没找到用户名，可能已掉登录，需要重新登录一次")
    elif "活跃时间" in text:
        match = re.search(r"活跃时间：[0-9-]+ [0-9:]+", text)
        log(f"OK: {match.group(0) if match else '活跃时间字段存在'}")
    else:
        log("WARN: 页面内容异常，可能不是游戏页面")

    ws.close()


if __name__ == "__main__":
    main()
