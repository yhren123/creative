# -*- coding: utf-8 -*-
"""提示词管理的数据层（SQLite）。

表结构（2026-12-25 二次精简：提示词只管名称/备注/文本，没有中英文、主次、变体）：
  prompt_category   分类树（无限级，parent_id 自关联，sort 排序）
  prompt_tag        标签：名称 / 备注 + ai_model（anima / krea2 / minimaxh3 …）
  prompt_tag_prompt 标签下的多条提示词：名称 / 文本 / 备注
  prompt_record     最终提示词记录（title + positive/negative + 版本，兼容保留）
  prompt_version    记录的历史版本

数据库文件：%APPDATA%\\Ciallo~\\data\\prompt.db（WAL 模式）。
旧库（有 prompt/negative/weight/enabled/favorite/name_ja 列）会在 init_db() 时自动迁移到新结构。
"""
from __future__ import annotations

import datetime
import os
import sqlite3

import paths

DB_DIR = os.path.join(paths.DATA_DIR, "data")
DB_PATH = os.path.join(DB_DIR, "prompt.db")


def _now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def connect():
    os.makedirs(DB_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    # 迁移里要 RENAME/DROP 表：打开 legacy_alter_table，避免 SQLite 把别的表的外键引用跟着改名
    conn.execute("PRAGMA legacy_alter_table=ON")
    conn.execute("PRAGMA foreign_keys=ON")
    conn.execute("PRAGMA journal_mode=WAL")
    return conn


_SCHEMA = """
CREATE TABLE IF NOT EXISTS prompt_category (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    parent_id INTEGER REFERENCES prompt_category(id) ON DELETE CASCADE,
    sort INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prompt_tag (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    category_id INTEGER REFERENCES prompt_category(id) ON DELETE SET NULL,
    name TEXT NOT NULL,
    note TEXT NOT NULL DEFAULT '',
    ai_model TEXT NOT NULL DEFAULT 'anima',
    sort INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prompt_tag_prompt (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    tag_id INTEGER NOT NULL REFERENCES prompt_tag(id) ON DELETE CASCADE,
    name TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    sort INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prompt_record (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL DEFAULT '未命名提示词',
    positive TEXT NOT NULL DEFAULT '',
    negative TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    favorite INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prompt_version (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    record_id INTEGER NOT NULL REFERENCES prompt_record(id) ON DELETE CASCADE,
    positive TEXT NOT NULL DEFAULT '',
    negative TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prompt_role (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    base_desc TEXT NOT NULL DEFAULT '',
    notes TEXT NOT NULL DEFAULT '',
    ai_model TEXT NOT NULL DEFAULT 'anima',
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prompt_role_image (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role_id INTEGER NOT NULL REFERENCES prompt_role(id) ON DELETE CASCADE,
    file TEXT NOT NULL,
    sort INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prompt_role_item (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role_id INTEGER NOT NULL REFERENCES prompt_role(id) ON DELETE CASCADE,
    tag_id INTEGER,
    tag_name TEXT NOT NULL DEFAULT '',
    prompt_name TEXT NOT NULL DEFAULT '',
    text TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    sort INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prompt_assembly (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    role_id INTEGER REFERENCES prompt_role(id) ON DELETE SET NULL,
    role_name TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL DEFAULT '',
    raw_text TEXT NOT NULL DEFAULT '',
    ai_text TEXT NOT NULL DEFAULT '',
    ai_model TEXT NOT NULL DEFAULT '',
    note TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS idea (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    content TEXT NOT NULL DEFAULT '',
    one_liner TEXT NOT NULL DEFAULT '',
    tags TEXT NOT NULL DEFAULT '',
    status TEXT NOT NULL DEFAULT 'unused',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outline (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL DEFAULT '',
    logline TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS outline_chapter (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    outline_id INTEGER NOT NULL REFERENCES outline(id) ON DELETE CASCADE,
    sort INTEGER NOT NULL DEFAULT 0,
    title TEXT NOT NULL DEFAULT '',
    summary TEXT NOT NULL DEFAULT '',
    content TEXT NOT NULL DEFAULT '',
    created_by TEXT NOT NULL DEFAULT 'manual',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS prompt_ai_template (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    task TEXT NOT NULL DEFAULT 'optimize',
    system_prompt TEXT NOT NULL DEFAULT '',
    enabled INTEGER NOT NULL DEFAULT 1,
    updated_at TEXT NOT NULL
);
"""

# 优化提示词（AI 润色）默认模板：和参考项目 ai_adapter.refine_with_llm 的规则一致
DEFAULT_OPTIMIZE_TEMPLATE = (
    "你是图片生成模型的提示词优化助手。请把用户给的提示词改写得更连贯、更自然、更适合生图：\n"
    "1. 保持原有外貌 / 服装 / 姿势 / 镜头 / 场景信息不丢失；\n"
    "2. 可以调整语序、补连接词、合并重复表达、消除相互矛盾的内容；\n"
    "3. 不要加入原文本里没有的新特征，不要编造设定；\n"
    "4. 不要输出解释、不要 markdown、不要用 (tag:1.2) 权重语法；\n"
    "5. 输出语言跟随原文：原文是英文就输出英文，原文是中文就输出中文（除非原文混用，以英文为主）；\n"
    "6. 只输出优化后的提示词文本本身。"
)


# 模型枚举：标签/提示词按 ai_model 分模型保存（内置几个常用的，允许自定义）
AI_MODELS = [
    ("anima", "Anima"),
    ("krea2", "Krea2"),
    ("minimaxh3", "MiniMax H3"),
]
DEFAULT_AI_MODEL = AI_MODELS[0][0]
# 迁移旧库时旧标签归属到哪个模型
_LEGACY_MODEL = DEFAULT_AI_MODEL


def model_label(mid):
    for k, v in AI_MODELS:
        if k == mid:
            return v
    return mid or ""


def models_available():
    """内置模型 + 数据库里出现过的自定义 ai_model"""
    seen = [k for k, _ in AI_MODELS]
    out = [(k, model_label(k)) for k in seen]
    conn = _connect()
    try:
        for (mid,) in conn.execute("SELECT DISTINCT ai_model FROM prompt_tag "
                                   "WHERE ai_model NOT IN (%s)" % ",".join("?" * len(seen)), seen):
            if mid:
                out.append((mid, mid))
    finally:
        conn.close()
    return out


def init_db():
    conn = connect()
    try:
        conn.executescript(_SCHEMA)
        _migrate(conn)
        conn.commit()
        _seed(conn)
        _seed_ai_template(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def _migrate(conn):
    """老库结构升级：标签表去掉 name_cn/name_en/main_prompt/is_required；
    prompt_tag_sel（变体）→ prompt_tag_prompt（一个标签多条提示词）；主提示词搬成一条普通提示词。"""
    cols = {r[1] for r in conn.execute("PRAGMA table_info(prompt_tag)")}
    legacy_cols = {"prompt", "weight", "name_ja", "enabled", "favorite"}
    has_uncat = False
    if cols & legacy_cols:
        # 最早的老结构：重建 prompt_tag，建完再按新结构补列
        has_uncat = True
        _rebuild_tag_table(conn, cols)
    cols = {r[1] for r in conn.execute("PRAGMA table_info(prompt_tag)")}
    if "is_required" in cols:
        conn.execute("ALTER TABLE prompt_tag DROP COLUMN is_required")
    if "ai_model" not in cols:
        conn.execute("ALTER TABLE prompt_tag ADD COLUMN ai_model TEXT NOT NULL DEFAULT '%s'" % _LEGACY_MODEL)

    # 提示词表（一个标签多条）
    conn.execute("""CREATE TABLE IF NOT EXISTS prompt_tag_prompt (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        tag_id INTEGER NOT NULL REFERENCES prompt_tag(id) ON DELETE CASCADE,
        name TEXT NOT NULL DEFAULT '',
        text TEXT NOT NULL DEFAULT '',
        note TEXT NOT NULL DEFAULT '',
        sort INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL)""")

    # 旧 prompt_tag_sel（变体）→ prompt_tag_prompt（只做一次）
    has_sel = conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='prompt_tag_sel'").fetchone()
    if has_sel:
        conn.execute("INSERT INTO prompt_tag_prompt (tag_id, name, text, sort, created_at) "
                     "SELECT tag_id, name, COALESCE(prompt,''), id, ? FROM prompt_tag_sel", (_now(),))
        conn.execute("DROP TABLE prompt_tag_sel")

    # main_prompt（旧的「主提示词」）搬成该标签的第一条提示词，然后去掉 main_prompt/name_cn/name_en 列
    cols = {r[1] for r in conn.execute("PRAGMA table_info(prompt_tag)")}
    if "main_prompt" in cols:
        rows = conn.execute("SELECT id, name, main_prompt FROM prompt_tag WHERE COALESCE(main_prompt,'')<>''").fetchall()
        for r in rows:
            conn.execute("INSERT INTO prompt_tag_prompt (tag_id, name, text, sort, created_at) "
                         "VALUES (?, ?, ?, -1, ?)", (r[0], r[1], r[2], _now()))
        conn.execute("ALTER TABLE prompt_tag DROP COLUMN main_prompt")
    cols = {r[1] for r in conn.execute('PRAGMA table_info(prompt_tag)')}
    if "name_cn" in cols:
        conn.execute("ALTER TABLE prompt_tag DROP COLUMN name_cn")
    if "name_en" in cols:
        conn.execute("ALTER TABLE prompt_tag DROP COLUMN name_en")

    _migrate_outline_chapters(conn)

    # 角色 / 拼装记录保存的改为完整文本（不再保存提示词 id），老库补列；角色新增参考图
    cols = _table_cols(conn, "prompt_role_item")
    if "tag_id" not in cols and cols:
        conn.execute("ALTER TABLE prompt_role_item ADD COLUMN tag_id INTEGER")
    cols = _table_cols(conn, "prompt_assembly")
    if "role_id" not in cols and cols:
        conn.execute("ALTER TABLE prompt_assembly ADD COLUMN role_id INTEGER")
    if "role_name" not in cols and cols:
        conn.execute("ALTER TABLE prompt_assembly ADD COLUMN role_name TEXT NOT NULL DEFAULT ''")
    conn.execute("""CREATE TABLE IF NOT EXISTS prompt_role_image (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        role_id INTEGER NOT NULL REFERENCES prompt_role(id) ON DELETE CASCADE,
        file TEXT NOT NULL,
        sort INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL)""")

    # 最早结构重建时临时改名的旧表：直接丢掉（数据已搬进 prompt_tag / prompt_tag_prompt）
    if has_uncat or conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='prompt_tag_old'").fetchone():
        conn.execute("DROP TABLE IF EXISTS prompt_tag_old")
    return True


def _migrate_outline_chapters(conn):
    """老大纲（只有 content）补一条章节记录；content 为空则不造章节"""
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='outline'").fetchone():
        return
    if not conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='outline_chapter'").fetchone():
        return
    rows = conn.execute("SELECT o.id, o.content FROM outline o WHERE NOT EXISTS "
                        "(SELECT 1 FROM outline_chapter c WHERE c.outline_id = o.id)").fetchall()
    for r in rows:
        content = (r["content"] or "").strip()
        if not content:
            continue
        title, body = _split_first_chapter(content)
        now = _now()
        conn.execute("INSERT INTO outline_chapter(outline_id, sort, title, summary, content, created_by, created_at, updated_at) "
                     "VALUES(?,?,?,?,?,?,?,?)", (r["id"], 0, title, "", body, "manual", now, now))


def _split_first_chapter(content):
    """把一段 Markdown 内容拆成 (首标题, 正文)：第一个 ## 行作章节标题，去掉它本身"""
    lines = content.splitlines()
    for i, ln in enumerate(lines):
        st = ln.strip()
        if st.startswith("## "):
            title = st[3:].strip() or "第 1 章"
            body = "\n".join(lines[i + 1:]).strip()
            return title, body
    return "第 1 章", content.strip()


def _table_cols(conn, table):
    return {r[1] for r in conn.execute("PRAGMA table_info(%s)" % table)}


def _rebuild_tag_table(conn, cols):
    """最早的老结构（prompt/weight/name_ja/…）重建为干净的新 prompt_tag。
    先把旧表数据读出来再建新表，不用 RENAME（RENAME 会被 SQLite 把别的表的外键引用一起改掉）。"""
    conn.execute("PRAGMA foreign_keys=OFF")
    old_rows = conn.execute("SELECT * FROM prompt_tag").fetchall()
    old_names = {r[1] for r in conn.execute("PRAGMA table_info(prompt_tag)")}
    conn.execute("DROP TABLE prompt_tag")
    conn.execute("""CREATE TABLE prompt_tag (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        category_id INTEGER REFERENCES prompt_category(id) ON DELETE SET NULL,
        name TEXT NOT NULL,
        note TEXT NOT NULL DEFAULT '',
        ai_model TEXT NOT NULL DEFAULT '""" + _LEGACY_MODEL + """',
        sort INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL)""")
    for r in old_rows:
        d = dict(r)
        note = d.get("note") or ""
        ai = d.get("ai_model") or _LEGACY_MODEL
        conn.execute("INSERT INTO prompt_tag (id, category_id, name, note, ai_model, sort, created_at) "
                     "VALUES (?,?,?,?,?,?,?)",
                     (d.get("id"), d.get("category_id"), d.get("name") or "",
                      note, ai, d.get("sort") or 0, d.get("created_at") or _now()))
    # 旧 prompt 列（当时同时当正文用）→ 迁成一条提示词
    if "prompt" in old_names:
        conn.execute("""CREATE TABLE IF NOT EXISTS prompt_tag_prompt (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            tag_id INTEGER NOT NULL REFERENCES prompt_tag(id) ON DELETE CASCADE,
            name TEXT NOT NULL DEFAULT '',
            text TEXT NOT NULL DEFAULT '',
            note TEXT NOT NULL DEFAULT '',
            sort INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL)""")
        for r in old_rows:
            d = dict(r)
            if (d.get("prompt") or "").strip():
                conn.execute("INSERT INTO prompt_tag_prompt (tag_id, name, text, sort, created_at) "
                             "VALUES (?, ?, ?, 0, ?)", (d.get("id"), d.get("name") or "", d["prompt"], _now()))
    conn.execute("PRAGMA foreign_keys=ON")


def _seed(conn):
    """空库时灌一份需求文档里的示例标签树（只灌一次，之后用户可随意改）"""
    if conn.execute("SELECT COUNT(*) FROM prompt_category").fetchone()[0] > 0:
        return
    now = _now()
    tree = {
        "人物": {
            "性别": ["男", "女", "未知"],
            "年龄": ["少女", "青年", "老年"],
            "发型": ["长发", "短发", "双马尾", "单马尾"],
            "发色": ["银发", "金发", "黑发", "粉发", "蓝发"],
            "眼睛": ["蓝色眼睛", "红色眼睛", "金色眼睛"],
            "服装": ["女仆装", "校服", "和服", "连衣裙"],
            "表情": ["微笑", "悲伤", "生气", "害羞", "惊讶"],
        },
        "场景": {
            "室内": ["卧室", "教室", "咖啡馆"],
            "室外": ["街道", "海滩", "操场"],
            "自然": ["森林", "花田", "雪山"],
            "奇幻": ["魔法阵", "祭坛", "遗迹"],
        },
        "背景": {
            "城市": ["霓虹街景", "现代都市"],
            "校园": ["樱花道", "教学楼"],
            "森林": ["林间小路", "晨雾森林"],
        },
        "风格": {
            "日系二次元": ["赛璐璐", "厚涂", "水彩"],
            "像素风": ["像素画"],
        },
        "镜头与构图": {
            "全身": ["全身构图"],
            "半身": ["半身构图"],
            "特写": ["面部特写"],
            "俯视": ["俯视视角"],
        },
    }
    add_category = ("INSERT INTO prompt_category(name, parent_id, sort, created_at) "
                    "VALUES(?,?,?,?)")
    add_tag = ("INSERT INTO prompt_tag(category_id, name, note, sort, created_at, ai_model) "
               "VALUES(?,?,?,?,?,?)")
    sort = 0
    for top, subs in tree.items():
        cur = conn.execute(add_category, (top, None, sort, now))
        sort += 1
        top_id = cur.lastrowid
        for sub, values in subs.items():
            cur = conn.execute(add_category, (sub, top_id, 0, now))
            cat_id = cur.lastrowid
            for i, v in enumerate(values):
                conn.execute(add_tag, (cat_id, v, "", i, now, _LEGACY_MODEL))


def _seed_ai_template(conn):
    """空库时灌一条默认的「AI 优化提示词」模板"""
    if conn.execute("SELECT COUNT(*) FROM prompt_ai_template").fetchone()[0] > 0:
        return
    conn.execute(
        "INSERT INTO prompt_ai_template(name, task, system_prompt, enabled, updated_at) "
        "VALUES(?,?,?,1,?)", ("默认 · 提示词润色", "optimize", DEFAULT_OPTIMIZE_TEMPLATE, _now()))


def _connect():
    return connect()


# ------------------------------------------------------------
# 分类
# ------------------------------------------------------------
def list_categories():
    conn = _connect()
    try:
        rows = conn.execute(
            "SELECT id, name, parent_id, sort FROM prompt_category ORDER BY sort, id").fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def add_category(name, parent_id=None):
    conn = _connect()
    try:
        cur = conn.execute(
            "INSERT INTO prompt_category(name, parent_id, sort, created_at) VALUES(?,?,?,?)",
            (name, parent_id, 99, _now()))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def rename_category(cid, name):
    conn = _connect()
    try:
        conn.execute("UPDATE prompt_category SET name=? WHERE id=?", (name, cid))
        conn.commit()
    finally:
        conn.close()


def delete_category(cid):
    """删分类：子分类跟着删，标签不删只把 category_id 置空（保留 tag 数据）"""
    conn = _connect()
    try:
        conn.execute("UPDATE prompt_tag SET category_id=NULL WHERE category_id=?", (cid,))
        conn.execute("DELETE FROM prompt_category WHERE id=?", (cid,))
        conn.commit()
    finally:
        conn.close()


# ------------------------------------------------------------
# 标签（名称 / 备注 / ai_model）
# ------------------------------------------------------------
_TAG_COLS = "id, category_id, name, note, ai_model, sort, created_at"


def list_tags(category_id=None, search="", ai_model=None):
    conn = _connect()
    try:
        sql = "SELECT %s FROM prompt_tag" % _TAG_COLS
        args, where = [], []
        if category_id is not None:
            where.append("category_id=?")
            args.append(category_id)
        if ai_model is not None:
            where.append("ai_model=?")
            args.append(ai_model)
        if search:
            where.append("(name LIKE ? OR note LIKE ? OR EXISTS (SELECT 1 FROM prompt_tag_prompt p "
                         "WHERE p.tag_id = prompt_tag.id AND (p.name LIKE ? OR p.text LIKE ?)))")
            like = "%" + search + "%"
            args += [like, like, like, like]
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY sort, id"
        rows = conn.execute(sql, args).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def list_all_tags(ai_model=None):
    return list_tags(ai_model=ai_model)


def get_tag(tag_id):
    conn = _connect()
    try:
        r = conn.execute("SELECT %s FROM prompt_tag WHERE id=?" % _TAG_COLS, (tag_id,)).fetchone()
    finally:
        conn.close()
    return dict(r) if r else None


def add_tag(category_id, name, note="", ai_model=None):
    conn = _connect()
    try:
        cur = conn.execute(
            "INSERT INTO prompt_tag(category_id, name, note, ai_model, sort, created_at) "
            "VALUES(?,?,?,?,?,?)",
            (category_id, name, note, ai_model or DEFAULT_AI_MODEL, 99, _now()))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def update_tag(tag_id, **kw):
    fields = [k for k in kw if k in ("category_id", "name", "note", "ai_model", "sort")]
    if not fields:
        return
    vals = [kw[f] for f in fields]
    conn = _connect()
    try:
        sql = "UPDATE prompt_tag SET " + ", ".join(f + "=?" for f in fields) + " WHERE id=?"
        conn.execute(sql, vals + [tag_id])
        conn.commit()
    finally:
        conn.close()


def delete_tag(tag_id):
    conn = _connect()
    try:
        conn.execute("DELETE FROM prompt_tag WHERE id=?", (tag_id,))
        conn.commit()
    finally:
        conn.close()


# ------------------------------------------------------------
# 标签下的提示词：一个标签对应多条（名称 / 文本 / 备注）
# ------------------------------------------------------------
def list_prompts(tag_id):
    conn = _connect()
    try:
        rows = conn.execute("SELECT id, tag_id, name, text, note, sort FROM prompt_tag_prompt "
                            "WHERE tag_id=? ORDER BY sort, id", (tag_id,)).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def get_prompt(prompt_id):
    conn = _connect()
    try:
        r = conn.execute("SELECT id, tag_id, name, text, note, sort FROM prompt_tag_prompt "
                         "WHERE id=?", (prompt_id,)).fetchone()
    finally:
        conn.close()
    return dict(r) if r else None


def add_prompt(tag_id, name="", text="", note=""):
    conn = _connect()
    try:
        cur = conn.execute("INSERT INTO prompt_tag_prompt(tag_id, name, text, note, sort, created_at) "
                           "VALUES(?,?,?,?,?,?)", (tag_id, name, text, note, 99, _now()))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def update_prompt(prompt_id, name=None, text=None, note=None):
    fields, vals = [], []
    for k, v in (("name", name), ("text", text), ("note", note)):
        if v is not None:
            fields.append(k + "=?"); vals.append(v)
    if not fields:
        return
    conn = _connect()
    try:
        conn.execute("UPDATE prompt_tag_prompt SET " + ", ".join(fields) + " WHERE id=?",
                     vals + [prompt_id])
        conn.commit()
    finally:
        conn.close()


def delete_prompt(prompt_id):
    conn = _connect()
    try:
        conn.execute("DELETE FROM prompt_tag_prompt WHERE id=?", (prompt_id,))
        conn.commit()
    finally:
        conn.close()


def count_prompts(tag_id):
    conn = _connect()
    try:
        return conn.execute("SELECT COUNT(*) FROM prompt_tag_prompt WHERE tag_id=?", (tag_id,)).fetchone()[0]
    finally:
        conn.close()


# ------------------------------------------------------------
# 提示词记录 + 版本
# ------------------------------------------------------------
def list_records(search=""):
    conn = _connect()
    try:
        sql = ("SELECT id, title, positive, negative, note, favorite, created_at, updated_at "
               "FROM prompt_record")
        args = []
        if search:
            sql += " WHERE title LIKE ? OR positive LIKE ? OR negative LIKE ? OR note LIKE ?"
            like = "%" + search + "%"
            args = [like] * 4
        sql += " ORDER BY favorite DESC, updated_at DESC, id DESC"
        rows = conn.execute(sql, args).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def get_record(rec_id):
    conn = _connect()
    try:
        r = conn.execute("SELECT id, title, positive, negative, note, favorite, created_at, "
                         "updated_at FROM prompt_record WHERE id=?", (rec_id,)).fetchone()
    finally:
        conn.close()
    return dict(r) if r else None


def create_record(title, positive="", negative="", note=""):
    conn = _connect()
    try:
        now = _now()
        cur = conn.execute(
            "INSERT INTO prompt_record(title, positive, negative, note, created_at, updated_at) "
            "VALUES(?,?,?,?,?,?)", (title, positive, negative, note, now, now))
        rid = cur.lastrowid
        conn.execute("INSERT INTO prompt_version(record_id, positive, negative, note, created_at) "
                     "VALUES(?,?,?,?,?)", (rid, positive, negative, note, now))
        conn.commit()
        return rid
    finally:
        conn.close()


def save_record(rec_id, title=None, positive=None, negative=None, note=None):
    """保存并留一版历史；内容没变就不加版本"""
    conn = _connect()
    try:
        cur = conn.execute("SELECT title, positive, negative, note FROM prompt_record WHERE id=?",
                           (rec_id,)).fetchone()
        if cur is None:
            return
        new = {"title": cur["title"], "positive": cur["positive"],
               "negative": cur["negative"], "note": cur["note"]}
        if title is not None:
            new["title"] = title
        if positive is not None:
            new["positive"] = positive
        if negative is not None:
            new["negative"] = negative
        if note is not None:
            new["note"] = note
        changed = any(new[k] != cur[k] for k in ("positive", "negative", "note"))
        now = _now()
        conn.execute("UPDATE prompt_record SET title=?, positive=?, negative=?, note=?, updated_at=? "
                     "WHERE id=?", (new["title"], new["positive"], new["negative"], new["note"],
                                    now, rec_id))
        if changed:
            conn.execute("INSERT INTO prompt_version(record_id, positive, negative, note, created_at) "
                         "VALUES(?,?,?,?,?)", (rec_id, new["positive"], new["negative"],
                                               new["note"], now))
        conn.commit()
    finally:
        conn.close()


def set_record_favorite(rec_id, on):
    conn = _connect()
    try:
        conn.execute("UPDATE prompt_record SET favorite=? WHERE id=?", (1 if on else 0, rec_id))
        conn.commit()
    finally:
        conn.close()


def delete_record(rec_id):
    conn = _connect()
    try:
        conn.execute("DELETE FROM prompt_record WHERE id=?", (rec_id,))
        conn.commit()
    finally:
        conn.close()


def list_versions(rec_id):
    conn = _connect()
    try:
        rows = conn.execute("SELECT id, record_id, positive, negative, note, created_at "
                            "FROM prompt_version WHERE record_id=? ORDER BY id DESC", (rec_id,)).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def restore_version(ver_id):
    """把某版本写回为当前内容（同时新增一版历史）"""
    conn = _connect()
    try:
        v = conn.execute("SELECT record_id, positive, negative, note FROM prompt_version WHERE id=?",
                         (ver_id,)).fetchone()
        if v is None:
            return False
        rid = v["record_id"]
        now = _now()
        conn.execute("UPDATE prompt_record SET positive=?, negative=?, note=?, updated_at=? WHERE id=?",
                     (v["positive"], v["negative"], v["note"], now, rid))
        conn.execute("INSERT INTO prompt_version(record_id, positive, negative, note, created_at) "
                     "VALUES(?,?,?,?,?)", (rid, v["positive"], v["negative"], v["note"], now))
        conn.commit()
        return True
    finally:
        conn.close()


# ------------------------------------------------------------
# 组装提示词：把标签下的提示词拼成一串
# ------------------------------------------------------------
def compose_prompt(tag_ids):
    """把选中标签下的所有提示词用逗号拼起来（第二个返回值恒为空列表，保留签名兼容旧调用）"""
    if not tag_ids:
        return "", []
    conn = _connect()
    try:
        ids = list(dict.fromkeys(list(tag_ids)))
        marks = ",".join("?" * len(ids))
        missing = []
        parts = []
        for r in conn.execute("SELECT p.text FROM prompt_tag_prompt p JOIN prompt_tag t ON t.id=p.tag_id "
                              "WHERE p.tag_id IN (%s) ORDER BY t.sort, t.id, p.sort, p.id" % marks, ids):
            if r["text"].strip():
                parts.append(r["text"].strip())
    finally:
        conn.close()
    return ", ".join(parts), missing


# ------------------------------------------------------------
# 角色（拼装保存）：角色 = 名字 + 一组取值（tag/标签名/提示词文本），保存为可复用模板
# ------------------------------------------------------------
ROLE_IMG_DIR = os.path.join(DB_DIR, "role_images")


def role_image_dir():
    os.makedirs(ROLE_IMG_DIR, exist_ok=True)
    return ROLE_IMG_DIR


def _count_images(conn, role_id):
    return conn.execute("SELECT COUNT(*) FROM prompt_role_image WHERE role_id=?", (role_id,)).fetchone()[0]


def list_roles(ai_model=None, search=""):
    conn = _connect()
    try:
        sql = ("SELECT r.id, r.name, r.base_desc, r.notes, r.ai_model, r.created_at, "
               "(SELECT COUNT(*) FROM prompt_role_item i WHERE i.role_id=r.id) AS item_count, "
               "(SELECT COUNT(*) FROM prompt_role_image g WHERE g.role_id=r.id) AS image_count, "
               "(SELECT g.file FROM prompt_role_image g WHERE g.role_id=r.id ORDER BY g.sort, g.id LIMIT 1) AS cover "
               "FROM prompt_role r")
        args, where = [], []
        if ai_model:
            where.append("r.ai_model=?")
            args.append(ai_model)
        if search:
            where.append("(r.name LIKE ? OR r.base_desc LIKE ? OR r.notes LIKE ?)")
            like = "%" + search + "%"
            args += [like, like, like]
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY r.id DESC"
        rows = conn.execute(sql, args).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def get_role(role_id):
    conn = _connect()
    try:
        r = conn.execute("SELECT id, name, base_desc, notes, ai_model, created_at FROM prompt_role WHERE id=?",
                         (role_id,)).fetchone()
        if r is None:
            return None
        role = dict(r)
        role["items"] = [dict(x) for x in conn.execute(
            "SELECT id, role_id, tag_id, tag_name, prompt_name, text, note, sort FROM prompt_role_item "
            "WHERE role_id=? ORDER BY sort, id", (role_id,)).fetchall()]
        role["images"] = [dict(x) for x in conn.execute(
            "SELECT id, role_id, file, sort FROM prompt_role_image WHERE role_id=? ORDER BY sort, id",
            (role_id,)).fetchall()]
    finally:
        conn.close()
    return role


def _insert_role_items(conn, rid, items, now):
    # 角色保存的是拼装时的提示词文本（tag_name/prompt_name/text），不依赖提示词表里的 id
    for i, it in enumerate(items or []):
        conn.execute("INSERT INTO prompt_role_item(role_id, tag_id, tag_name, prompt_name, text, note, sort, created_at) "
                     "VALUES(?,?,?,?,?,?,?,?)",
                     (rid, it.get("tag_id"), it.get("tag_name", ""), it.get("prompt_name", ""),
                      it.get("text", ""), it.get("note", ""), i, now))


def add_role(name, base_desc="", notes="", ai_model=None, items=None, images=None):
    """items: [{tag_name, prompt_name, text, note}]（文本快照）；images: [{file, sort}]"""
    conn = _connect()
    try:
        now = _now()
        cur = conn.execute("INSERT INTO prompt_role(name, base_desc, notes, ai_model, created_at) "
                           "VALUES(?,?,?,?,?)",
                           (name, base_desc, notes, ai_model or DEFAULT_AI_MODEL, now))
        rid = cur.lastrowid
        _insert_role_items(conn, rid, items, now)
        for i, im in enumerate(images or []):
            conn.execute("INSERT INTO prompt_role_image(role_id, file, sort, created_at) VALUES(?,?,?,?)",
                         (rid, im["file"], im.get("sort", i), now))
        conn.commit()
        return rid
    finally:
        conn.close()


def update_role(role_id, name=None, base_desc=None, notes=None, items=None, images=None):
    conn = _connect()
    try:
        cur = conn.execute("SELECT name, base_desc, notes FROM prompt_role WHERE id=?", (role_id,)).fetchone()
        if cur is None:
            return False
        conn.execute("UPDATE prompt_role SET name=?, base_desc=?, notes=? WHERE id=?",
                     (name if name is not None else cur["name"],
                      base_desc if base_desc is not None else cur["base_desc"],
                      notes if notes is not None else cur["notes"], role_id))
        now = _now()
        if items is not None:
            conn.execute("DELETE FROM prompt_role_item WHERE role_id=?", (role_id,))
            _insert_role_items(conn, role_id, items, now)
        old_files = []
        if images is not None:
            old_files = [r[0] for r in conn.execute("SELECT file FROM prompt_role_image WHERE role_id=?", (role_id,))]
            conn.execute("DELETE FROM prompt_role_image WHERE role_id=?", (role_id,))
            for i, im in enumerate(images):
                conn.execute("INSERT INTO prompt_role_image(role_id, file, sort, created_at) VALUES(?,?,?,?)",
                             (role_id, im["file"], im.get("sort", i), now))
        conn.commit()
        keep = {im["file"] for im in (images or [])}
        for f in old_files:
            if f not in keep:
                _remove_image_file(f)
        return True
    finally:
        conn.close()


def attach_role_image(role_id, file, sort=None):
    """给角色挂一张参考图（file 是 role_images 目录里的文件名）"""
    conn = _connect()
    try:
        if sort is None:
            sort = conn.execute("SELECT COALESCE(MAX(sort), -1) + 1 FROM prompt_role_image WHERE role_id=?",
                                (role_id,)).fetchone()[0]
        cur = conn.execute("INSERT INTO prompt_role_image(role_id, file, sort, created_at) VALUES(?,?,?,?)",
                           (role_id, file, sort, _now()))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def remove_role_image(role_id, file):
    """移除角色的某张参考图并删文件"""
    conn = _connect()
    try:
        conn.execute("DELETE FROM prompt_role_image WHERE role_id=? AND file=?", (role_id, file))
        conn.commit()
    finally:
        conn.close()
    _remove_image_file(file)


def clear_role_images(role_id):
    """移除角色的全部参考图并删文件"""
    conn = _connect()
    try:
        files = [r[0] for r in conn.execute("SELECT file FROM prompt_role_image WHERE role_id=?", (role_id,))]
        conn.execute("DELETE FROM prompt_role_image WHERE role_id=?", (role_id,))
        conn.commit()
    finally:
        conn.close()
    for f in files:
        _remove_image_file(f)


def _remove_image_file(name):
    try:
        path = os.path.join(ROLE_IMG_DIR, os.path.basename(name or ""))
        if name and os.path.isfile(path):
            os.remove(path)
    except OSError:
        pass


def delete_role(role_id):
    conn = _connect()
    try:
        files = [r[0] for r in conn.execute("SELECT file FROM prompt_role_image WHERE role_id=?", (role_id,))]
        conn.execute("DELETE FROM prompt_role WHERE id=?", (role_id,))
        conn.commit()
    finally:
        conn.close()
    for f in files:
        _remove_image_file(f)


def join_role_text(items, base_desc=""):
    """把角色取值的 text 按顺序拼成一段（逗号分隔）"""
    parts = []
    base = (base_desc or "").strip().rstrip(".")
    if base:
        parts.append(base)
    seen = {base.lower()} if base else set()
    for it in items or []:
        t = (it.get("text") or "").strip().rstrip(".")
        if not t or t.lower() in seen:
            continue
        seen.add(t.lower())
        parts.append(t)
    return ", ".join(parts)


# ------------------------------------------------------------
# 拼装记录：保存「组装成的角色 / 拼好的提示词」
# ------------------------------------------------------------
def list_assemblies(limit=100):
    conn = _connect()
    try:
        rows = conn.execute("SELECT id, role_id, role_name, title, raw_text, ai_text, ai_model, note, "
                            "created_at, updated_at FROM prompt_assembly ORDER BY id DESC LIMIT ?",
                            (limit,)).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def add_assembly(role_id, title, raw_text, ai_text="", ai_model="", note="", role_name=""):
    conn = _connect()
    try:
        now = _now()
        cur = conn.execute("INSERT INTO prompt_assembly(role_id, role_name, title, raw_text, ai_text, ai_model, note, "
                           "created_at, updated_at) VALUES(?,?,?,?,?,?,?,?,?)",
                           (role_id, role_name, title, raw_text, ai_text, ai_model or "", note, now, now))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def update_assembly(aid, **kw):
    fields = [k for k in kw if k in ("title", "raw_text", "ai_text", "ai_model", "note")]
    if not fields:
        return
    conn = _connect()
    try:
        conn.execute("UPDATE prompt_assembly SET " + ", ".join(f + "=?" for f in fields) +
                     ", updated_at=? WHERE id=?",
                     [kw[f] for f in fields] + [_now(), aid])
        conn.commit()
    finally:
        conn.close()


def delete_assembly(aid):
    conn = _connect()
    try:
        conn.execute("DELETE FROM prompt_assembly WHERE id=?", (aid,))
        conn.commit()
    finally:
        conn.close()


# ------------------------------------------------------------
# AI 提示词模板：多套 system prompt 模板，优化提示词时用当前启用的（没有就回到内置默认）
# ------------------------------------------------------------
def list_ai_templates():
    conn = _connect()
    try:
        rows = conn.execute("SELECT id, name, task, system_prompt, enabled, updated_at FROM prompt_ai_template "
                            "ORDER BY enabled DESC, id ASC").fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def get_ai_template(tid):
    conn = _connect()
    try:
        r = conn.execute("SELECT id, name, task, system_prompt, enabled, updated_at FROM prompt_ai_template "
                         "WHERE id=?", (tid,)).fetchone()
    finally:
        conn.close()
    return dict(r) if r else None


def active_ai_template(task="optimize"):
    conn = _connect()
    try:
        r = conn.execute("SELECT id, name, task, system_prompt, enabled, updated_at FROM prompt_ai_template "
                         "WHERE task=? AND enabled=1 ORDER BY id ASC LIMIT 1", (task,)).fetchone()
    finally:
        conn.close()
    return dict(r) if r else None


def save_ai_template(tid, name, system_prompt, task="optimize", enabled=1):
    conn = _connect()
    try:
        now = _now()
        if tid:
            conn.execute("UPDATE prompt_ai_template SET name=?, task=?, system_prompt=?, enabled=?, updated_at=? "
                         "WHERE id=?", (name, task, system_prompt, 1 if enabled else 0, now, tid))
            out = tid
        else:
            cur = conn.execute("INSERT INTO prompt_ai_template(name, task, system_prompt, enabled, updated_at) "
                               "VALUES(?,?,?,?,?)", (name, task, system_prompt, 1 if enabled else 0, now))
            out = cur.lastrowid
        conn.commit()
        return out
    finally:
        conn.close()


def set_active_ai_template(tid):
    """设为启用：同 task 下只保留一个启用的"""
    conn = _connect()
    try:
        r = conn.execute("SELECT task FROM prompt_ai_template WHERE id=?", (tid,)).fetchone()
        if r is None:
            return False
        conn.execute("UPDATE prompt_ai_template SET enabled=0 WHERE task=? AND id<>?", (r["task"], tid))
        conn.execute("UPDATE prompt_ai_template SET enabled=1 WHERE id=?", (tid,))
        conn.commit()
        return True
    finally:
        conn.close()


def delete_ai_template(tid):
    conn = _connect()
    try:
        conn.execute("DELETE FROM prompt_ai_template WHERE id=?", (tid,))
        conn.commit()
    finally:
        conn.close()


# ------------------------------------------------------------
# 创意管理：idea（灵感碎片） + outline（大纲）
# ------------------------------------------------------------
def list_ideas(status=None, tag=None, search=""):
    """灵感列表：可按 status(unused/used) / tag / 关键词筛选，最近更新在前"""
    conn = _connect()
    try:
        sql = ("SELECT id, content, one_liner, tags, status, created_at, updated_at FROM idea")
        where, args = [], []
        if status:
            where.append("status=?")
            args.append(status)
        if search:
            like = "%" + search + "%"
            where.append("(content LIKE ? OR one_liner LIKE ? OR tags LIKE ?)")
            args += [like, like, like]
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY updated_at DESC, id DESC"
        rows = conn.execute(sql, args).fetchall()
    finally:
        conn.close()
    out = [dict(r) for r in rows]
    if tag:
        tag = tag.strip().lower()
        out = [r for r in out if tag in [x.strip().lower() for x in (r.get("tags") or "").replace("，", ",").split(",") if x.strip()]]
    return out


def idea_tags():
    """所有灵感标签（去重，尽量保持出现顺序）"""
    seen, out = set(), []
    for r in list_ideas():
        for x in (r.get("tags") or "").replace("，", ",").split(","):
            x = x.strip()
            if x and x not in seen:
                seen.add(x)
                out.append(x)
    return out


def get_idea(idea_id):
    conn = _connect()
    try:
        r = conn.execute("SELECT id, content, one_liner, tags, status, created_at, updated_at FROM idea WHERE id=?",
                         (idea_id,)).fetchone()
    finally:
        conn.close()
    return dict(r) if r else None


def add_idea(content="", one_liner="", tags="", status="unused"):
    now = _now()
    conn = _connect()
    try:
        cur = conn.execute("INSERT INTO idea(content, one_liner, tags, status, created_at, updated_at) VALUES(?,?,?,?,?,?)",
                           (content, one_liner, tags, status if status in ("unused", "used") else "unused", now, now))
        conn.commit()
        return cur.lastrowid
    finally:
        conn.close()


def update_idea(idea_id, **kw):
    fields = [k for k in kw if k in ("content", "one_liner", "tags", "status")]
    if not fields:
        return False
    conn = _connect()
    try:
        if conn.execute("SELECT 1 FROM idea WHERE id=?", (idea_id,)).fetchone() is None:
            return False
        vals = [kw[f] for f in fields]
        if "status" in kw and kw["status"] not in ("unused", "used"):
            vals[fields.index("status")] = "unused"
        conn.execute("UPDATE idea SET " + ", ".join(f + "=?" for f in fields) + ", updated_at=? WHERE id=?",
                     vals + [_now(), idea_id])
        conn.commit()
        return True
    finally:
        conn.close()


def set_idea_status(idea_id, status):
    return update_idea(idea_id, status="used" if status == "used" else "unused")


def delete_idea(idea_id):
    conn = _connect()
    try:
        conn.execute("DELETE FROM idea WHERE id=?", (idea_id,))
        conn.commit()
    finally:
        conn.close()


def list_outlines(search=""):
    """大纲列表：标题 / 一句话故事 / 章节数 / 更新时间，最近更新在前"""
    conn = _connect()
    try:
        sql = ("SELECT o.id, o.title, o.logline, o.content, o.created_at, o.updated_at, "
               "(SELECT COUNT(*) FROM outline_chapter c WHERE c.outline_id=o.id) AS chapter_count "
               "FROM outline o")
        args, where = [], []
        if search:
            like = "%" + search + "%"
            where.append("(o.title LIKE ? OR o.logline LIKE ? OR o.content LIKE ? OR EXISTS "
                         "(SELECT 1 FROM outline_chapter c WHERE c.outline_id=o.id AND (c.title LIKE ? OR c.content LIKE ?)))")
            args += [like, like, like, like, like]
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY o.updated_at DESC, o.id DESC"
        rows = conn.execute(sql, args).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def get_outline(outline_id):
    conn = _connect()
    try:
        r = conn.execute("SELECT id, title, logline, content, created_at, updated_at FROM outline WHERE id=?",
                         (outline_id,)).fetchone()
        if r is None:
            return None
        out = dict(r)
        out["chapters"] = [dict(c) for c in conn.execute(
            "SELECT id, outline_id, sort, title, summary, content, created_by, created_at, updated_at "
            "FROM outline_chapter WHERE outline_id=? ORDER BY sort, id", (outline_id,)).fetchall()]
    finally:
        conn.close()
    return out


def add_outline(title="", logline="", content=""):
    now = _now()
    conn = _connect()
    try:
        cur = conn.execute("INSERT INTO outline(title, logline, content, created_at, updated_at) VALUES(?,?,?,?,?)",
                           (title, logline, content, now, now))
        oid = cur.lastrowid
        if (content or "").strip():
            ct, body = _split_first_chapter(content.strip())
            conn.execute("INSERT INTO outline_chapter(outline_id, sort, title, summary, content, created_by, created_at, updated_at) "
                         "VALUES(?,?,?,?,?,?,?,?)", (oid, 0, ct, "", body, "manual", now, now))
        conn.commit()
        return oid
    finally:
        conn.close()


def update_outline(outline_id, **kw):
    fields = [k for k in kw if k in ("title", "logline", "content")]
    if not fields:
        return False
    conn = _connect()
    try:
        if conn.execute("SELECT 1 FROM outline WHERE id=?", (outline_id,)).fetchone() is None:
            return False
        conn.execute("UPDATE outline SET " + ", ".join(f + "=?" for f in fields) + ", updated_at=? WHERE id=?",
                     [kw[f] for f in fields] + [_now(), outline_id])
        conn.commit()
        return True
    finally:
        conn.close()


def delete_outline(outline_id):
    conn = _connect()
    try:
        conn.execute("DELETE FROM outline WHERE id=?", (outline_id,))
        conn.commit()
    finally:
        conn.close()


# ---------- 章节（outline_chapter） ----------
def list_chapters(outline_id):
    conn = _connect()
    try:
        rows = conn.execute("SELECT id, outline_id, sort, title, summary, content, created_by, created_at, updated_at "
                            "FROM outline_chapter WHERE outline_id=? ORDER BY sort, id", (outline_id,)).fetchall()
    finally:
        conn.close()
    return [dict(r) for r in rows]


def add_chapter(outline_id, title="", content="", summary="", created_by="manual", sort=None, after_chapter_id=None):
    """在大纲末尾（或指定章节之后）追加一章；返回章节 id，并刷新大纲 updated_at"""
    now = _now()
    conn = _connect()
    try:
        if sort is None:
            if after_chapter_id is not None:
                a = conn.execute("SELECT sort FROM outline_chapter WHERE id=? AND outline_id=?",
                                 (after_chapter_id, outline_id)).fetchone()
                if a is not None:
                    conn.execute("UPDATE outline_chapter SET sort = sort + 1 WHERE outline_id=? AND sort > ?",
                                 (outline_id, a["sort"]))
                    sort = a["sort"] + 1
            if sort is None:
                sort = conn.execute("SELECT COALESCE(MAX(sort), -1) + 1 FROM outline_chapter WHERE outline_id=?",
                                    (outline_id,)).fetchone()[0]
        cur = conn.execute("INSERT INTO outline_chapter(outline_id, sort, title, summary, content, created_by, created_at, updated_at) "
                           "VALUES(?,?,?,?,?,?,?,?)",
                           (outline_id, sort, title, summary, content, created_by, now, now))
        cid = cur.lastrowid
        conn.execute("UPDATE outline SET updated_at=? WHERE id=?", (now, outline_id))
        conn.commit()
        return cid
    finally:
        conn.close()


def get_chapter(chapter_id):
    conn = _connect()
    try:
        r = conn.execute("SELECT id, outline_id, sort, title, summary, content, created_by, created_at, updated_at "
                         "FROM outline_chapter WHERE id=?", (chapter_id,)).fetchone()
    finally:
        conn.close()
    return dict(r) if r else None


def update_chapter(chapter_id, **kw):
    fields = [k for k in kw if k in ("title", "summary", "content", "sort", "created_by")]
    if not fields:
        return False
    conn = _connect()
    try:
        r = conn.execute("SELECT outline_id FROM outline_chapter WHERE id=?", (chapter_id,)).fetchone()
        if r is None:
            return False
        now = _now()
        conn.execute("UPDATE outline_chapter SET " + ", ".join(f + "=?" for f in fields) + ", updated_at=? WHERE id=?",
                     [kw[f] for f in fields] + [now, chapter_id])
        conn.execute("UPDATE outline SET updated_at=? WHERE id=?", (now, r["outline_id"]))
        conn.commit()
        return True
    finally:
        conn.close()


def delete_chapter(chapter_id):
    conn = _connect()
    try:
        r = conn.execute("SELECT outline_id FROM outline_chapter WHERE id=?", (chapter_id,)).fetchone()
        conn.execute("DELETE FROM outline_chapter WHERE id=?", (chapter_id,))
        if r is not None:
            conn.execute("UPDATE outline SET updated_at=? WHERE id=?", (_now(), r["outline_id"]))
        conn.commit()
    finally:
        conn.close()


def outline_join_text(outline):
    """把大纲的章节按顺序拼成一段文本（给 AI 当上下文）"""
    parts = []
    if outline.get("title"):
        parts.append("# %s" % outline["title"])
    if outline.get("logline"):
        parts.append(outline["logline"])
    for i, c in enumerate(outline.get("chapters") or []):
        t = (c.get("title") or "第 %d 章" % (i + 1)).strip()
        body = (c.get("content") or "").strip()
        parts.append("## %s\n\n%s" % (t, body))
    if not outline.get("chapters") and (outline.get("content") or "").strip():
        parts.append(outline["content"].strip())
    return "\n\n".join(parts)


def join_role_text_for_idea(role_items, base_desc=""):
    """灵感建议用：把角色拼装文本合成一段上下文（复用 join_role_text）"""
    return join_role_text(role_items, base_desc)


if __name__ == "__main__":
    init_db()
    print("prompt db at", DB_PATH)
    print("categories", len(list_categories()), "tags", len(list_tags()))
    print("models", [m for m, _ in AI_MODELS])
