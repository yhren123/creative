# -*- coding: utf-8 -*-
"""思考器：每次行动前先问一遍模型「主人这是想干嘛」。

输入 = 刚发生的事 + 历史流水 + 关键事实 + 通讯录 + 人格
输出 = 一个 JSON 决策（想什么 / 说什么 / 做不做动作）

不依赖 Qt；调用方负责把结果搬到界面上。
"""
import json
import random
import re

import actions
import ai

TIMEOUT = 8.0          # 硬超时，超了就当没想出来，走本地台词
MAX_ROUNDS = 2         # 输出不是合法 JSON 时最多再要一次
ALT_STYLE_RATE = 0.22  # 填了备用风格时，每几次切一次过去
CHAT_HISTORY = 16      # 聊天带最近几轮
CHAT_SAY_LIMIT = 160   # 聊天回复允许比气泡长一点
MAX_TOOL_ROUNDS = 3    # 聊天的工具轮数上限（读文件 → 再决策）

ACTIONS = ("none", "send_file", "send_message", "write_file", "read_file",
           "run_command")
SEND_ACTIONS = ("send_file", "send_message")

SYSTEM_RULES = """你是桌面宠物「一只贱兮兮但很听话的鲸鱼娘」的思考器。
根据主人刚做的事、你的记忆和人格，决定你怎么回应、要不要顺手替他做件事。

输出要求：
- 只输出一个 JSON 对象，不要解释、不要 markdown 代码块、不要前后缀文字。
- 字段固定为：
  thought      一句话内心活动（不展示给主人，可不填）
  say          你要对主人说的话，25 字以内，口语，别用书面语
  action       none / send_file / send_message / write_file
  to           发给谁。只能填通讯录里的别名或 ip:port；拿不准就留空字符串
  task         随文件一起发过去的一句话任务（可以是空串）
  path         要读/要改的文件，写「桌面/文件名.txt」这种；不动文件就留空
  content      改完之后的**整篇新内容**（不是 diff、不是指令）
  need_confirm 布尔。动手一律 true
  confidence   0~1，你对这次判断的把握

判断规则：
1. 只是被戳、被摸、被逗 → action 用 none，重点在 say。
2. 拖进来一个文件，且记忆里能看出他最近在跟谁互相发东西 → 才考虑 send_file。
3. 看不出发给谁就把 to 留空，**绝对不要自己编 IP**。
4. 主人明确让你改某个文件的内容 → 先用 read_file 看原文（path 填文件名），
   拿到内容后下一轮再用 write_file，把**改完的整篇**写进 content。
   没看到原文就绝对不要瞎猜内容。
5. 记忆里没有的事不要假装记得。
6. 主人让你做一件「资料库里写过怎么做」的事（比如发推送、调某个脚本）：
   先 read_file 把那份文档读了，再按文档里的命令生成 run_command。
   **命令必须照文档的写法**，路径换成真实的（inbox/xxx、桌面/xxx）。
7. 说话风格必须贴合人格设定，别自称 AI、别解释你是模型。"""

CHAT_RULES = """你在跟主人直接聊天。

输出要求：
- 优先只输出你要说的话本身（不加引号、不加动作描写），25~60 字，口语。
- **只要主人让你做事**（发给谁、改文件、跑命令、查资料后写入），**必须输出 JSON 动作**，
  不能只回一句"这就去"。信息齐了就动手，缺信息才 action=none 反问他。
  只回文字 = 什么都没做，会被主人当成没执行。
  例：{"say": "发了哈", "action": "send_file", "to": "192.168.1.5", "path": "inbox/图.png"}
  {"say": "先说一句", "action": "read_file", "path": "桌面/xx.txt"}   先看原文
  {"say": "要说的话", "action": "write_file", "path": "桌面/xx.txt", "content": "整篇新内容"}
- 改文件前**必须先 read_file**，没看到原文不许直接 write_file。
- 主人要做的事如果资料库里写了做法（命令、接口、步骤），先 read_file 读那份文档，
  再按它生成 run_command，别自己发明命令。
- 主人说「这个文件 / 它」时，指的是下面「当前在聊的文件」那一段。
  如果那一栏是空的、你不知道他说的是哪个文件，就直接问，**绝对不要从「最近发生的事」里挑一个文件名来猜**。
- 其他情况一律用纯文本回，别输出 JSON、别解释你在干什么。
"""


def _strip_fence(text):
    text = (text or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```[a-zA-Z]*\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def parse_decision(text, say_limit=40):
    """从模型输出里抠出 JSON；抠不到就用整段当 say，action 强制 none"""
    raw = _strip_fence(text)
    start, end = raw.find("{"), raw.rfind("}")
    if start >= 0 and end > start:
        try:
            data = json.loads(raw[start:end + 1])
            if isinstance(data, dict):
                return normalize(data, say_limit)
        except Exception:
            pass
    return normalize({"say": raw[:say_limit]}, say_limit)


def normalize(data, say_limit=40):
    """把模型返回的字段收进安全范围：动作只认白名单，危险动作一律要确认"""
    action = str(data.get("action") or "none").strip().lower()
    if action not in ACTIONS:
        action = "none"
    try:
        conf = float(data.get("confidence", 0.0))
    except (TypeError, ValueError):
        conf = 0.0
    out = {
        "thought": str(data.get("thought") or "")[:200],
        "say": str(data.get("say") or "").strip()[:say_limit],
        "action": action,
        "to": str(data.get("to") or "").strip()[:60],
        "task": str(data.get("task") or "").strip()[:120],
        "path": str(data.get("path") or data.get("file")
                    or data.get("filename") or "").strip()[:200],
        "content": str(data.get("content") or data.get("new_content") or ""),
        "reason": str(data.get("reason") or "").strip()[:120],
        "cmd": str(data.get("cmd") or data.get("command")
                   or data.get("shell") or "").strip()[:500],
        # 模型说了不算：动手就得主人点确认
        "need_confirm": True if action != "none" else bool(data.get("need_confirm", False)),
        "confidence": max(0.0, min(1.0, conf)),
    }
    # 缺关键参数就别动，宁可不动
    if action in SEND_ACTIONS and not out["to"]:
        out["action"] = "none"
    if action == "write_file" and not (out["path"] and out["content"]):
        out["action"] = "none"
    if action == "read_file" and not out["path"]:
        out["action"] = "none"
    if action == "run_command" and not out["cmd"]:
        out["action"] = "none"
    return out


class Thinker:
    def __init__(self, memory, cfg, log=None):
        self.memory = memory
        self.cfg = cfg                  # 直接持有 pet.cfg，改了立刻生效
        self.log = log                  # AILog，可为 None

    def _record(self, **kw):
        if self.log is None:
            return
        try:
            self.log.add(model=self.model, **kw)
        except Exception as ex:
            print("AI 日志记录失败:", ex)

    # ---------- 配置 ----------
    @property
    def provider(self):
        return self.cfg.get("ai_provider") or ai.DEFAULT_PROVIDER

    @property
    def model(self):
        return (self.cfg.get("ai_model")
                or self.cfg.get("ds_model")
                or ai.default_model(self.provider))

    @property
    def api_key(self):
        return (self.cfg.get("ai_key") or self.cfg.get("ds_api_key") or "").strip()

    def available(self):
        return bool(self.api_key)

    # ---------- 提示词 ----------
    def _system(self, allow_actions=True):
        parts = [SYSTEM_RULES]
        persona = self.memory.persona_text()
        if persona:
            parts.append("## 你的人格设定\n" + persona)
        # 备用风格：有填就偶尔切过去，不然界面上那句「填了偶尔切过去」是空话
        alt = (self.memory.persona.get("alt_style") or "").strip()
        if alt and random.random() < ALT_STYLE_RATE:
            parts.append("## 这一次换这个语气说\n" + alt)
        facts = self.memory.facts_text()
        if facts:
            parts.append("## 你知道的事\n" + facts)
        book = self.memory.contacts()
        if book:
            parts.append("## 通讯录（别名 → 地址）\n"
                         + "\n".join("- %s → %s" % (a, b) for a, b in book.items()))
        history = self.memory.context_text(12)
        if history:
            parts.append("## 最近发生的事（老 → 新）\n" + history)
        if allow_actions:
            parts.append(actions.workspace_doc())
            lib = self._library_text()
            if lib:
                parts.append(lib)
            parts.append(actions.action_doc(self.cfg))
        return "\n\n".join(parts)

    def _chat_system(self, focus_file=""):
        """聊天版：语气随意，但同样能动手"""
        parts = [CHAT_RULES]
        if focus_file:
            parts.append("## 当前在聊的文件\n%s\n（主人说「这个」就是指它；"
                         "要动它就 read_file 再 write_file）" % focus_file)
        else:
            parts.append("## 当前在聊的文件\n（没有。主人如果提到某个文件，先问清是哪个）")
        persona = self.memory.persona_text()
        if persona:
            parts.append("## 你的人格设定\n" + persona)
        facts = self.memory.facts_text()
        if facts:
            parts.append("## 你知道的事\n" + facts)
        book = self.memory.contacts()
        if book:
            parts.append("## 通讯录（别名 → 地址）\n"
                         + "\n".join("- %s → %s" % (a, b) for a, b in book.items()))
        history = self.memory.context_text(10)
        if history:
            parts.append("## 最近发生的事（老 → 新）\n" + history)
        parts.append(actions.workspace_doc())
        lib = self._library_text()
        if lib:
            parts.append(lib)
        parts.append(actions.action_doc(self.cfg))
        return "\n\n".join(parts)

    def _library_text(self):
        """资料库索引：让它在开口之前就知道有哪些文档，需要细节再 read_file"""
        text, n = actions.context_index(self.cfg)
        if not text:
            return ""
        return ("## 你的资料库（主人放进来给你当背景的，共 %d 份）\n%s\n"
                "（这里只是摘要。要引用细节先 read_file 读原文，别凭印象编。）" % (n, text))

    # ---------- 聊天 ----------
    def chat(self, user_text, history=None, focus_file=""):
        """聊天入口：跟思考器同一套决策协议，返回 (decision, usage, dt, system)"""
        if not self.available():
            raise ai.AIError("没配 Key")
        system = self._chat_system(focus_file)
        msgs = [{"role": "system", "content": system}]
        msgs.extend((history or [])[-CHAT_HISTORY:])
        msgs.append({"role": "user", "content": user_text})

        usage, dt = {}, 0.0
        d = {"say": "", "action": "none"}
        # 最多两轮工具调用：read_file 看完原文，再让它决定到底改不改
        for round_no in range(MAX_TOOL_ROUNDS + 1):
            try:
                text, usage, dt = ai.chat(
                    self.api_key, msgs, model=self.model, provider=self.provider,
                    max_tokens=800 if round_no else 400,
                    temperature=0.85, timeout=15.0)
            except ai.AIError as ex:
                self._record(kind="chat", ok=False, err=str(ex), system=system,
                             user=user_text, extra="第 %d 轮" % (round_no + 1))
                raise
            d = parse_decision(text, say_limit=CHAT_SAY_LIMIT)
            if not d.get("say"):
                d["say"] = " ".join(text.split())[:CHAT_SAY_LIMIT]
            self._record(kind="chat", ok=True, ms=dt, system=system, user=user_text,
                         raw=text, decision=json.dumps(d, ensure_ascii=False),
                         usage=usage,
                         extra=("第 %d 轮" % (round_no + 1)) if round_no else "")

            if d["action"] != "read_file" or round_no >= MAX_TOOL_ROUNDS:
                return d, usage, dt, system

            # 读文件 → 把内容喂回去 → 让它给最终动作
            try:
                body = actions.read_for_model(d["path"], self.cfg)
            except actions.ActionError as ex:
                return ({"say": str(ex)[:40], "action": "none", "to": "", "task": "",
                         "path": "", "content": "", "reason": "",
                         "need_confirm": False, "confidence": 0.0,
                         "thought": ""}, usage, dt, system)
            msgs.append({"role": "assistant", "content": text})
            msgs.append({"role": "user",
                         "content": body + "\n\n（现在给最终结果：要改就输出 write_file "
                                           "和整篇新内容；不改就 action 用 none。）"})
        return d, usage, dt, system

    # ---------- 主入口 ----------
    def think(self, event_text, kind="event", allow_actions=True):
        """返回决策 dict；调用失败抛 ai.AIError，让调用方决定怎么降级"""
        if not self.available():
            raise ai.AIError("没配 Key")
        if not allow_actions:
            event_text += "\n\n（这次只判断该说什么，action 固定 none）"

        system = self._system()
        messages = [{"role": "system", "content": system},
                    {"role": "user", "content": event_text}]
        last_err = None
        for attempt in range(MAX_ROUNDS):
            try:
                text, usage, dt = ai.chat(
                    self.api_key, messages, model=self.model, provider=self.provider,
                    max_tokens=220, temperature=0.7, timeout=TIMEOUT)
            except ai.AIError as ex:
                self._record(kind=kind, ok=False, err=str(ex), system=system,
                             user=event_text, extra="第 %d 轮" % (attempt + 1))
                raise
            decision = parse_decision(text)
            if decision.get("say") or decision.get("action") != "none":
                if not allow_actions:
                    decision["action"] = "none"
                self._record(kind=kind, ok=True, ms=dt, system=system, user=event_text,
                             raw=text, decision=json.dumps(decision, ensure_ascii=False),
                             usage=usage,
                             extra=("第 %d 轮" % (attempt + 1)) if attempt else "")
                return decision
            self._record(kind=kind, ok=False, ms=dt, system=system, user=event_text,
                         raw=text, err="不是合法 JSON，重问一次", usage=usage,
                         extra="第 %d 轮" % (attempt + 1))
            last_err = text
            messages.append({"role": "assistant", "content": text})
            messages.append({"role": "user",
                             "content": "格式不对。只输出一个 JSON 对象，不要任何其它文字。"})
        raise ai.AIError("模型没给出可用结果：%s" % str(last_err)[:40])


# ---------- 事件描述（给模型看的自然语言） ----------
def describe_poke(times, interval_ms=0):
    if times >= 3:
        return "主人连着戳了你 %d 次，有点急或者说在逗你。" % times
    if times == 2:
        return "主人又戳了你一下（2 秒内第 2 次）。"
    return "主人戳了你一下，像是随手 rua 了一下。"


def describe_drop(path, size=0, inbox_path=""):
    import os
    name = os.path.basename(path)
    ext = os.path.splitext(name)[1].lower() or "未知类型"
    if size >= 1024 * 1024:
        size_text = "%.1f MB" % (size / 1048576.0)
    elif size >= 1024:
        size_text = "%.0f KB" % (size / 1024.0)
    else:
        size_text = "%d 字节" % size
    where = ""
    if inbox_path:
        where = ("\n- 已经自动收进你的工作台：inbox/%s\n"
                 % os.path.basename(inbox_path))
    return ("主人把本地文件拖到你身上了：\n- 文件名：%s\n- 类型：%s\n- 大小：%s%s\n"
            "他要你处理这个文件。三种可能，你自己判断：\n"
            "1. 想让某人接手 → action 用 send_file\n"
            "2. 想让你拿它做点什么（改内容、总结、提取要点）→ action 用 none，"
            "用一句话问他具体要做什么，别自己瞎猜着动手\n"
            "3. 只是丢给你存着 → action 用 none，说一句你收到哪了"
            % (name, ext, size_text, where))
