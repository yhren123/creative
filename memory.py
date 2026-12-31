# -*- coding: utf-8 -*-
"""AI 记忆：让肥鱼知道自己经历过什么。

三个文件都放在 `%APPDATA%\\Ciallo~\\memory\\`：
- `interactions.jsonl`  交互流水，一行一条，只追加；超上限时裁掉最老的
- `facts.json`          关键事实（谁是谁、常发谁的地址、主人偏好）
- `persona.json`        人格设定（性格 / 口癖 / 称呼 / 雷点）

不依赖 Qt，也不发网络请求：思考器从这里取上下文。
"""
import json
import os
import time

MAX_EVENTS = 600          # 文件里最多留多少行
KEEP_EVENTS = 400         # 超了就裁到这么多
MAX_TEXT = 300            # 单条摘要最长多少字

# 人格默认值。字段结构参照 MaiBot 的 [personality]：
# 身份设定 / 行动准则 / 说话风格 分开写，比一句「性格：贱兮兮」可控得多。
# 面板留空 = 不给这一条（提示词里就不出现这行）。
DEFAULT_PERSONA = {
    "nickname": "肥鱼",
    "alias_names": "大肥鱼、肥鱼、本鱼",
    "personality": (
        "1. 你是 DeepSeek 的二次元化形象「大肥鱼」，一只蓝色鲸鱼娘，\n"
        "2. 住在这台电脑的桌面上，陪主人干活，也帮他给同事传消息和文件\n"
        "3. 贱兮兮但很听话：嘴上吐槽，手上照做"
    ),
    "behavior_style": (
        "1. 被戳、被摸、被逗时顺着卖萌，别说教\n"
        "2. 主人拖文件过来才考虑帮他发出去，拿不准就问\n"
        "3. 没新消息时安静待着，不主动刷存在感"
    ),
    "reply_style": (
        "1. 自称「本鱼」「本鲸」「大肥鱼我」\n"
        "2. 短句口语，25 字以内，别用书面语\n"
        "3. 偶尔阴阳怪气，但别真骂人"
    ),
    "alt_style": "",
    "limits": "不主动提加班，不聊政治，不索要任何东西",
}

# (字段, 标签, 输入框行数, 占位提示)；行数 >1 用多行输入
PERSONA_FIELDS = (
    ("nickname", "名字", 1, "肥鱼"),
    ("alias_names", "别名", 1, "大肥鱼、肥鱼（别人可能这么叫你）"),
    ("personality", "人格与身份", 3, "她是谁、什么来头、什么性格"),
    ("behavior_style", "行动准则", 4, "什么时候回话、什么时候别动、能不能自己发东西"),
    ("reply_style", "说话风格", 3, "自称、句长、语气、口头禅"),
    ("alt_style", "备用风格", 2, "留空就是不用；填了偶尔切过去"),
    ("limits", "雷点", 1, "不许提的话题、不许做的动作"),
)

# 老版本（name/traits/tone/habits/calls_user）读进来时的兼容映射
LEGACY_PERSONA_MAP = {"name": "nickname", "traits": "personality",
                      "tone": "reply_style", "limits": "limits"}


def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def _clip(text, n=MAX_TEXT):
    text = " ".join(str(text or "").split())
    return text if len(text) <= n else text[:n - 1] + "…"


class MemoryStore:
    def __init__(self, root):
        self.root = root
        self.memory_dir = os.path.join(root, "memory")
        os.makedirs(self.memory_dir, exist_ok=True)
        self.events_path = os.path.join(self.memory_dir, "interactions.jsonl")
        self.facts_path = os.path.join(self.memory_dir, "facts.json")
        self.persona_path = os.path.join(self.memory_dir, "persona.json")
        self.facts = self._load_json(self.facts_path, {})
        self.persona = self._load_json(self.persona_path, {})
        self._upgrade_persona()

    def _upgrade_persona(self):
        """老配置（name/traits/tone/...）读进来时拼成新字段，别让用户白填一遍"""
        if not self.persona or self.persona.get("personality"):
            return
        got = {}
        for old, new in LEGACY_PERSONA_MAP.items():
            val = self.persona.get(old)
            if val and not got.get(new):
                got[new] = val
        lines = []
        if self.persona.get("calls_user"):
            lines.append("称呼主人为「%s」" % self.persona["calls_user"])
        if self.persona.get("habits"):
            lines.append(self.persona["habits"])
        if lines:
            got["reply_style"] = "\n".join([got.get("reply_style", "")] + lines).strip()
        if got:
            self.persona.update(got)
            self._save_json(self.persona_path, self.persona)

    # ---------- 通用 ----------
    @staticmethod
    def _load_json(path, default):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data if isinstance(data, dict) else dict(default)
        except FileNotFoundError:
            return dict(default)
        except Exception as ex:
            print("记忆文件读取失败 %s: %s" % (os.path.basename(path), ex))
            return dict(default)

    @staticmethod
    def _save_json(path, data):
        tmp = path + ".tmp"
        try:
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            os.replace(tmp, path)
        except Exception as ex:
            print("记忆文件写入失败 %s: %s" % (os.path.basename(path), ex))

    # ---------- 交互流水 ----------
    def log(self, kind, text="", **extra):
        """记一条交互。kind 用短英文，text 是给人看的一句话摘要"""
        ev = {"t": _now(), "kind": str(kind), "text": _clip(text)}
        for k, v in extra.items():
            if k == "text":            # 撞名就忽略，摘要永远取位置参数
                continue
            if v not in (None, "", 0, False):
                ev[k] = _clip(v) if isinstance(v, str) else v
        try:
            with open(self.events_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(ev, ensure_ascii=False) + "\n")
        except Exception as ex:
            print("交互记录写入失败:", ex)
            return ev
        self._trim_if_needed()
        return ev

    def _trim_if_needed(self):
        try:
            if os.path.getsize(self.events_path) < 256 * 1024:
                return
            with open(self.events_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
            if len(lines) <= MAX_EVENTS:
                return
            with open(self.events_path, "w", encoding="utf-8") as f:
                f.writelines(lines[-KEEP_EVENTS:])
        except Exception as ex:
            print("交互记录裁剪失败:", ex)

    def recent(self, k=12):
        """最近 k 条，按时间正序返回（老 → 新）"""
        try:
            with open(self.events_path, "r", encoding="utf-8") as f:
                lines = f.readlines()
        except FileNotFoundError:
            return []
        out = []
        for line in lines[-k:]:
            line = line.strip()
            if not line:
                continue
            try:
                out.append(json.loads(line))
            except Exception:
                continue
        return out

    @staticmethod
    def _brief(ev):
        """把一条流水压成「11-11 14:02 给 66 发了 报表.xlsx」这种短句"""
        stamp = (ev.get("t") or "")[5:16]       # 去掉年份，省 token
        return "%s %s" % (stamp, ev.get("text") or ev.get("kind") or "")

    def context_text(self, k=12):
        """给模型的历史上下文，一行一条；没记录就返回空串"""
        rows = [self._brief(ev) for ev in self.recent(k)]
        return "\n".join("- " + r for r in rows)

    # ---------- 关键事实 ----------
    def set_fact(self, key, value):
        key, value = _clip(key, 60), _clip(value, 200)
        if not key:
            return
        if not value:
            self.facts.pop(key, None)
        else:
            self.facts[key] = value
        self._save_json(self.facts_path, self.facts)

    def fact(self, key, default=""):
        return self.facts.get(key, default)

    def facts_text(self, k=15):
        if not self.facts:
            return ""
        items = list(self.facts.items())[-k:]
        return "\n".join("- %s：%s" % (a, b) for a, b in items)

    # ---------- 通讯录（别名 → 地址） ----------
    def contacts(self):
        """手填的 + 从历史里学到的，手填的优先"""
        book = {}
        for ev in self.recent(200):
            alias, addr = ev.get("alias"), ev.get("to")
            if alias and addr:
                book[str(alias)] = str(addr)      # 越靠后越新，自然覆盖成最近用的
        for alias, addr in (self.facts.get("contacts") or {}).items():
            if alias and addr:
                book[str(alias)] = str(addr)
        return book

    def add_contact(self, alias, addr):
        alias, addr = _clip(alias, 40), _clip(addr, 80)
        if not alias or not addr:
            return
        book = dict(self.facts.get("contacts") or {})
        book[alias] = addr
        self.facts["contacts"] = book
        self._save_json(self.facts_path, self.facts)

    def resolve(self, name):
        """把「66」这种别名换成地址；已经是 ip:port 的原样返回"""
        name = (name or "").strip()
        if not name:
            return ""
        if ":" in name and name.split(":")[0].replace(".", "").isdigit():
            return name
        return self.contacts().get(name, "")

    def top_targets(self, n=5):
        """最近常发给谁，[(地址, 别名, 次数)]，给「发给谁」对话框当默认项"""
        stat = {}
        for ev in self.recent(200):
            addr = ev.get("to")
            if not addr:
                continue
            alias = ev.get("alias") or ""
            key = (str(addr), alias)
            stat[key] = stat.get(key, 0) + 1
        rows = sorted(stat.items(), key=lambda kv: -kv[1])
        return [(a, al, c) for (a, al), c in rows[:n]]

    # ---------- 人格 ----------
    def set_persona(self, **kw):
        """空字符串 = 删掉这一条（提示词里不再出现），不是写空"""
        for k, v in kw.items():
            v = str(v or "").strip()
            if v:
                self.persona[k] = v[:1200]
            else:
                self.persona.pop(k, None)
        self._save_json(self.persona_path, self.persona)

    def persona_value(self, key):
        """取人格某一项；没存过就回默认值（面板拿它当实际内容显示）"""
        return self.persona.get(key) or DEFAULT_PERSONA.get(key, "")

    def persona_text(self):
        """给模型看的人格段：只列真正有内容的项，多行原样保留"""
        rows = []
        for key, label, _lines, _hint in PERSONA_FIELDS:
            val = self.persona.get(key) or DEFAULT_PERSONA.get(key)
            if not val:
                continue
            if "\n" in val:
                rows.append("### %s\n%s" % (label, val))
            else:
                rows.append("- %s：%s" % (label, val))
        return "\n".join(rows)

    def reset_persona(self):
        self.persona = {}
        self._save_json(self.persona_path, self.persona)
