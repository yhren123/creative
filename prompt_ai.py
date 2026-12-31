# -*- coding: utf-8 -*-
"""提示词 AI 优化：把一段提示词交给当前 AI 配置（桌宠设置里的 provider/model/key）润色。

没配 Key 时直接抛 AIError（信息给界面提示），不做离线兜底，避免误导用户以为优化过了。
"""
from __future__ import annotations

import json

import ai
import prompt_store as ps


class PromptAIError(RuntimeError):
    """AI 调用失败，消息可直接展示给用户"""


def ai_state(cfg):
    """读桌宠配置：{key, provider, model, ready, model_label}"""
    cfg = cfg or {}
    key = (cfg.get("ai_key") or cfg.get("ds_api_key") or "").strip()
    provider = cfg.get("ai_provider") or ai.DEFAULT_PROVIDER
    model = cfg.get("ai_model") or ai.default_model(provider)
    return {"key": key, "provider": provider, "model": model,
            "ready": bool(key), "model_label": ai.label_of_model(provider, model)}


def system_prompt():
    """当前启用的优化模板；没有就用内置默认"""
    tpl = ps.active_ai_template("optimize")
    return ((tpl or {}).get("system_prompt") or ps.DEFAULT_OPTIMIZE_TEMPLATE)


def optimize(text, cfg, *, temperature=0.4, timeout=60.0):
    """把 text 交给 AI 润色，返回 (优化后文本, 模型名)"""
    text = (text or "").strip()
    if not text:
        raise PromptAIError("提示词内容为空，先写点内容再优化")
    st = ai_state(cfg)
    if not st["ready"]:
        raise PromptAIError("还没配置 AI。请先在桌宠「设置 → AI」填 API Key")
    messages = [
        {"role": "system", "content": system_prompt()},
        {"role": "user", "content": text},
    ]
    try:
        out, _usage, _dt = ai.chat(st["key"], messages, model=st["model"], thinking=False,
                                   max_tokens=800, temperature=temperature,
                                   timeout=timeout, provider=st["provider"])
    except ai.AIError as exc:
        raise PromptAIError(str(exc)) from exc
    except Exception as exc:
        raise PromptAIError("AI 调用失败：%s" % str(exc)[:120]) from exc
    out = (out or "").strip()
    if out.startswith("```"):
        # 有些模型会包代码块，剥掉
        out = out.strip("`").strip()
        if out.lower().startswith("text\n"):
            out = out[5:].strip()
    if not out:
        raise PromptAIError("AI 返回为空，换个说法或稍后重试")
    return out, st["model_label"] or st["model"]


def refine_segments(items, cfg):
    """逐条优化拼装素材（角色取值），返回新 items（text 被替换）。用于「角色」列表的逐条润色。"""
    st = ai_state(cfg)
    if not st["ready"]:
        raise PromptAIError("还没配置 AI。请先在桌宠「设置 → AI」填 API Key")
    out = []
    for it in items:
        t = (it.get("text") or "").strip()
        if not t:
            out.append(dict(it))
            continue
        try:
            new_text, _m = optimize(t, cfg, temperature=0.3, timeout=45.0)
        except PromptAIError:
            new_text = t
        n = dict(it)
        n["text"] = new_text
        out.append(n)
    return out


def strip_json_fence(text):
    """把模型偶尔给出的 ```json ... ``` 剥掉"""
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:]
        raw = raw.strip()
    return raw


def parse_json(text):
    """尽力从模型回复里抠出 JSON 对象"""
    raw = strip_json_fence(text)
    try:
        return json.loads(raw)
    except Exception:
        pass
    s, e = raw.find("{"), raw.rfind("}")
    if s != -1 and e > s:
        try:
            return json.loads(raw[s:e + 1])
        except Exception:
            pass
    return None

# ------------------------------------------------------------
# 创意管理：AI 后续建议 / 大纲续写（结构化 JSON 输出，先预览不落库）
# ------------------------------------------------------------
IDEA_SUGGEST_SYSTEM = (
    "你是小说/故事创作的创意助手。用户会给出一个灵感（正文、梗概、标签，可能附带角色设定）。"
    "请基于这个灵感，给出 3~4 条后续发展建议，每条包含标题和一段简明的发展简述（60~120 字），"
    "建议应各不相同、有吸引力、可落地成大纲。"
    "如果用户还给出了「大致方向」，所有建议都要围绕这个方向展开（但不要脱离原灵感）。"
    "只输出 JSON 数组，不要任何解释文字，格式："
    '[{"title":"建议标题","summary":"发展简述"}]'
)


def _context_block(cfg):
    """拼可选上下文：启用中的角色设定（role） + 提示词模板（prompt_template）"""
    import prompt_store as ps
    parts = []
    role_id = (cfg or {}).get("role_id")
    if role_id:
        try:
            r = ps.get_role(role_id)
        except Exception:
            r = None
        if r:
            txt = ps.join_role_text(r.get("items", []), r.get("base_desc") or "")
            if txt:
                parts.append("角色设定（%s）：%s" % (r.get("name") or "角色", txt))
    tpl_id = (cfg or {}).get("template_id")
    if tpl_id:
        try:
            tpl = ps.get_ai_template(tpl_id)
        except Exception:
            tpl = None
        if tpl and (tpl.get("system_prompt") or "").strip():
            parts.append("写作风格/提示词模板：%s" % tpl["system_prompt"].strip())
    return "\n".join(parts)


def _call_json(cfg, system, user_text, *, temperature=0.7, timeout=90.0, max_tokens=900):
    st = ai_state(cfg)
    if not st["ready"]:
        raise PromptAIError("还没配置 AI。请先在桌宠「设置 → AI」填 API Key")
    messages = [{"role": "system", "content": system}, {"role": "user", "content": user_text}]
    try:
        out, _usage, _dt = ai.chat(st["key"], messages, model=st["model"], thinking=False,
                                   max_tokens=max_tokens, temperature=temperature,
                                   timeout=timeout, provider=st["provider"])
    except ai.AIError as exc:
        raise PromptAIError(str(exc)) from exc
    except Exception as exc:
        raise PromptAIError("AI 调用失败：%s" % str(exc)[:120]) from exc
    data = parse_json(out)
    return data, (out or "").strip(), st["model_label"] or st["model"]


def _parse_suggestions(data, raw):
    """把模型输出整理成 [{title, summary}]；兼容直接给数组 / 包一层 suggestions / 纯文本 """
    items = []
    if isinstance(data, dict):
        for k in ("suggestions", "ideas", "items", "data", "list"):
            if isinstance(data.get(k), list):
                items = data[k]
                break
        if not items and isinstance(data.get("title"), str):
            items = [data]
    elif isinstance(data, list):
        items = data
    out = []
    for it in items:
        if isinstance(it, str):
            t, s2 = it.strip(), ""
            if "\n" in t:
                t, s2 = t.split("\n", 1)
            out.append({"title": t[:40], "summary": s2.strip()})
        elif isinstance(it, dict):
            title = str(it.get("title") or it.get("name") or "").strip()
            summary = str(it.get("summary") or it.get("desc") or it.get("description") or it.get("content") or "").strip()
            if title or summary:
                out.append({"title": title or "建议 %d" % (len(out) + 1), "summary": summary})
    if not out and raw:
        out = [{"title": "AI 原始建议", "summary": raw[:2000]}]
    return out


def suggest_ideas(idea, cfg, *, direction="", role_id=None, template_id=None):
    """基于灵感生成后续建议，返回 (suggestions, model_label)；direction 是用户给的大致方向（可空）"""
    idea = idea or {}
    content = (idea.get("content") or "").strip()
    one_liner = (idea.get("one_liner") or "").strip()
    tags = (idea.get("tags") or "").strip()
    direction = (direction or "").strip()
    if not content and not one_liner:
        raise PromptAIError("灵感内容为空，先写点东西再生成建议")
    lines = []
    if one_liner:
        lines.append("一句话梗概：%s" % one_liner)
    if tags:
        lines.append("标签：%s" % tags)
    if content:
        lines.append("灵感正文：\n%s" % content)
    if direction:
        lines.append("\n用户希望的大致方向（建议要朝这个方向展开，但仍基于原灵感）：\n%s" % direction)
    ctx = _context_block({"role_id": role_id, "template_id": template_id})
    if ctx:
        lines.append("\n参考上下文：\n" + ctx)
    data, raw, model = _call_json(cfg, IDEA_SUGGEST_SYSTEM, "\n".join(lines), temperature=0.8, max_tokens=1000)
    return _parse_suggestions(data, raw), model


NEXT_CHAPTER_SYSTEM = (
    "你是小说/故事创作的大纲助手。用户会给出故事的大纲标题、一句话故事、已写好的各章大纲（按顺序），"
    "以及希望续写的「下一章」要求。请只写「下一章」的大纲内容（Markdown 分段），写清：本章发生的事件、"
    "人物行动与冲突、推进了什么、结尾留什么钩子。要求：\n"
    "1. 第一行输出本章标题（只输出标题文字，不加 # 等符号），紧接着换行输出正文；\n"
    "2. 承接前面章节的剧情，不要重复已有章节内容；\n"
    "3. 如果用户给了「大致方向」或「参考建议」，要优先朝这个方向展开；\n"
    "4. 只输出本章内容，不要解释。"
)


def continue_outline(outline, suggestion, cfg, *, direction="", after_chapter_id=None, role_id=None, template_id=None):
    """以上一章为基准生成「下一章」大纲，返回 (标题, 正文, model_label)；只产出文本，不落库"""
    outline = outline or {}
    su = suggestion or {}
    direction = (direction or "").strip()
    chapters = list(outline.get("chapters") or [])
    lines = []
    if outline.get("title"):
        lines.append("大纲标题：%s" % outline["title"])
    if outline.get("logline"):
        lines.append("一句话故事：%s" % outline["logline"])
    # 已写章节：以 after_chapter_id 为界，之前的都是已有剧情
    anchor_idx = len(chapters) - 1
    if after_chapter_id is not None:
        for i, c in enumerate(chapters):
            if c.get("id") == after_chapter_id:
                anchor_idx = i
                break
    done = chapters[:anchor_idx + 1]
    if done:
        parts = []
        for i, c in enumerate(done):
            parts.append("%d. %s\n%s" % (i + 1, c.get("title") or "第 %d 章" % (i + 1),
                                         (c.get("content") or "").strip()))
        lines.append("已有章节（按顺序，共 %d 章）：\n%s" % (len(done), "\n\n".join(parts)))
        last = done[-1]
        lines.append("\n要续写的是紧接在「%s」后面的下一章（第 %d 章）。" % (last.get("title") or "上一章", len(done) + 1))
    else:
        cur = (outline.get("content") or "").strip()
        if cur:
            lines.append("已有大纲内容：\n%s" % cur)
        lines.append("\n要续写的是第 1 章。")
    if su.get("title") or su.get("summary"):
        lines.append("\n参考建议：\n标题：%s\n简述：%s" % (su.get("title") or "", su.get("summary") or ""))
    if direction:
        lines.append("\n用户希望的大致方向（下一章优先朝这个方向展开，但不要偏离已有大纲）：\n%s" % direction)
    ctx = _context_block({"role_id": role_id, "template_id": template_id})
    if ctx:
        lines.append("\n参考上下文：\n" + ctx)
    st = ai_state(cfg)
    if not st["ready"]:
        raise PromptAIError("还没配置 AI。请先在桌宠「设置 → AI」填 API Key")
    messages = [
        {"role": "system", "content": NEXT_CHAPTER_SYSTEM},
        {"role": "user", "content": "\n".join(lines)},
    ]
    try:
        out, _usage, _dt = ai.chat(st["key"], messages, model=st["model"], thinking=False,
                                   max_tokens=1000, temperature=0.75, timeout=90.0, provider=st["provider"])
    except ai.AIError as exc:
        raise PromptAIError(str(exc)) from exc
    except Exception as exc:
        raise PromptAIError("AI 调用失败：%s" % str(exc)[:120]) from exc
    out = (out or "").strip()
    if out.startswith("```"):
        out = out.strip("`").strip()
    if not out:
        raise PromptAIError("AI 返回为空，换个建议或稍后重试")
    title, body = _split_chapter_title(out, len(done) + 1)
    return title, body, st["model_label"] or st["model"]


def _split_chapter_title(text, default_no=1):
    """从模型输出里拆出 (章节标题, 正文)：第一行里若带 # / 「」 之类标题记号则去掉"""
    raw_lines = [ln for ln in (text or "").splitlines()]
    first = ""
    rest_start = 0
    for i, ln in enumerate(raw_lines):
        if ln.strip():
            first = ln.strip()
            rest_start = i + 1
            break
    title = first
    if title.startswith("#"):
        title = title.lstrip("#").strip()
    if title.startswith("标题：") or title.startswith("标题:"):
        title = title.split("：", 1)[-1].split(":", 1)[-1].strip()
    title = title.strip("《》「」“”\"' ")
    body = "\n".join(raw_lines[rest_start:]).strip()
    if not title or len(title) > 40:
        title = ""
        body = (text or "").strip()
    if not title:
        title = "第 %d 章" % default_no
    return title, body

# ------------------------------------------------------------
# 提取文本中的提示词词汇（与已有标签对齐）
# ------------------------------------------------------------
EXTRACT_PROMPT_SYSTEM = (
    "你是提示词整理助手。用户会给出一段文本（可能是小说片段、描述文或已经混排的提示词），"
    "请从中提取出可以用来描述人物外形/服装/发型/表情/动作/场景/画风等的「提示词词汇」。"
    "要求：\n"
    "1. 只提取明确出现的设定，不要脑补；\n"
    "2. 尽量把每个词归到给定的标签下：如果明显属于某个已有标签，tag 用该标签原名；"
    "如果都不合适，tag 用最贴切的新标签名（中文短词）；\n"
    "3. 直接输出中文提示词短语作为 text（不需要翻成英文），name 可留空或填简短中文名；\n"
    "4. 只输出 JSON 数组，格式：[{\"tag\":\"标签名\",\"name\":\"简短中文名\",\"text\":\"中文提示词短语\",\"note\":\"可选备注\"}]"
)


def extract_prompt_words(text, cfg, *, tags=None, temperature=0.3, timeout=90.0):
    """从文本里提取提示词词汇，返回 ([{tag,name,text,note,matched}], model_label)"""
    text = (text or "").strip()
    if not text:
        raise PromptAIError("文本为空，先粘贴一段文字再提取")
    tag_names = []
    for t in tags or []:
        nm = (t.get("name") or "").strip()
        if nm and nm not in tag_names:
            tag_names.append(nm)
    user = []
    if tag_names:
        user.append("可用标签（优先归到这些标签下）：" + "、".join(tag_names))
    user.append("文本：\n" + text)
    data, raw, model = _call_json(cfg, EXTRACT_PROMPT_SYSTEM, "\n\n".join(user),
                                  temperature=temperature, timeout=timeout, max_tokens=1400)
    items = []
    if isinstance(data, dict):
        for k in ("words", "prompts", "items", "result", "data"):
            if isinstance(data.get(k), list):
                items = data[k]
                break
    elif isinstance(data, list):
        items = data
    out = []
    seen = set()
    for it in items:
        if isinstance(it, str):
            key = it.strip()
            if not key or key.lower() in seen:
                continue
            seen.add(key.lower())
            out.append({"tag": "", "name": "", "text": key, "note": "", "matched": False})
            continue
        if not isinstance(it, dict):
            continue
        val = str(it.get("text") or it.get("prompt") or it.get("value") or "").strip()
        if not val:
            continue
        low = val.lower()
        if low in seen:
            continue
        seen.add(low)
        out.append({
            "tag": str(it.get("tag") or it.get("tag_name") or "").strip(),
            "name": str(it.get("name") or "").strip(),
            "text": val,
            "note": str(it.get("note") or "").strip(),
            "matched": False,
        })
    return out, model

