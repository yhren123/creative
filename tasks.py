# -*- coding: utf-8 -*-
"""任务列表：只做记录，点「完成」就从列表里删掉。

不依赖 Qt，方便单独跑测试；桌宠进程和测试脚本都可以直接用。
"""
import json
import os
import time

MAX_ITEMS = 200        # 兜底，别让 tasks.json 无限长
MAX_TEXT = 200         # 单条任务文字上限


class TaskStore:
    """tasks.json：{"items": [{"id","text","from","ts","file","file_path"}]}"""

    def __init__(self, path):
        self.path = path
        self.items = []
        self._seq = 0
        self.load()

    # ---------- 存取 ----------
    def load(self):
        self.items = []
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return
        raw = data.get("items") if isinstance(data, dict) else data
        if not isinstance(raw, list):
            return
        for it in raw:
            if not isinstance(it, dict):
                continue
            text = (it.get("text") or "").strip()
            if not text:
                continue
            self.items.append({
                "id": str(it.get("id") or self._make_id()),
                "text": text[:MAX_TEXT],
                "from": it.get("from") or "",
                "ts": float(it.get("ts") or time.time()),
                "file": it.get("file") or "",
                "file_path": it.get("file_path") or "",
            })
        self.items = self.items[-MAX_ITEMS:]

    def save(self):
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"items": self.items}, f, ensure_ascii=False, indent=2)
            os.replace(tmp, self.path)
        except OSError as ex:
            print("任务列表写入失败:", ex)

    # ---------- 增删 ----------
    def _make_id(self):
        self._seq += 1
        return "%d-%d" % (int(time.time() * 1000), self._seq)

    def add(self, text, sender="", file="", file_path=""):
        text = (text or "").strip()
        if not text:
            return None
        item = {
            "id": self._make_id(),
            "text": text[:MAX_TEXT],
            "from": sender or "",
            "ts": time.time(),
            "file": file or "",
            "file_path": file_path or "",
        }
        self.items.append(item)
        if len(self.items) > MAX_ITEMS:
            self.items = self.items[-MAX_ITEMS:]
        self.save()
        return item

    def complete(self, task_id):
        """点完成后直接移除，返回是否真的删掉了"""
        task_id = str(task_id)
        keep = [it for it in self.items if str(it.get("id")) != task_id]
        if len(keep) == len(self.items):
            return False
        self.items = keep
        self.save()
        return True

    def clear(self):
        if not self.items:
            return False
        self.items = []
        self.save()
        return True

    def __len__(self):
        return len(self.items)

    def __iter__(self):
        return iter(self.items)
