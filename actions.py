# -*- coding: utf-8 -*-
"""动作执行器：模型只会「说要干什么」，真正动手的是这里。

设计约束（都是踩过的坑）：
- **模型不碰真实路径**。它只会说「桌面/报表.txt」，由 `resolve()` 解析成绝对路径，
  并且必须落在允许的根目录内（realpath + commonpath，防 `..` 和符号链接逃逸）。
- **只碰文本**。exe / dll / bat / ps1 / lnk 一律拒绝，二进制也不碰。
- **改前必备份**。原件复制到 `backups/`，保留最近 20 份；改坏了能捞回来。
- **先出 diff 再落盘**。`plan_write()` 只计算，不写；用户看过 diff 点确认才 `apply_write()`。

不依赖 Qt，方便单独跑测试。
"""
import difflib
import os
import shutil
import subprocess
import sys
import time

import paths

MAX_BYTES = 512 * 1024          # 整文重写的上限，再大就不该这么改
MAX_HEAD = 3000                 # 塞给模型看的文件头部字符数
KEEP_BACKUPS = 20

TEXT_EXT = {".txt", ".md", ".markdown", ".json", ".csv", ".tsv", ".log",
            ".yaml", ".yml", ".ini", ".toml", ".py", ".js", ".ts", ".html",
            ".htm", ".css", ".xml", ".bat.txt", ""}
BLOCK_EXT = {".exe", ".dll", ".sys", ".bat", ".cmd", ".ps1", ".vbs", ".lnk",
             ".msi", ".scr", ".com", ".jar", ".zip", ".7z", ".rar", ".png",
             ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".mp3", ".mp4", ".pdf"}


class ActionError(Exception):
    """动作被拒绝，消息直接说给用户听"""


# ---------- 允许的根目录 ----------
def roots(cfg=None):
    """当前允许动手的目录：workspace + 上下文文件夹 +（可选）桌面"""
    try:
        os.makedirs(paths.WORKSPACE_DIR, exist_ok=True)
        os.makedirs(paths.WORKSPACE_INBOX, exist_ok=True)
    except Exception:
        pass
    out = [paths.WORKSPACE_DIR, paths.DESK_WORKBENCH, paths.context_dir(cfg)]
    if cfg is None or cfg.get("ai_edit_desktop", True):
        out.append(paths.desktop_dir())
    return [os.path.realpath(p) for p in out if os.path.isdir(p)]


def _inside(path, root):
    try:
        return os.path.commonpath([os.path.realpath(path), root]) == root
    except ValueError:          # 不同盘符
        return False


# ---------- 路径解析 ----------
def resolve(raw, cfg=None, check_ext=True):
    """把模型给的口语路径变成绝对路径，并做越界检查。

    check_ext=False 用于「只是要发出去」：二进制文件也能发，不该拦。
    """
    raw = (raw or "").strip().strip('"').strip("'")
    if not raw:
        raise ActionError("没给文件路径")

    allow = roots(cfg)
    lowered = raw.replace("\\", "/")
    # 口语前缀 → 真实目录；模型只记「桌面 / workspace / inbox / context」这几种写法
    prefix_map = (
        ("工作台/", paths.DESK_WORKBENCH),
        ("肥鱼工作台/", paths.DESK_WORKBENCH),
        ("桌面/", paths.desktop_dir()),
        ("workspace/inbox/", paths.WORKSPACE_INBOX),
        ("workspace/", paths.WORKSPACE_DIR),
        ("inbox/", paths.WORKSPACE_INBOX),
        ("context/", paths.context_dir(cfg)),
        ("资料库/", paths.context_dir(cfg)),
    )
    for prefix, base in prefix_map:
        if lowered.startswith(prefix) and len(lowered) > len(prefix):
            raw = os.path.join(base, lowered[len(prefix):])
            break
    else:
        if lowered == "桌面":
            raw = paths.desktop_dir()
    if not os.path.isabs(raw):
        # 模型经常只给文件名（「提醒助手API.md」），在允许的根里挨个找一遍
        for base in allow:
            cand = os.path.join(base, raw)
            if os.path.exists(cand):
                raw = cand
                break
        else:
            raw = os.path.join(paths.WORKSPACE_DIR, raw)

    # 绝对路径但不存在：模型常自己拼目录（…\workspace\资料库\xx.md），按文件名再找一遍
    if os.path.isabs(raw) and not os.path.exists(raw):
        base = os.path.basename(raw)
        for root in allow:
            cand = os.path.join(root, base)
            if os.path.exists(cand):
                raw = cand
                break

    full = os.path.realpath(raw)
    if not any(_inside(full, r) for r in allow):
        raise ActionError("这个位置不在允许范围内：%s" % os.path.dirname(full))

    if not check_ext:
        return full
    ext = os.path.splitext(full)[1].lower()
    if ext in BLOCK_EXT:
        raise ActionError("这种文件不让改：%s" % ext)
    if ext and ext not in TEXT_EXT:
        raise ActionError("只改文本文件，%s 不行" % ext)
    return full


# ---------- 读 ----------
def read_head(path, limit=MAX_HEAD):
    """给模型瞄一眼的开头；读不了就回空串，不抛"""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read(limit)
    except Exception:
        return ""


def read_for_model(raw_path, cfg=None, limit=MAX_HEAD):
    """读文本给模型看（改文件前先看一眼原文）。越界/不存在都抛 ActionError"""
    full = resolve(raw_path, cfg)
    if not os.path.exists(full):
        raise ActionError("找不到这个文件：%s" % os.path.basename(full))
    if os.path.isdir(full):
        raise ActionError("这是文件夹，不是文件")
    if os.path.getsize(full) > MAX_BYTES:
        raise ActionError("文件太大（>512KB），不适合整篇读进来")
    text = read_head(full, limit)
    if not text.strip():
        raise ActionError("这文件是空的")
    return "【%s 的当前内容】\n%s" % (os.path.basename(full), text)


# ---------- 写：先出计划 ----------
def plan_write(path, content):
    """算好「原来什么样、改成什么样、差在哪」，一个字都不落盘"""
    content = str(content or "")
    if len(content.encode("utf-8")) > MAX_BYTES:
        raise ActionError("内容太长（>512KB），这种文件请手动改")

    old = ""
    exists = os.path.exists(path)
    if exists:
        if os.path.getsize(path) > MAX_BYTES:
            raise ActionError("原文件超过 512KB，先别整篇重写")
        try:
            with open(path, "r", encoding="utf-8") as f:
                old = f.read()
        except UnicodeDecodeError:
            raise ActionError("这文件不是 UTF-8 文本，读不了")
        except Exception as ex:
            raise ActionError("读原文件失败：%s" % ex)

    diff = list(difflib.unified_diff(
        old.splitlines(), content.splitlines(),
        fromfile="改之前", tofile="改之后", lineterm="", n=2))
    added = sum(1 for ln in diff if ln.startswith("+") and not ln.startswith("+++"))
    removed = sum(1 for ln in diff if ln.startswith("-") and not ln.startswith("---"))
    return {
        "path": path,
        "name": os.path.basename(path),
        "exists": exists,
        "old": old,
        "new": content,
        "diff": "\n".join(diff) if diff else "",
        "added": added,
        "removed": removed,
        "same": old == content,
    }


# ---------- 写：真落盘 ----------
def apply_write(plan):
    """备份原件 → 写新内容，返回备份路径（新文件返回空串）"""
    path = plan["path"]
    os.makedirs(os.path.dirname(path), exist_ok=True)

    backup = ""
    if plan.get("exists") and os.path.exists(path):
        os.makedirs(paths.BACKUP_DIR, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        backup = os.path.join(paths.BACKUP_DIR, "%s_%s" % (stamp, plan["name"]))
        base, i = backup, 1
        while os.path.exists(backup):
            backup = "%s_%d%s" % (os.path.splitext(base)[0], i, os.path.splitext(base)[1])
            i += 1
        shutil.copy2(path, backup)
        _trim_backups()

    tmp = path + ".ciallo-tmp"
    with open(tmp, "w", encoding="utf-8", newline="") as f:
        f.write(plan["new"])
    os.replace(tmp, path)
    return backup


def _trim_backups():
    try:
        files = [os.path.join(paths.BACKUP_DIR, f) for f in os.listdir(paths.BACKUP_DIR)]
        files = [f for f in files if os.path.isfile(f)]
        files.sort(key=os.path.getmtime)
        for old in files[:-KEEP_BACKUPS]:
            os.remove(old)
    except Exception as ex:
        print("备份清理失败:", ex)


# ---------- 工作台 ----------
def inbox_copy(src):
    """把拖进来的文件收进工作台 inbox，返回目标路径（重名自动加序号）"""
    os.makedirs(paths.WORKSPACE_INBOX, exist_ok=True)
    name = os.path.basename(src) or "file"
    dest = os.path.join(paths.WORKSPACE_INBOX, name)
    stem, ext = os.path.splitext(name)
    i = 1
    while os.path.exists(dest):
        dest = os.path.join(paths.WORKSPACE_INBOX, "%s (%d)%s" % (stem, i, ext))
        i += 1
    shutil.copy2(src, dest)
    return dest


def workspace_doc():
    """给模型看的「你的工作台」说明"""
    return ("## 你的工作台\n"
            "内部目录：%s（拖进来的文件先落 `inbox/`）\n"
            "桌面目录：%s ← **要交给主人看的东西写这里**，他一开桌面就能看到。\n"
            "写文件时用「工作台/文件名」这种写法就会落在桌面那个文件夹里。\n"
            "收进来之后先问他要拿这个文件做什么，别自己猜着乱改。"
            % (paths.WORKSPACE_DIR, paths.DESK_WORKBENCH))


# ---------- 上下文索引 ----------
CONTEXT_BUDGET = 1400      # 索引最多占多少字符，别把 token 吃光
CONTEXT_HEAD = 110         # 每份文档摘要多少字


def context_index(cfg=None, budget=CONTEXT_BUDGET):
    """扫上下文文件夹（只看一层），生成「我有哪些资料」的索引。

    不塞全文——只给文件名 + 时间 + 开头一句，模型需要细节再用 read_file 去取。
    """
    folder = paths.context_dir(cfg)
    if not os.path.isdir(folder):
        return "", 0
    items = []
    try:
        names = os.listdir(folder)
    except Exception as ex:
        print("上下文目录读取失败:", ex)
        return "", 0
    for name in names:
        full = os.path.join(folder, name)
        if not os.path.isfile(full):
            continue
        ext = os.path.splitext(name)[1].lower()
        if ext and ext not in TEXT_EXT:
            continue
        try:
            size = os.path.getsize(full)
            mtime = os.path.getmtime(full)
        except OSError:
            continue
        head = " ".join(read_head(full, 400).split())[:CONTEXT_HEAD]
        when = time.strftime("%m-%d", time.localtime(mtime))
        items.append((mtime, "- %s（%s，%s）：%s"
                      % (name, _size_text(size), when, head or "（空文件）")))
    if not items:
        return "", 0
    items.sort(reverse=True)          # 最近改过的优先
    out, used = [], 0
    for _mt, line in items:
        if used + len(line) > budget and out:
            break
        out.append(line)
        used += len(line)
    more = len(items) - len(out)
    text = "\n".join(out)
    if more > 0:
        text += "\n（还有 %d 份没列出来，需要的话问主人）" % more
    return text, len(items)


def _size_text(n):
    if n >= 1024 * 1024:
        return "%.1fMB" % (n / 1048576.0)
    if n >= 1024:
        return "%.0fKB" % (n / 1024.0)
    return "%dB" % n


# ---------- 命令执行（受限） ----------
# 只允许用 Python 解释器跑「允许目录里的 .py 脚本」，不接受 shell：
# 不拼字符串、不过 cmd.exe，管道/重定向/&& 在一开始就拒掉。
ALLOWED_PY = {"python", "python.exe", "py", "py.exe", "pythonw", "pythonw.exe"}
CMD_TIMEOUT = 25
CMD_MAX_OUTPUT = 4000
CMD_REJECT = ("|", ">", "<", "&&", "||", ";", "`", "$(", "&", "\n", "\r")


def script_roots(cfg=None):
    """脚本可以从这些目录里取：workspace / context / 程序自身目录"""
    out = list(roots(cfg))
    app = paths.app_dir()
    if os.path.isdir(app) and app not in out:
        out.append(os.path.realpath(app))
    return out


def parse_command(cmd_text):
    """把一行命令拆成 argv，并做静态拦截。返回 (program, args)"""
    import shlex
    text = (cmd_text or "").strip()
    if not text:
        raise ActionError("没有给命令")
    for bad in CMD_REJECT:
        if bad in text:
            raise ActionError("命令里不能有「%s」（不支持管道 / 重定向 / 拼接）" % bad.strip())
    try:
        argv = shlex.split(text)
    except ValueError as ex:
        raise ActionError("命令解析失败：%s" % ex)
    if not argv:
        raise ActionError("没有给命令")
    return argv[0], argv[1:]


def _script_path(arg, cfg):
    """脚本必须是 script_roots 里的 .py，且真实路径不越界"""
    raw = arg.strip().strip('"').strip("'")
    if not raw.lower().endswith(".py"):
        raise ActionError("只能执行 .py 脚本，这个是：%s" % os.path.basename(raw))
    if not os.path.isabs(raw):
        for base in script_roots(cfg):
            cand = os.path.join(base, raw)
            if os.path.isfile(cand):
                raw = cand
                break
    full = os.path.realpath(raw)
    if not os.path.isfile(full):
        raise ActionError("找不到脚本：%s（send.py 要放在工作台或程序目录里）"
                          % os.path.basename(raw))
    if not any(_inside(full, r) for r in script_roots(cfg)):
        raise ActionError("这个脚本不在允许的目录里")
    return full


def python_exe():
    """找真解释器。打包成 exe 后 sys.executable 是桌宠自己，不能拿来跑脚本"""
    if not getattr(sys, "frozen", False):
        return sys.executable
    found = shutil.which("python") or shutil.which("python3") or shutil.which("py")
    if not found:
        raise ActionError("没找到 Python 解释器，命令方式用不了（可以用内置发送）")
    return found


def plan_command(cmd_text, cfg=None):
    """执行前先算出「到底会跑什么」。

    现在不再限定 python：任何能在 PATH 里找到、或者是绝对路径的程序都能跑，
    但**仍然不走 shell**（按参数数组直接起进程），所以管道/重定向/拼接一律无效。
    python 跑 .py 的那条路额外做脚本目录校验。
    """
    program, args = parse_command(cmd_text)
    base = os.path.basename(program).lower()

    if base in ALLOWED_PY:
        if not args:
            raise ActionError("python 后面要跟脚本路径")
        script = _script_path(args[0], cfg)
        return {
            "cmd": cmd_text.strip(),
            "argv": [python_exe(), script] + args[1:],
            "script": script,
            "cwd": os.path.dirname(script),
            "display": "python %s %s" % (os.path.basename(script), " ".join(args[1:])),
        }

    exe = program if os.path.isabs(program) else shutil.which(program)
    if not exe or not os.path.isfile(exe):
        raise ActionError("找不到这个程序：%s" % program)
    return {
        "cmd": cmd_text.strip(),
        "argv": [exe] + args,
        "script": "",
        "cwd": paths.WORKSPACE_DIR,
        "display": " ".join([os.path.basename(exe)] + args),
    }


def run_command(plan, timeout=CMD_TIMEOUT):
    """真跑。返回 (ok, output)。不抛异常，失败也把输出带回去"""
    try:
        proc = subprocess.run(
            plan["argv"], cwd=plan["cwd"], capture_output=True, text=True,
            timeout=timeout, errors="replace",
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except subprocess.TimeoutExpired:
        return False, "超时（%d 秒），可能卡住了" % timeout
    except Exception as ex:
        return False, "启动失败：%s" % ex
    out = ((proc.stdout or "") + (proc.stderr or "")).strip()
    out = out[:CMD_MAX_OUTPUT]
    if proc.returncode == 0:
        return True, out or "（命令跑完了，没有输出）"
    return False, "退出码 %d\n%s" % (proc.returncode, out or "（没有输出）")


# ---------- 给模型看的动作说明 ----------

def action_doc(cfg=None):
    allow = roots(cfg)
    names = []
    for r in allow:
        if os.path.normcase(r) == os.path.normcase(paths.desktop_dir()):
            names.append("桌面")
        elif os.path.normcase(r) == os.path.normcase(paths.WORKSPACE_DIR):
            names.append("你的工作台 workspace（含 inbox/）")
        elif os.path.normcase(r) == os.path.normcase(paths.DESK_WORKBENCH):
            names.append("桌面上的「肥鱼工作台」文件夹（放在这里的文件主人一眼能看到）")
        elif os.path.normcase(r) == os.path.normcase(paths.context_dir(cfg)):
            names.append("资料库 context（只读更安全）")
        else:
            names.append(r)
    return (
        "## 你能做的动作\n"
        "只输出一个 JSON，action 从下面选一个：\n"
        "- `none`：只是说话\n"
        "- `send_file`：把主人拖过来的文件发给某个人\n"
        "- `read_file`：读一个文本文件（path），系统会把内容再喂给你，然后你再决定下一步\n"
        "- `write_file`：改一个文本文件的内容（**整篇新内容**放 content，不是 diff 指令）\n"
        "- `run_command`：执行一条命令（见下）\n"
        "\n能动手的位置：%s\n"
        "写文件时 path 用「桌面/文件名.txt」「workspace/inbox/文件名.txt」这种写法；文件不存在就是新建。\n"
        "只有文本文件能改（txt/md/json/csv/py 等）。改之前会备份原件，"
        "而且一定会弹给主人确认，你不用担心。\n"
        "\n## 关于 run_command\n"
        "只有当**资料库里明确写了某条命令**、或者主人叫你跑某个脚本时才用。\n"
        "cmd 写完整一行，例如：python send.py --to 192.168.1.5 --file 季度报表.xlsx\n"
        "限制：只能用 python 跑 .py 脚本；脚本必须在工作台 / 资料库 / 程序目录里；"
        "不支持管道、重定向、&&、;。\n"
        "执行前会把命令摆给主人确认，他点了才真跑。\n"
        "如果主人只是聊天、问问题，action 就用 none。" % "、".join(names))
