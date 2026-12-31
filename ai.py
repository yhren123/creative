# -*- coding: utf-8 -*-
"""大模型调用封装（不依赖 Qt，思考和记忆模块都从这里发请求）。

目前只接 DeepSeek。换厂商只需要往 PROVIDERS 里加一条，界面会自动多出选项。

实测（deepseek-flash）：
- 默认会先跑一段隐藏推理，短回复要 1.8~1.9s，且 131 个输出 token 里 113 个是 reasoning
- 带 thinking disabled 后同一句话 0.8s、19 token、无 reasoning
- max_tokens 给小了会被推理吃光，content 直接是空串 → 这里给足并显式报错
"""
import json
import time
import urllib.error
import urllib.request

# 厂商表：label 给界面，models 是 (id, 显示名, 一句话说明)
PROVIDERS = {
    "deepseek": {
        "label": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "key_hint": "sk-…（在 platform.deepseek.com 获取）",
        "models": [
            ("deepseek-flash", "V4.1 Flash", "快，日常互动用这个"),
            ("deepseek-v4-pro", "V4 Pro", "更强更慢，复杂判断用这个"),
        ],
    },
}

DEFAULT_PROVIDER = "deepseek"
BASE_URL = PROVIDERS[DEFAULT_PROVIDER]["base_url"]
DEFAULT_MODEL = PROVIDERS[DEFAULT_PROVIDER]["models"][0][0]

# 上下文兜底：桌宠一次思考只需要几百 token，超了纯属浪费钱还容易 400
MAX_INPUT_CHARS = 6000      # 约 3~4k token（中文 1 字 ≈ 0.6 token）
MAX_MSG_CHARS = 2000        # 单条消息上限，防止一条聊天记录把预算吃光
MAX_OUT_TOKENS = 1024

# 局域网/公网都直连，别让系统代理劫走
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class AIError(Exception):
    """调用失败，消息直接可展示给用户"""


def provider_ids():
    return list(PROVIDERS.keys())


def provider_label(pid):
    return (PROVIDERS.get(pid) or PROVIDERS[DEFAULT_PROVIDER])["label"]


def models_of(pid):
    """[(id, 显示名, 说明)]"""
    return list((PROVIDERS.get(pid) or PROVIDERS[DEFAULT_PROVIDER])["models"])


def default_model(pid=None):
    return models_of(pid or DEFAULT_PROVIDER)[0][0]


def base_url_of(pid):
    return (PROVIDERS.get(pid) or PROVIDERS[DEFAULT_PROVIDER])["base_url"]


def label_of_model(pid, mid):
    for m, name, _desc in models_of(pid):
        if m == mid:
            return name
    return mid or ""


def clip_messages(messages, max_chars=MAX_INPUT_CHARS):
    """按预算裁剪上下文：保开头 system、按新到旧收，超预算的最早消息丢掉。"""
    if not messages:
        return []
    head = []
    rest = list(messages)
    if rest[0].get("role") == "system":
        sys_msg = dict(rest.pop(0))
        text = sys_msg.get("content") or ""
        if len(text) > MAX_MSG_CHARS:
            sys_msg["content"] = text[:MAX_MSG_CHARS] + "…"
        head = [sys_msg]

    kept = []
    used = sum(len(m.get("content") or "") for m in head)
    for m in reversed(rest):
        text = m.get("content") or ""
        if len(text) > MAX_MSG_CHARS:
            # 截尾而不是截头：指令/文件信息通常在前面
            m = dict(m, content=text[:MAX_MSG_CHARS] + "…")
            text = m["content"]
        if used + len(text) > max_chars:
            break
        kept.append(m)
        used += len(text)
    kept.reverse()
    return head + kept


def chat(api_key, messages, model=DEFAULT_MODEL, thinking=False,
         max_tokens=300, temperature=1.0, timeout=20.0, provider=DEFAULT_PROVIDER):
    """发一次对话请求，返回 (content, usage, elapsed_seconds)"""
    api_key = (api_key or "").strip()
    if not api_key:
        raise AIError("还没填 API Key")

    messages = clip_messages(messages)
    max_tokens = max(16, min(int(max_tokens), MAX_OUT_TOKENS))
    model = model or default_model(provider)

    body = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if not thinking:
        # 关掉推理层：短回复快一倍多，桌宠这种秒级交互必须关
        body["thinking"] = {"type": "disabled"}

    req = urllib.request.Request(
        base_url_of(provider) + "/chat/completions",
        data=json.dumps(body, ensure_ascii=False).encode("utf-8"),
        headers={"Authorization": "Bearer " + api_key,
                 "Content-Type": "application/json"},
        method="POST")

    t0 = time.monotonic()
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            data = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", "ignore")[:120]
        except Exception:
            pass
        if e.code == 401:
            raise AIError("Key 无效或已过期")
        raise AIError("HTTP %s %s" % (e.code, detail))
    except Exception as e:
        raise AIError("请求失败：%s" % str(e)[:80])

    ch = (data.get("choices") or [{}])[0]
    msg = ch.get("message") or {}
    content = (msg.get("content") or "").strip()
    if not content:
        raise AIError("空回复（max_tokens 可能被推理吃光了）")
    return content, data.get("usage") or {}, time.monotonic() - t0


def ping(api_key, model=None, timeout=10.0, provider=DEFAULT_PROVIDER):
    """连通用：一句话往返，返回 (content, elapsed)"""
    content, _usage, dt = chat(
        api_key, [{"role": "user", "content": "只回两个字：在的"}],
        model=model or default_model(provider), provider=provider,
        max_tokens=64, timeout=timeout)
    return content, dt
