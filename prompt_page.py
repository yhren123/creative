# -*- coding: utf-8 -*-
"""提示词管理页（设置窗口里的「提示词」页签）。

左右两栏：
  左：分类树（无限级）+ 标签列表（可搜索），操作按钮都在顶部
  右：选中标签的编辑区（中/英/日名、正向/负向 Prompt、权重、备注、启用、收藏）+ 变体选项
  下：最终 Prompt（标签组合生成 -> 可编辑 -> 保存成记录 + 版本历史）；标签与最终 Prompt 分离

数据和版本都在 prompt_store.py（SQLite），这里只管界面。
"""
from __future__ import annotations

import prompt_store as ps

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QWidget, QVBoxLayout, QHBoxLayout, QFrame, QLabel,
                               QPushButton, QLineEdit, QPlainTextEdit, QListWidget,
                               QComboBox, QMessageBox, QSplitter, QAbstractItemView,
                               QDoubleSpinBox, QCheckBox, QTreeWidget, QTreeWidgetItem,
                               QDialog, QDialogButtonBox, QGridLayout)


class _Dlg(QDialog):
    """简单的表单对话框：若干「标签 + 输入框」行 + 确定/取消"""

    def __init__(self, parent, title, fields, values=None, ok_text="确定"):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(True)
        self._edits = {}
        lay = QVBoxLayout(self)
        grid = QGridLayout()
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(6)
        values = values or {}
        for i, (key, label, ph) in enumerate(fields):
            lb = QLabel(label)
            ed = QLineEdit(values.get(key, ""))
            ed.setPlaceholderText(ph)
            grid.addWidget(lb, i, 0)
            grid.addWidget(ed, i, 1)
            self._edits[key] = ed
        lay.addLayout(grid)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        box.button(QDialogButtonBox.StandardButton.Ok).setText(ok_text)
        box.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay.addWidget(box)
        self.resize(360, self.sizeHint().height())

    def values(self):
        return {k: e.text().strip() for k, e in self._edits.items()}


class PromptPage(QWidget):
    """提示词管理页：分类树 + 标签 + 最终 Prompt"""

    def __init__(self, host):
        super().__init__()
        self.host = host                 # SettingsDialog（用来切分页宽度 / 刷新布局）
        self._lang = "zh"
        self._tags = []                  # 当前分类下的标签
        self._sel_tag = None             # 正在编辑的 tag id
        ps.init_db()
        self._build()
        self.reload_all()

    # ------------------------------------------------------------
    # 构建
    # ------------------------------------------------------------
    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(16, 8, 16, 6)
        outer.setSpacing(8)

        # ---- 顶栏：搜索 + 主要操作 ----
        top = QHBoxLayout()
        top.setSpacing(8)
        self.ed_search = QLineEdit()
        self.ed_search.setPlaceholderText("搜索标签（名称 / 提示词）…")
        self.ed_search.setClearButtonEnabled(True)
        self.ed_search.textChanged.connect(self._on_search)
        top.addWidget(self.ed_search, 1)
        self.btn_new_tag = self._btn("＋ 标签", self._add_tag)
        self.btn_new_cat = self._btn("＋ 分类", self._add_cat)
        top.addWidget(self.btn_new_tag)
        top.addWidget(self.btn_new_cat)
        outer.addLayout(top)

        # ---- 主体：左分类树 + 右编辑区（上下） ----
        self.split_left = QWidget()
        ll = QVBoxLayout(self.split_left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(4)
        cap = QLabel("标签分类")
        cap.setObjectName("section")
        ll.addWidget(cap)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(12)
        self.tree.setMinimumWidth(180)
        self.tree.itemSelectionChanged.connect(self._on_cat_pick)
        ll.addWidget(self.tree, 1)
        row = QHBoxLayout()
        row.setSpacing(4)
        row.addWidget(self._btn("改", self._rename_cat))
        row.addWidget(self._btn("删", self._del_cat))
        row.addStretch(1)
        ll.addLayout(row)

        self.split_right = QWidget()
        rl = QVBoxLayout(self.split_right)
        rl.setContentsMargins(10, 0, 0, 0)
        rl.setSpacing(4)

        # 标签列表
        self.lbl_tags = QLabel("标签")
        self.lbl_tags.setObjectName("section")
        rl.addWidget(self.lbl_tags)
        self.lst_tags = QListWidget()
        self.lst_tags.setMinimumHeight(120)
        self.lst_tags.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.lst_tags.currentRowChanged.connect(self._on_tag_pick)
        rl.addWidget(self.lst_tags, 1)

        row = QHBoxLayout()
        row.setSpacing(6)
        self.btn_tag_del = self._btn("删除", self._del_tag)
        row.addWidget(self.btn_tag_del)
        row.addStretch(1)
        rl.addLayout(row)

        sp = QSplitter(Qt.Orientation.Horizontal)
        sp.addWidget(self.split_left)
        sp.addWidget(self.split_right)
        sp.setStretchFactor(0, 0)
        sp.setStretchFactor(1, 1)
        sp.setSizes([200, 560])
        sp.setChildrenCollapsible(False)
        outer.addWidget(sp, 1)


        # 编辑区（选中标签后显示）
        self.ed_box = QFrame()
        self.ed_box.setObjectName("card")
        self.ed_box.setVisible(False)
        el = QVBoxLayout(self.ed_box)
        el.setContentsMargins(10, 8, 10, 8)
        el.setSpacing(4)
        grid = QGridLayout()
        grid.setHorizontalSpacing(8)
        grid.setVerticalSpacing(4)
        self.ed_name = QLineEdit(); self.ed_name.setPlaceholderText("名称")
        self.ed_cn = QLineEdit(); self.ed_cn.setPlaceholderText("中文（如 银发）")
        self.ed_en = QLineEdit(); self.ed_en.setPlaceholderText("英文（如 silver hair）")
        grid.addWidget(self._cap("名称"), 0, 0); grid.addWidget(self.ed_name, 0, 1)
        grid.addWidget(self._cap("中文"), 0, 2); grid.addWidget(self.ed_cn, 0, 3)
        grid.addWidget(self._cap("英文"), 0, 4); grid.addWidget(self.ed_en, 0, 5)
        self.ed_note = QLineEdit(); self.ed_note.setPlaceholderText("备注")
        grid.addWidget(self._cap("备注"), 1, 0); grid.addWidget(self.ed_note, 1, 1, 1, 5)
        el.addLayout(grid)
        row2 = QHBoxLayout()
        row2.setSpacing(6)
        row2.addWidget(QLabel("模型"))
        self.cb_model_tag = QComboBox()
        for mid, mlabel in ps.AI_MODELS:
            self.cb_model_tag.addItem(mlabel, mid)
        row2.addWidget(self.cb_model_tag)
        row2.addStretch(1)
        self.btn_tag_save = self._btn("保存标签", self._save_tag)
        row2.addWidget(self.btn_tag_save)
        el.addLayout(row2)

        # ---- 底部：最终 Prompt + 记录 ----
        final = QFrame()
        final.setObjectName("card")
        fl = QVBoxLayout(final)
        fl.setContentsMargins(10, 8, 10, 8)
        fl.setSpacing(4)
        hr = QHBoxLayout()
        hr.setSpacing(6)
        cap = QLabel("最终 Prompt（独立于标签，可自由改）")
        cap.setObjectName("section")
        hr.addWidget(cap)
        hr.addStretch(1)
        hr.addWidget(QLabel("语言"))
        self.cb_lang = QComboBox()
        self.cb_lang.addItem("中文", "zh")
        self.cb_lang.addItem("English", "en")
        self.cb_lang.addItem("日本語", "ja")
        self.cb_lang.currentIndexChanged.connect(self._on_lang)
        hr.addWidget(self.cb_lang)
        self.btn_compose = self._btn("用选中标签生成", self._compose)
        hr.addWidget(self.btn_compose)
        self.btn_save_rec = self._btn("保存为记录", self._save_record)
        hr.addWidget(self.btn_save_rec)
        fl.addLayout(hr)

        self.ed_positive = QPlainTextEdit()
        self.ed_positive.setPlaceholderText("正向 Prompt…")
        self.ed_positive.setFixedHeight(64)
        fl.addWidget(self.ed_positive)
        self.ed_negative = QPlainTextEdit()
        self.ed_negative.setPlaceholderText("负向 Prompt…")
        self.ed_negative.setFixedHeight(40)
        fl.addWidget(self.ed_negative)

        rr = QHBoxLayout()
        rr.setSpacing(6)
        self.ed_title = QLineEdit()
        self.ed_title.setPlaceholderText("记录标题（保存时用）")
        rr.addWidget(self.ed_title, 1)
        self.cb_record = QComboBox()
        self.cb_record.setMinimumWidth(180)
        self.cb_record.currentIndexChanged.connect(self._on_record_pick)
        rr.addWidget(self.cb_record)
        self.btn_rec_del = self._btn("删记录", self._del_record)
        rr.addWidget(self.btn_rec_del)
        self.btn_rec_ver = self._btn("历史版本", self._show_versions)
        rr.addWidget(self.btn_rec_ver)
        fl.addLayout(rr)
        outer.addWidget(final)


    def _btn(self, text, slot=None, checkable=False):
        b = QPushButton(text)
        b.setObjectName("ghost")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setCheckable(checkable)
        if slot:
            b.clicked.connect(slot)
        return b

    def _cap(self, text):
        lb = QLabel(text)
        lb.setObjectName("rowTitle")
        return lb

    # ------------------------------------------------------------
    # 加载
    # ------------------------------------------------------------
    def reload_all(self):
        self._reload_tree()
        self._reload_tags()
        self._reload_records()

    def _reload_tree(self):
        cats = ps.list_categories()
        by_parent = {}
        for c in cats:
            by_parent.setdefault(c["parent_id"], []).append(c)
        self.tree.clear()
        self._tree_items = {}

        def add(parent_item, parent_id):
            for c in by_parent.get(parent_id, []):
                it = QTreeWidgetItem([c["name"]])
                it.setData(0, Qt.ItemDataRole.UserRole, c["id"])
                if parent_item is None:
                    self.tree.addTopLevelItem(it)
                else:
                    parent_item.addChild(it)
                self._tree_items[c["id"]] = it
                add(it, c["id"])

        add(None, None)
        self.tree.expandToDepth(0)

    def _current_cat(self):
        it = self.tree.currentItem()
        return it.data(0, Qt.ItemDataRole.UserRole) if it is not None else None

    def _reload_tags(self):
        cat = self._current_cat()
        kw = self.ed_search.text().strip()
        tags = ps.list_tags(category_id=cat, search=kw)
        self._tags = tags
        self.lst_tags.blockSignals(True)
        self.lst_tags.clear()
        for t in tags:
            self.lst_tags.addItem("%s · %s" % (t["name"], t["name_en"] or t["name_cn"] or "—"))
        self.lst_tags.clearSelection()
        self.lst_tags.blockSignals(False)
        self._lbl_update()
        if self._sel_tag is not None and not any(t["id"] == self._sel_tag for t in tags):
            self._sel_tag = None
            self.ed_box.setVisible(False)

    def _lbl_update(self):
        cap = self._current_cat()
        name = "全部标签" if cap is None else self.tree.currentItem().text(0)
        self.lbl_tags.setText("标签 · %s（%d）" % (name, len(self._tags)))

    # ------------------------------------------------------------
    # 分类
    # ------------------------------------------------------------
    def _on_cat_pick(self):
        self._reload_tags()

    def _add_cat(self):
        v = _Dlg(self, "新建分类", [("name", "名称", "如：人物")], ok_text="创建")
        if v.exec() != QDialog.DialogCode.Accepted:
            return
        name = v.values()["name"]
        if not name:
            return
        ps.add_category(name, self._current_cat())
        self._reload_tree()

    def _rename_cat(self):
        cid = self._current_cat()
        if cid is None:
            return
        cur = self.tree.currentItem().text(0)
        v = _Dlg(self, "重命名分类", [("name", "名称", "分类名")], {"name": cur})
        if v.exec() != QDialog.DialogCode.Accepted:
            return
        if v.values()["name"]:
            ps.rename_category(cid, v.values()["name"])
            self._reload_tree()

    def _del_cat(self):
        cid = self._current_cat()
        if cid is None:
            return
        r = QMessageBox.question(self, "删除分类",
                                 "删除「%s」？子分类一起删，标签本身保留（变为未分类）。" % self.tree.currentItem().text(0))
        if r != QMessageBox.StandardButton.Yes:
            return
        ps.delete_category(cid)
        self._reload_tree()
        self._reload_tags()

    # ------------------------------------------------------------
    # 标签
    # ------------------------------------------------------------
    def _add_tag(self):
        cat = self._current_cat()
        v = _Dlg(self, "新建标签", [("name", "名称", "如：银发"),
                                     ("name_cn", "中文", "如：银发"),
                                     ("name_en", "英文", "如：silver hair"),
                                     ("note", "备注", "")],
                 ok_text="创建")
        if v.exec() != QDialog.DialogCode.Accepted:
            return
        val = v.values()
        if not val["name"]:
            return
        tid = ps.add_tag(cat, val["name"], name_cn=val["name_cn"], name_en=val["name_en"],
                         note=val["note"])
        self._reload_tags()
        for i, t in enumerate(self._tags):
            if t["id"] == tid:
                self.lst_tags.setCurrentRow(i)
                break

    def _on_tag_pick(self, row):
        if row < 0 or row >= len(self._tags):
            self.ed_box.setVisible(False)
            self._sel_tag = None
            return
        t = ps.get_tag(self._tags[row]["id"])
        if t is None:
            return
        self._sel_tag = t["id"]
        self.ed_box.setVisible(True)
        self.ed_name.setText(t["name"])
        self.ed_cn.setText(t["name_cn"])
        self.ed_en.setText(t["name_en"])
        self.ed_note.setText(t["note"])
        idx = self.cb_model_tag.findData(t.get("ai_model") or ps.DEFAULT_AI_MODEL)
        self.cb_model_tag.setCurrentIndex(idx if idx >= 0 else 0)

    def _save_tag(self):
        if self._sel_tag is None:
            return
        ps.update_tag(self._sel_tag,
                      name=self.ed_name.text().strip() or "未命名",
                      name_cn=self.ed_cn.text().strip(),
                      name_en=self.ed_en.text().strip(),
                      note=self.ed_note.text().strip(),
                      ai_model=self.cb_model_tag.currentData() or ps.DEFAULT_AI_MODEL)
        self._reload_tags()
        self._toast("标签已保存")

    def _del_tag(self):
        if self._sel_tag is None:
            return
        r = QMessageBox.question(self, "删除标签", "删除这个标签？不可恢复。")
        if r != QMessageBox.StandardButton.Yes:
            return
        ps.delete_tag(self._sel_tag)
        self._sel_tag = None
        self.ed_box.setVisible(False)
        self._reload_tags()

    def _on_search(self):
        self._reload_tags()

    # ------------------------------------------------------------
    # 最终 Prompt / 记录
    # ------------------------------------------------------------
    def _on_lang(self):
        self._lang = self.cb_lang.currentData()

    def _compose(self):
        ids = [self._tags[i]["id"] for i in range(len(self._tags))
               if self.lst_tags.item(i) and self.lst_tags.item(i).isSelected()]
        if not ids and self._sel_tag is not None:
            ids = [self._sel_tag]
        if not ids:
            # 列表多选：取所有选中项
            ids = [self._tags[i]["id"] for i in range(self.lst_tags.count())
                   if self.lst_tags.item(i).isSelected()]
        if not ids:
            self._toast("先在标签列表里选中一个或多个标签（Ctrl/Shift 多选）")
            return
        pos = ps.compose_prompt(ids, self._lang)
        self.ed_positive.setPlainText(pos)
        self._toast("已按 %d 个标签生成" % len(ids))

    def _reload_records(self, keep_id=None):
        self.cb_record.blockSignals(True)
        self.cb_record.clear()
        self.cb_record.addItem("（新建记录）", None)
        for r in ps.list_records():
            mark = "★ " if r["favorite"] else ""
            self.cb_record.addItem("%s%s" % (mark, r["title"]), r["id"])
        if keep_id is not None:
            idx = self.cb_record.findData(keep_id)
            if idx >= 0:
                self.cb_record.setCurrentIndex(idx)
        self.cb_record.blockSignals(False)

    def _on_record_pick(self):
        rid = self.cb_record.currentData()
        if rid is None:
            return
        r = ps.get_record(rid)
        if r is None:
            return
        self.ed_title.setText(r["title"])
        self.ed_positive.setPlainText(r["positive"])
        self.ed_negative.setPlainText(r["negative"])

    def _save_record(self):
        rid = self.cb_record.currentData()
        title = self.ed_title.text().strip() or "未命名提示词"
        pos = self.ed_positive.toPlainText().strip()
        neg = self.ed_negative.toPlainText().strip()
        if rid is None:
            rid = ps.create_record(title, pos, neg)
            self._reload_records(keep_id=rid)
            self._toast("已保存为新记录")
        else:
            ps.save_record(rid, title=title, positive=pos, negative=neg)
            self._reload_records(keep_id=rid)
            self._toast("已保存并留一版历史")

    def _del_record(self):
        rid = self.cb_record.currentData()
        if rid is None:
            return
        if QMessageBox.question(self, "删除记录", "删除这条提示词记录？") != QMessageBox.StandardButton.Yes:
            return
        ps.delete_record(rid)
        self._reload_records()
        self.ed_title.clear()
        self.ed_positive.clear()
        self.ed_negative.clear()

    def _show_versions(self):
        rid = self.cb_record.currentData()
        if rid is None:
            self._toast("先选中一条记录")
            return
        d = _VersionDlg(self, rid)
        d.exec()
        self._on_record_pick()

    def _toast(self, msg):
        if hasattr(self.host, "_prompt_toast"):
            self.host._prompt_toast(msg)


class _VariantDlg(QDialog):
    """标签的变体选项（不同语言 / 风格的写法）"""

    def __init__(self, parent, tag_id):
        super().__init__(parent)
        self.tag_id = tag_id
        self.setWindowTitle("变体选项")
        self.setModal(True)
        self.resize(420, 320)
        lay = QVBoxLayout(self)
        self.lst = QListWidget()
        lay.addWidget(self.lst, 1)
        row = QHBoxLayout()
        row.addWidget(self._btn("新增", self._add))
        row.addWidget(self._btn("删除选中", self._del))
        row.addStretch(1)
        lay.addLayout(row)
        self._reload()

    def _btn(self, text, slot):
        b = QPushButton(text)
        b.setObjectName("ghost")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(slot)
        return b

    def _reload(self):
        self._sel = ps.list_tag_sels(self.tag_id)
        self.lst.clear()
        for s in self._sel:
            self.lst.addItem("%s | %s" % (s["name"], s["prompt"]))

    def _add(self):
        v = _Dlg(self, "新增变体", [("name", "名称", "如：英文版 / 厚涂"),
                                     ("prompt", "提示词", "prompt")], ok_text="添加")
        if v.exec() != QDialog.DialogCode.Accepted:
            return
        val = v.values()
        if not val["name"]:
            return
        ps.add_tag_sel(self.tag_id, val["name"], val["prompt"])
        self._reload()

    def _del(self):
        i = self.lst.currentRow()
        if i < 0 or i >= len(self._sel):
            return
        ps.delete_tag_sel(self._sel[i]["id"])
        self._reload()


class _VersionDlg(QDialog):
    """历史版本：左边列表，右边预览，可恢复"""

    def __init__(self, parent, record_id):
        super().__init__(parent)
        self.record_id = record_id
        self.setWindowTitle("历史版本")
        self.setModal(True)
        self.resize(560, 380)
        lay = QVBoxLayout(self)
        split = QHBoxLayout()
        self.lst = QListWidget()
        self.lst.setFixedWidth(150)
        self.lst.currentRowChanged.connect(self._on_pick)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        split.addWidget(self.lst)
        split.addWidget(self.view, 1)
        lay.addLayout(split, 1)
        row = QHBoxLayout()
        self.btn_restore = QPushButton("恢复此版本")
        self.btn_restore.setObjectName("primary")
        self.btn_restore.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_restore.clicked.connect(self._restore)
        row.addStretch(1)
        row.addWidget(self.btn_restore)
        lay.addLayout(row)
        self._vers = ps.list_versions(record_id)
        for v in self._vers:
            self.lst.addItem(v["created_at"])
        if self._vers:
            self.lst.setCurrentRow(0)

    def _on_pick(self, row):
        if row < 0 or row >= len(self._vers):
            self.view.clear()
            return
        v = self._vers[row]
        text = "正向：\n%s\n\n负向：\n%s\n\n备注：\n%s" % (v["positive"], v["negative"], v["note"])
        self.view.setPlainText(text)

    def _restore(self):
        i = self.lst.currentRow()
        if i < 0 or i >= len(self._vers):
            return
        ps.restore_version(self._vers[i]["id"])
        self.accept()
