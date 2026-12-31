# -*- coding: utf-8 -*-
"""给同局域网的大肥鱼桌宠发消息 / 文件 / 任务（不需要 PySide6，拷走单个文件即可用）

    python send.py --to 192.168.1.5 "开会了"
    python send.py --to 192.168.1.5 --file 报表.xlsx "看下这个"
    python send.py --to 192.168.1.5 --file 报表.xlsx --task "核对第三页数据" "看下这个"
    python send.py --to 192.168.1.5 --task "明天上午把汇总发我"
    python send.py --to 192.168.1.5 --ping
"""
import argparse
import json
import os
import socket
import sys
import urllib.error
import urllib.request
from urllib.parse import quote

DEFAULT_PORT = 8765
MAX_BYTES = 50 * 1024 * 1024

# 局域网直连，绝不走系统代理（开了 Clash 之类会把 LAN 请求也劫走）
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def target_url(raw, path):
    host, _, port = raw.partition(":")
    if not host:
        raise SystemExit("--to 需要一个 IP，例如 192.168.1.5")
    port = port or str(DEFAULT_PORT)
    return f"http://{host}:{port}{path}"


def post(url, payload, headers=None):
    req = urllib.request.Request(url, data=payload, headers=headers or {}, method="POST")
    with OPENER.open(req, timeout=3) as r:      # 对方没上线时别干等
        return json.loads(r.read().decode("utf-8"))


def local_name():
    """优先用桌宠设置里填的「我的名字」，其次计算机名"""
    cfg = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config.json")
    try:
        with open(cfg, "r", encoding="utf-8") as f:
            name = (json.load(f).get("device_name") or "").strip()
        if name:
            return name
    except Exception:
        pass
    return socket.gethostname()


def main():
    ap = argparse.ArgumentParser(
        description="向局域网内的大肥鱼桌宠发送提醒",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="例：python send.py --to 192.168.1.5 \"开会了\"",
    )
    ap.add_argument("text", nargs="?", default="", help="消息正文")
    ap.add_argument("--to", required=True, help="对方 IP，可带端口，如 192.168.1.5:8765")
    ap.add_argument("--file", help="要发送的文件路径（可同时带一段说明文字）")
    ap.add_argument("--from", dest="sender", default=None,
                    help="发送者名字，默认取桌宠设置里的「我的名字」，再退回计算机名")
    ap.add_argument("--ping", action="store_true", help="只探测对方是否在线")
    ap.add_argument("--task", default="", metavar="任务",
                    help="顺带给对方派一个任务，会进他的任务列表；不带消息/文件时就是纯派任务")
    args = ap.parse_args()
    sender_name = args.sender or local_name()
    task_text = (args.task or "").strip()

    try:
        if args.ping:
            with OPENER.open(target_url(args.to, "/api/ping"), timeout=1.5) as r:
                info = json.loads(r.read().decode("utf-8"))
            print(f"在线：{info.get('name', '未知')}（{args.to}）")
            return

        sender = quote(sender_name, safe="")
        sent = []

        if args.file:
            path = args.file
            if not os.path.isfile(path):
                raise SystemExit(f"文件不存在：{path}")
            size = os.path.getsize(path)
            if size > MAX_BYTES:
                raise SystemExit("文件太大，上限 50MB")
            with open(path, "rb") as f:
                blob = f.read()
            name = os.path.basename(path)
            headers = {
                "Content-Type": "application/octet-stream",
                "X-Filename": quote(name, safe=""),
                "X-From": sender,
            }
            if task_text:
                headers["X-Task"] = quote(task_text, safe="")
            post(target_url(args.to, "/api/file"), blob, headers)
            sent.append(f"文件 {name}（{max(1, round(size / 1024))}KB）")

        if args.text or not args.file:
            if not args.text:
                if task_text:      # 只有 --task：纯派任务
                    body = json.dumps({"from": sender_name, "text": task_text},
                                      ensure_ascii=False).encode("utf-8")
                    post(target_url(args.to, "/api/task"), body, {
                        "Content-Type": "application/json; charset=utf-8",
                        "X-From": sender,
                    })
                    print(f"已把任务发给 {args.to}：{task_text}")
                    return
                raise SystemExit("缺少消息内容，或加上 --file 发送文件 / --task 派任务")
            payload = {"from": sender_name, "text": args.text}
            # 任务已经搭在文件上了，别再让消息带一条，否则对方会收到两个任务
            if task_text and not args.file:
                payload["task"] = task_text
            body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            post(target_url(args.to, "/api/message"), body, {
                "Content-Type": "application/json; charset=utf-8",
                "X-From": sender,
            })
            sent.append(f"消息“{args.text}”")

        if task_text:
            sent.append(f"任务“{task_text}”")
        print(f"已发送到 {args.to}：" + "、".join(sent))

    except urllib.error.HTTPError as e:
        print(f"对方拒收（HTTP {e.code}）：{e.read().decode('utf-8', 'ignore')[:120]}")
        sys.exit(1)
    except urllib.error.URLError as e:
        print(f"发送失败：{e.reason}\n检查对方 IP、是否启动了桌宠并开启「拓展 · 提醒助手」，以及防火墙是否放行。")
        sys.exit(1)


if __name__ == "__main__":
    main()
