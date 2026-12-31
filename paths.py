# -*- coding: utf-8 -*-
"""运行期数据目录。

exe 放哪儿都不影响数据：配置、任务、收到的文件、AI 记忆统一写到
`%APPDATA%\\Ciallo~\\`，换 exe / 搬目录都不会丢。
旧的「放在 exe 同目录」的写法在首次启动时会自动搬过来。
"""
import os
import shutil

APP_NAME = "Ciallo~"

# 会被搬走的旧文件 / 目录（相对 exe 同目录）
LEGACY_ITEMS = ("config.json", "tasks.json", "received")


def app_dir():
    """exe 所在目录（源码运行时是 .py 所在目录）"""
    import sys
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


def data_dir():
    """%APPDATA%\\Ciallo~，存在于每台机器，且不会被程序目录权限卡住"""
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, APP_NAME)
    os.makedirs(path, exist_ok=True)
    return path


DATA_DIR = data_dir()
CONFIG_PATH = os.path.join(DATA_DIR, "config.json")
TASKS_PATH = os.path.join(DATA_DIR, "tasks.json")
RECEIVED_DIR = os.path.join(DATA_DIR, "received")
MEMORY_DIR = os.path.join(DATA_DIR, "memory")
WORKSPACE_DIR = os.path.join(DATA_DIR, "workspace")   # AI 自己的动手区
WORKSPACE_INBOX = os.path.join(WORKSPACE_DIR, "inbox")  # 拖进来的文件先落这儿
CONTEXT_DIR = os.path.join(DATA_DIR, "context")       # 默认上下文文件夹
BACKUP_DIR = os.path.join(DATA_DIR, "backups")        # 改文件前的原件


def desktop_dir():
    """桌面目录。OneDrive 接管桌面时会变，所以先问系统要"""
    home = os.path.expanduser("~")
    for name in ("Desktop", "桌面"):
        p = os.path.join(home, name)
        if os.path.isdir(p):
            return p
    return os.path.join(home, "Desktop")


DESK_WORKBENCH = os.path.join(desktop_dir(), "肥鱼工作台")   # 桌面上看得见的工作台


def ensure_dirs():
    for d in (RECEIVED_DIR, MEMORY_DIR, WORKSPACE_DIR, WORKSPACE_INBOX,
              CONTEXT_DIR, BACKUP_DIR, DESK_WORKBENCH):
        os.makedirs(d, exist_ok=True)


def context_dir(cfg=None):
    """默认上下文文件夹；设置里可以改成别的目录"""
    custom = ((cfg or {}).get("context_dir") or "").strip()
    if custom and os.path.isdir(custom):
        return custom
    return CONTEXT_DIR


def migrate_legacy(src_dir=None):
    """把旧的「exe 同目录」数据搬到用户目录，返回搬走的项。

    只在新位置还没有同名项时搬，避免覆盖用户已经在新目录里攒下的数据。
    """
    src_dir = src_dir or app_dir()
    if os.path.normcase(os.path.abspath(src_dir)) == os.path.normcase(os.path.abspath(DATA_DIR)):
        return []
    moved = []
    for name in LEGACY_ITEMS:
        old = os.path.join(src_dir, name)
        new = os.path.join(DATA_DIR, name)
        if not os.path.exists(old) or os.path.exists(new):
            continue
        try:
            shutil.move(old, new)
            moved.append(name)
        except Exception as ex:      # 文件被占用时退化成复制，别让启动失败
            try:
                if os.path.isdir(old):
                    shutil.copytree(old, new, dirs_exist_ok=True)
                else:
                    shutil.copy2(old, new)
                moved.append(name)
            except Exception:
                print("旧数据搬迁失败 %s: %s" % (name, ex))
    return moved
