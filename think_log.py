# -*- coding: utf-8 -*-
"""AI 调用日志：每次请求都留一份「发了什么、回了什么、解析成什么」。

写 `%APPDATA%\\Ciallo~\\memory\\ai_log.jsonl`，一行一条，只留最近若干条。
用途单一：排查数据走向——为什么它没认出来该发给谁、为什么这句回得怪。
"""
import json
import os
import time

MAX_ENTRIES = 200

KIND_CN = {
    "chat": "聊天", "poke": "戳一下", "drop_file": "拖文件",
    "run_command": "执行", "write_file": "改文件", "event": "事件",
}


class AILog:
    def __init__(self, root, cap=MAX_ENTRIES):
        self.dir = os.path.join(root, "memory")
        os.makedirs(self.dir, exist_ok=True)
        self.path = os.path.join(self.dir, "ai_log.jsonl")
        self.cap = cap
        self._cache = None

    # ---------- 写 ----------
    def add(self, kind="event", model="", ms=0.0, ok=True, err="",
            system="", user="", raw="", decision="", usage=None, extra=""):
        entry = {
            "t": time.strftime("%Y-%m-%d %H:%M:%S"),
            "kind": str(kind),
            "model": str(model),
            "ms": int(ms * 1000) if ms else 0,
            "ok": bool(ok),
            "err": str(err or ""),
            "system": str(system or ""),
            "user": str(user or ""),
            "raw": str(raw or ""),
            "decision": str(decision or ""),
            "usage": usage or {},
            "extra": str(extra or ""),
        }
        self._cache = None
        try:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            self._trim()
        except Exception as ex:
            print("AI 日志写入失败:", ex)
        return entry

    def _trim(self):
        try:
            if os.path.getsize(self.path) < 512 * 1024:
                return
            with open(self.path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            if len(lines) <= self.cap:
                return
            with open(self.path, "w", encoding="utf-8") as f:
                f.writelines(lines[-self.cap:])
        except Exception as ex:
            print("AI 日志裁剪失败:", ex)

    def add_run(self, cmd, cwd="", ok=True, output="", ms=0.0):
        """跑命令的条目：跟 AI 决策放同一张表里，翻起来是一条时间线"""
        return self.add(kind="run_command", model="", ms=ms, ok=ok,
                        err="" if ok else output[:200],
                        user=cmd, raw=output, extra="工作目录：%s" % cwd)

    # ---------- 读 ----------
    def all(self):
        """新 → 旧"""
        if self._cache is not None:
            return self._cache
        rows = []
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rows.append(json.loads(line))
                    except Exception:
                        continue
        except FileNotFoundError:
            rows = []
        except Exception as ex:
            print("AI 日志读取失败:", ex)
            rows = []
        rows.reverse()
        self._cache = rows
        return rows

    def clear(self):
        try:
            open(self.path, "w", encoding="utf-8").close()
        except Exception as ex:
            print("AI 日志清空失败:", ex)
        self._cache = []

    # ---------- 展示 ----------
    @staticmethod
    def title(entry):
        stamp = (entry.get("t") or "")[11:19]
        kind = KIND_CN.get(entry.get("kind") or "", entry.get("kind") or "?")
        sec = (entry.get("ms") or 0) / 1000.0
        flag = "成功" if entry.get("ok") else "失败"
        return "%s  %-9s  %.2fs  %s" % (stamp, kind, sec, flag)

    @staticmethod
    def detail(entry):
        return AILog.request_text(entry) + "\n\n" + AILog.response_text(entry)

    @staticmethod
    def head_text(entry):
        usage = entry.get("usage") or {}
        tok = ""
        if usage:
            tok = "  tokens: %s→%s" % (usage.get("prompt_tokens", "?"),
                                       usage.get("completion_tokens", "?"))
        which = KIND_CN.get(entry.get("kind") or "", entry.get("kind", ""))
        text = ("时间：%s\n类型：%s\n模型：%s\n耗时：%.2fs%s\n结果：%s"
                % (entry.get("t", ""), which, entry.get("model", ""),
                   (entry.get("ms") or 0) / 1000.0, tok,
                   "成功" if entry.get("ok") else "失败：" + entry.get("err", "")))
        if entry.get("extra"):
            text += "\n备注：" + entry["extra"]
        return text

    @staticmethod
    def request_text(entry):
        """「我发给 AI 的」：system 提示词 + 这次的事件内容
        命令条目只有一行：跑的是什么、在哪个目录跑的"""
        if entry.get("kind") == "run_command":
            return ("%s\n\n【要跑的命令】\n%s"
                    % (AILog.head_text(entry), entry.get("user", "")))
        blocks = [AILog.head_text(entry)]
        for label, key in (("system 提示词", "system"), ("这次发给它的事件", "user")):
            val = (entry.get(key) or "").strip()
            if val:
                blocks.append("─" * 46 + "\n【%s】\n%s" % (label, val))
        return "\n\n".join(blocks)

    @staticmethod
    def response_text(entry):
        """「AI 返回的」：原始输出 + 解析出来的决策
        命令条目这里是「输出」"""
        if entry.get("kind") == "run_command":
            return entry.get("raw") or "（没有输出）"
        blocks = []
        if not entry.get("ok") and entry.get("err"):
            blocks.append("【失败原因】\n" + entry["err"])
        for label, key in (("模型原始返回", "raw"), ("解析后的决策", "decision")):
            val = (entry.get(key) or "").strip()
            if val:
                blocks.append("─" * 46 + "\n【%s】\n%s" % (label, val))
        return "\n\n".join(blocks) or "（这次没有返回内容）"
