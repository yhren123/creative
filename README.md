# Creative · 肥鱼桌宠工作台 🐟

以**系统托盘**为主体的 Windows 桌面工具：托盘常驻，按需唤出 **Live2D / 分层立绘桌宠** 与 **工作台**。
工作台内置一套完整的 AI 创作辅助工具链：**提示词库、标签体系、角色组装、文本提取、创意管理、章节式大纲**；数据全部本地 SQLite 存储，AI 能力复用桌宠「设置 → AI」里的模型配置。

> Python + PySide6（Qt6），无边框圆角窗口，支持 **白色 / 黑色亚克力** 两套主题。

---

## 功能总览

### 桌宠（可选）
- **Live2D 模型**（`models/feiyu_live2d`，WebEngine 渲染，含鼠标视线跟随、表情动作）或 **Q版肥鱼分层立绘**（`sprites/style2`，眨眼/口型/歪头/视差）二选一，设置「外观」里切换
- **托盘为主体**：启动后按上次状态决定桌宠显隐（`config.json` 的 `pet_visible`）；单击托盘切换显示/隐藏并记住；**双击托盘直接打开工作台**
- 托盘右键菜单：显示/隐藏桌宠、和肥鱼说话、AI 思考记录、工作台…、翻译浮窗、打开 AI 工作区 / 资料库、设置…、退出
- 气泡通知、拖文件处理（发送 / 改文件 / 跑命令前确认）、AI 记忆与思考日志、开机自启、窗口置顶、鼠标穿透、启动动画
- 统一图标 `icon.ico`（托盘 / 任务栏 / 启动画面 / 工作台标题栏）

### 翻译浮窗
托盘右键「翻译浮窗」开关，中 / 英 / 日互译，走当前 AI 配置；右上角钉子控制是否置顶，默认不置顶。

### 工作台
无边框圆角窗口，左侧两级导航、右侧内容区；**普通窗口（不在置顶层，Windows 任务栏可见）**，关闭后可从任务栏或托盘重新打开；右上角有主题切换与关闭按钮。

| 分组 | 菜单 | 功能 |
|---|---|---|
| 提示词 | **标签管理** | 模型 tab（Anima / Krea2 / MiniMax H3）切换；分类树 + 标签列表/详情；标签增删改（名称、类别、备注）；按名称/备注/提示词搜索 |
| 提示词 | **提示词管理** | 选中标签 → 该标签下的提示词列表；行内增删改查（名称/文本/备注）；搜索过滤 |
| 提示词 | **提取文本** | 粘贴一段文字 → AI 提取其中的提示词词汇（中文短语，对齐你的标签，可自选或新建标签，并手动改文本/标签名）→ 逐条点「添加」保存进提示词库，有成功提示 |
| 提示词 | **组装角色** | 左侧按分类列出「标签 → 提示词胶囊」勾选拼装；右侧拼装清单（排序/删除/复制文本）与「保存角色」（弹窗录入名称/备注）；下方角色表与详情（参考图墙：添加/拖入/移除/全部移除/点击放大预览；保存的是提示词文本快照，与提示词库解耦） |
| 提示词 | **角色管理** | 左侧角色列表（搜索、封面缩略图、条数/图数），右侧角色详情与参考图管理；编辑跳回组装页、删除角色；「新建角色」回到组装页 |
| 提示词 | **提示词优化** | 左=输入与带入角色文本；右=AI 优化结果对比原文、复制、保存为拼装记录；「AI 模板设置」管理多套系统提示词模板并启用其一 |
| 创作 | **创意管理** | 左=灵感列表（一句话梗概/正文/标签/状态 未用·已用，筛选/搜索/增删改/标记）；右=AI 后续建议：可选填「大致方向」让 AI 朝该方向给建议（先预览不落库）；每条建议可「新建大纲」或「续写大纲」（选大纲/章节 + 方向 → 预览 → 新章节） |
| 创作 | **大纲管理** | 左=大纲列表（搜索/新建/删除）；右=大纲信息 + 整篇备注 + **章节列表**（每章标题/内容，可编辑/删除/新增章节）；「续写下一章」：选一章 + 可选方向 → AI 接着写下一章 → 预览确认后插入该章之后（不覆盖已有章节） |

### AI 能力
- 统一复用桌宠「设置 → AI」的 provider / model / API Key（默认 DeepSeek，`ai.py` 可扩展服务商）
- `prompt_ai.py` 封装：提示词润色优化、文本提取提示词（与标签对齐）、灵感后续建议（JSON 数组，带方向）、大纲/章节续写（带方向、以所选章节为基准生成下一章）
- 所有 AI 写入结果**先预览、人工确认后才落库**

### 数据存储
- 位置：`%APPDATA%\Ciallo~\data\prompt.db`（SQLite，WAL 模式；**首次启动自动建库建表并灌默认数据**，旧库自动迁移）
- 角色参考图：`%APPDATA%\Ciallo~\data\role_images\`
- 主要表：`prompt_category / prompt_tag / prompt_tag_prompt`（分类/标签/提示词）、`prompt_role / prompt_role_item / prompt_role_image`（角色/取值/参考图）、`idea`（灵感）、`outline / outline_chapter`（大纲/章节）、`prompt_ai_template`（AI 模板）、`prompt_record / prompt_version / prompt_assembly`（记录/版本/拼装）
- 桌宠配置：`%APPDATA%\Ciallo~\config.json`（模型选择、主题、AI 配置、窗口位置、`pet_visible` 等）

---

## 运行

**环境**：Windows 10/11，Python 3.11+（开发用 3.13）。

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pythonw.exe 桌宠.py
```

依赖见 `requirements.txt`：`PySide6>=6.5`、`PySide6-WebEngine>=6.12`（Live2D 可选，其余网络请求走标准库 `urllib`）。也可直接双击 `启动桌宠.bat`。

启动后只出现右下角托盘图标：单击切换桌宠显示/隐藏，右键菜单里可打开工作台、设置、翻译浮窗等。

**打包**：用 PyInstaller 运行 `桌宠.spec`（图标 `icon.ico`），产物在 `dist/`；`共享给同事.bat` 可把构建同步到 `dist-share/` 并局域网共享。

---

## 目录结构

```
桌宠.py              入口：托盘、桌宠窗口（Live2D/分层立绘）、气泡、设置、聊天/文件/命令对话框、
                     启动时初始化提示词库、主题与图标
workbench.py         工作台：主窗口 FunctionWindow + 页面（标签管理/提示词管理/提取文本/组装角色/
                     角色管理/提示词优化/创意管理/大纲管理）+ 弹窗与自绘控件
prompt_store.py      提示词库数据层（SQLite schema、迁移、种子数据、CRUD、章节 API）
prompt_ai.py         AI 能力封装：优化、文本提取、灵感建议、章节续写（JSON 解析容错）
theme.py             白色/黑色亚克力主题 token 与 QSS
translate_dialog.py  翻译浮窗
pet_model/           模型层：registry / layered（分层立绘）/ live2d（模型包解析）
models/              模型包（feiyu_live2d）
sprites/             分层立绘素材（style2 = Q版肥鱼、layers 表情层）与图标
live2d_view.py       Live2D WebEngine 视图（可选）
live2dlayer_project/ Live2D 分层原料（PSD/PNG/深度图，非模型文件）
layered_pet.py       旧分层渲染兼容
thinker.py / think_log.py / memory.py / actions.py / tasks.py / reminder.py / send.py /
splash.py / paths.py / ai.py / preprocess.py
                     桌宠原有模块：AI 思考器、调用日志、记忆、动作执行、任务、提醒、发送、
                     启动动画、路径、AI 请求、分层素材预处理
icon.ico / icon-app.png / icon-src.png / sprites/icon.png   统一图标
UI设计需求_提示词管理.md / 项目整理_需求与现状.md / AI思考器方案.md / 提醒助手API.md   设计与需求文档
```

---

## 开发备注

- **主题**：所有页面从 `theme.current()` 取 token，白色/黑色亚克力即时切换；弹窗统一走 `_CenteredDialog`（显示后自动居中到工作台/屏幕、可拖动、带描边与投影）。
- **线程**：AI 调用在后台线程执行，经 `Signal` 回主线程更新 UI，避免卡界面。
- **约定**：`.gitignore` 已排除 `.venv/ build/ dist/ dist-share/`、`*.db`、`config.json`、`.workbuddy/` 等运行期与个人数据；`*.bat` 强制 CRLF（见 `.gitattributes`）。
- 旧版 README 存档在本地 `build/README.old.md`（不随仓库提交）。
