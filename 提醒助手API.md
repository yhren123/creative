# 提醒助手 · 调用文档

给同局域网内开着「提醒助手」的桌宠发**消息 / 文件 / 任务**。有两种用法：

- **直接用命令行**（`send.py`，最省事）
- **HTTP 接口**（用你写的程序、脚本、自动化流程去调）

---

## 一、前置条件

| 条件 | 说明 |
|------|------|
| 同一局域网 | 两台机器在同一个网段，能互相 ping 通 |
| 对方已开启 | 托盘「设置…」→「拓展」→ 打开「提醒助手」，开关变蓝即正在监听 |
| 防火墙放行 | 对方第一次开启时 Windows 会弹防火墙提示，必须选「允许」 |
| 想收任务 | 同页打开「桌宠旁边显示任务图标」，角色右肩会出现任务图标。不开也能收到任务，只是没有入口看列表 |

对方开启后，「拓展」页会显示自己的接收地址，形如 `192.168.10.40:8765`。**这就是你调用时要用到的地址**，端口默认 `8765`。

> **只想先看看效果？** 直接跑图形测试台，不用敲命令：
>
> ```bash
> python 测试推送.py
> ```
>
> 界面上填目标地址、我的名字、消息内容，可选附件，点「发送消息 / 发送文件」即可；还有「探测在线」和「连发 3 条」用来验证通知排队。

---

## 二、方式一：命令行 `send.py`

只需要 Python（3.8+），不用装 PySide6，也不用装桌宠，单个文件拷到任何机器都能跑。

### 语法

```bash
python send.py --to <IP[:端口]> [消息内容] [--file 文件路径] [--task 任务内容] [--from 发送者名字] [--ping]
```

| 参数 | 必填 | 说明 |
|------|------|------|
| `--to` | 是 | 对方 IP，可带端口：`192.168.1.5` 或 `192.168.1.5:8765` |
| 消息内容 | 否 | 位置参数，直接写在最后；`--file` 时作为文件的说明文字 |
| `--file` | 否 | 要发送的文件路径，上限 50MB |
| `--task` | 否 | 顺带派一个任务，会进对方的**任务列表**；搭在消息或文件上一起发，不带消息/文件时就是纯派任务 |
| `--from` | 否 | 发送者名字，决定对方气泡里显示「谁发来的」；不填则读同目录 `config.json` 里设置面板填的「我的名字」，都没有就用计算机名 |
| `--ping` | 否 | 只探测对方是否在线，不发内容 |

### 示例

```bash
# 1. 先确认对方在线
python send.py --to 192.168.1.5 --ping
# 在线：小王的电脑（192.168.1.5）

# 2. 发一条消息
python send.py --to 192.168.1.5 "开会了，快点过来"
# 已发送到 192.168.1.5：消息“开会了，快点过来”

# 3. 只发文件
python send.py --to 192.168.1.5 --file 季度报表.xlsx
# 已发送到 192.168.1.5：文件 季度报表.xlsx（128KB）

# 4. 文件 + 说明
python send.py --to 192.168.1.5 --file 季度报表.xlsx "看下这个"

# 5. 指定发送者名字
python send.py --to 192.168.1.5 --from "财务小张" "报销单签一下"

# 6. 发文件的同时派个任务（对方通知里会多一块「任务」，并进任务列表）
python send.py --to 192.168.1.5 --file 季度报表.xlsx --task "核对第三页数据，明天下班前给我" "看下这个"

# 7. 只派任务，不带消息和文件
python send.py --to 192.168.1.5 --task "明天上午把汇总发我"
# 已把任务发给 192.168.1.5：明天上午把汇总发我
```

文件 + 说明会拆成两条请求：先传文件，再发消息，对方会先后弹出两张通知卡，点完「确认」看下一条，不会互相顶掉。
带 `--task` 时任务只会挂在其中一条上（有文件就挂文件），不会重复生成两个任务。

### 退出码

| 码 | 含义 |
|----|------|
| 0 | 成功 |
| 1 | 发送失败（连不上 / 对方拒收） |

失败时会直接打印原因，例如：

```
发送失败：[WinError 10061] 由于目标计算机积极拒绝，无法连接。
```

---

## 三、方式二：HTTP 接口

服务端是一个极简 HTTP 服务，端口默认 `8765`，`protocol_version = HTTP/1.1`。

### 通用约定

- **无需鉴权**，同一局域网内知道 IP + 端口即可发送
- 请求体统一 UTF-8
- 响应一律是 JSON
- 单个请求体上限 **50MB**，超出直接 413
- 文本长度上限：消息正文 **500 字**、任务 **200 字**，超出截断（不报错）
- 中文（发送者名、文件名）出现在 **HTTP 头里时必须 UTF-8 百分号编码**，否则可能乱码或请求失败

### 接口一览

| 方法 | 路径 | 用途 |
|------|------|------|
| GET | `/api/ping` | 探测是否在线 |
| POST | `/api/message` | 发一条文字消息 |
| POST | `/api/file` | 发一个文件（原始字节） |
| POST | `/api/task` | 只派一个任务（不带消息/文件） |

---

### 1. 探测在线 `GET /api/ping`

```http
GET /api/ping HTTP/1.1
```

响应 `200`：

```json
{"app": "dafeiyu-pet", "name": "文档测试机"}
```

`name` 是对方的设备名（取自系统计算机名，或 `config.json` 里的 `device_name`）。

---

### 2. 发消息 `POST /api/message`

**请求头**

| 头 | 必填 | 说明 |
|----|------|------|
| `Content-Type` | 是 | `application/json; charset=utf-8` |
| `X-From` | 否 | 发送者名字，**需百分号编码**；请求体里没写 `from` 时用它，都没有则显示「局域网好友」 |

**请求体**

```json
{"from": "小王的电脑", "text": "开会了，快点过来"}
```

| 字段 | 必填 | 说明 |
|------|------|------|
| `text` | 是 | 消息正文，服务端最多保留 **500 字**，超出截断 |
| `from` | 否 | 发送者名字，优先级高于 `X-From` |
| `task` | 否 | 顺带派的任务，最多 **200 字**；会进对方任务列表 |

**响应**

```json
{"ok": true}
```

---

### 3. 发文件 `POST /api/file`

**请求头**

| 头 | 必填 | 说明 |
|----|------|------|
| `Content-Type` | 是 | `application/octet-stream` |
| `X-Filename` | 是 | 文件名，**需百分号编码**（`报表.xlsx` → `%E6%8A%A5%E8%A1%A8.xlsx`） |
| `X-From` | 否 | 发送者名字，同样需百分号编码 |
| `X-Task` | 否 | 顺带派的任务，**需百分号编码**，最多 200 字 |

**请求体**：文件的原始二进制字节，不做任何包装。

**响应**

```json
{"ok": true, "saved": "报表.xlsx"}
```

`saved` 是实际落盘的文件名 —— 如果对方 `received/` 里已有同名文件，会自动变成 `报表 (1).xlsx`、`报表 (2).xlsx`。

服务端会过滤文件名里的路径符号和 `<>:"|?*`，只保留文件名本身，不会写到接收目录之外。

---

### 4. 派任务 `POST /api/task`

只派任务，不带消息正文和文件（要连文件一起就用在 `/api/file` 的 `X-Task` 头）。

**请求头**

| 头 | 必填 | 说明 |
|----|------|------|
| `Content-Type` | 是 | `application/json; charset=utf-8` |
| `X-From` | 否 | 发送者名字，需百分号编码 |

**请求体**

```json
{"from": "小王的电脑", "text": "明天上午把汇总发我"}
```

| 字段 | 必填 | 说明 |
|------|------|------|
| `text` | 是 | 任务内容，最多 **200 字** |
| `from` | 否 | 发送者名字，优先级高于 `X-From` |

**响应**

```json
{"ok": true}
```

---

### 状态码

| 码 | 场景 | 响应体 |
|----|------|--------|
| 200 | 成功 | `{"ok": true}` |
| 400 | 请求体为空 / JSON 解析失败 / `text` 为空 | `{"ok": false, "error": "..."}` |
| 404 | 路径不存在 | `{"ok": false, "error": "not found"}` |
| 413 | 请求体超过 50MB | `{"ok": false, "error": "too large"}` |

---

## 四、各语言调用示例

以下示例均已实际跑通（服务端为 `reminder.py`）。

### Python（requests）

```python
import requests
from urllib.parse import quote

BASE = "http://192.168.1.5:8765"
# 关键：绕开系统代理，否则开着 Clash 之类时请求会被代理劫走
s = requests.Session()
s.trust_env = False

# 在线探测
print(s.get(f"{BASE}/api/ping", timeout=5).json())

# 发消息
s.post(f"{BASE}/api/message", json={"from": "财务小张", "text": "开会了"}, timeout=5)

# 发消息 + 顺带派任务
s.post(f"{BASE}/api/message",
       json={"from": "财务小张", "text": "报表发你了", "task": "核对第三页数据"}, timeout=5)

# 发文件
with open(r"D:\报表.xlsx", "rb") as f:
    s.post(f"{BASE}/api/file", data=f.read(), timeout=30,
           headers={"Content-Type": "application/octet-stream",
                    "X-Filename": quote("报表.xlsx"),
                    "X-From": quote("财务小张")})

# 发文件 + 派任务：任务放在 X-Task 头里，同样要百分号编码
with open(r"D:\报表.xlsx", "rb") as f:
    s.post(f"{BASE}/api/file", data=f.read(), timeout=30,
           headers={"Content-Type": "application/octet-stream",
                    "X-Filename": quote("报表.xlsx"),
                    "X-From": quote("财务小张"),
                    "X-Task": quote("核对第三页数据，明天下班前给我")})

# 只派任务，不带消息和文件
s.post(f"{BASE}/api/task",
       json={"from": "财务小张", "text": "明天上午把汇总发我"}, timeout=5)
```

### Python（标准库，零依赖）

```python
import json, urllib.request
from urllib.parse import quote

opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # 不走代理
body = json.dumps({"from": "财务小张", "text": "开会了"}, ensure_ascii=False).encode()
req = urllib.request.Request("http://192.168.1.5:8765/api/message", data=body,
                             headers={"Content-Type": "application/json; charset=utf-8"})
print(opener.open(req, timeout=5).read().decode())
```

### PowerShell

```powershell
$body = [Text.Encoding]::UTF8.GetBytes('{"from":"财务小张","text":"开会了"}')
Invoke-RestMethod -Uri "http://192.168.1.5:8765/api/message" -Method Post `
  -Body $body -ContentType "application/json; charset=utf-8"
```

> 直接用字符串赋给 `-Body` 在中文环境下会乱码，务必先转成 UTF-8 字节。

### curl

```bash
curl -X POST http://192.168.1.5:8765/api/message \
  -H "Content-Type: application/json; charset=utf-8" \
  --noproxy '*' \
  -d '{"from":"财务小张","text":"开会了"}'
```

发文件：

```bash
curl -X POST http://192.168.1.5:8765/api/file \
  -H "Content-Type: application/octet-stream" \
  -H "X-Filename: %E6%8A%A5%E8%A1%A8.xlsx" \
  -H "X-From: %E8%B4%A2%E5%8A%A1%E5%B0%8F%E5%BC%A0" \
  --noproxy '*' \
  --data-binary @报表.xlsx
```

只派任务：

```bash
curl -X POST http://192.168.1.5:8765/api/task \
  -H "Content-Type: application/json; charset=utf-8" \
  --noproxy '*' \
  -d '{"from":"财务小张","text":"明天上午把汇总发我"}'
```

### Node.js（fetch，18+）

```javascript
import fs from "node:fs/promises";

const BASE = "http://192.168.1.5:8765";

await fetch(`${BASE}/api/message`, {
  method: "POST",
  headers: { "Content-Type": "application/json; charset=utf-8" },
  body: JSON.stringify({ from: "财务小张", text: "开会了", task: "核对第三页数据" }),
});

const data = await fs.readFile("D:/报表.xlsx");
await fetch(`${BASE}/api/file`, {
  method: "POST",
  headers: {
    "Content-Type": "application/octet-stream",
    "X-Filename": encodeURIComponent("报表.xlsx"),
  },
  body: data,
});
```

> **浏览器里直接 `fetch` 会被 CORS 拦**（服务端没有开跨域头）。需要走浏览器的话，用一个自己的后端转发，或者告诉我，我给服务端加 CORS。

---

## 五、对方会看到什么

收到消息 / 文件 / 任务后，桌宠会蹦一下、停止走动，并在左上方浮出一张**通知卡片**：

- 抬头：蓝色「新通知」徽标 + `来自：<你的名字>` + 当前时间
- 正文：消息内容，或「主人，收到一份新发来的文件…」
- 附件（仅文件）：扩展名徽标 + 文件名 + 大小 + 「打开文件夹」按钮 —— 点了会在资源管理器里**直接选中这个文件**
- 右下角「确认」按钮：**卡片不会自动消失**，点掉它才会收起（多条同时到达时排队逐条显示）
- 任务（如果带了）：正文下面多一块浅蓝「任务」卡片，写着对方派了什么

文件保存在用户数据目录 `%APPDATA%\Ciallo~\received\`（设置里「收到的文件 → 打开」可以直接跳过去）。

**任务会同时记进任务列表**：桌宠右肩的任务图标角标 +1，点图标打开列表，点「完成」就划掉。
列表只是记录，没有状态流转；数据存在 `%APPDATA%\Ciallo~\tasks.json`，重启还在。

---

## 六、相关配置（`config.json`）

```json
{
  "reminder_port": 8765,
  "device_name": "",
  "extensions": { "reminder": true, "task_icon": true }
}
```

| 字段 | 说明 |
|------|------|
| `reminder_port` | 监听端口，默认 8765。改完需要重启桌宠（或关掉再开一次提醒助手） |
| `device_name` | **我的名字**，在设置「拓展」页里填。`send.py` 不带 `--from` 时默认用它；别人 `--ping` 你时看到的也是这个名字。留空则用系统计算机名 |
| `extensions.reminder` | 是否开机自动开启提醒助手 |
| `extensions.task_icon` | 是否在桌宠旁边显示任务图标（对应设置里的开关） |
| `tasks.json` | 收到的任务记录，和 `config.json` 同目录。删掉等于清空列表 |

> 改端口后记得同步告诉发送方，`send.py` 支持 `--to IP:端口`。

---

## 七、排错

| 现象 | 原因 / 处理 |
|------|-------------|
| `[WinError 10061] 目标计算机积极拒绝` | 对方没开提醒助手，或端口不对，或防火墙拦了 |
| 请求超时 | IP 不通（不在同一局域网 / 输了外网 IP）、对方机器休眠 |
| 返回 502 或莫名其妙的网关错误 | 系统代理劫持了局域网请求。`send.py` 已内置绕过；自己写代码时务必禁用代理（见上面各语言示例） |
| 发送成功但对方没反应 | 上一张通知还没点「确认」，新的在排队；对方桌宠被托盘隐藏时，收到推送会自动被叫出来 |
| 看不到任务图标 | 对方没打开设置「拓展 → 提醒助手」里的「桌宠旁边显示任务图标」。任务本身仍会记进 `tasks.json` |
| 中文文件名变问号 | `X-Filename` 没做 UTF-8 百分号编码 |
| 收到 413 | 文件超过 50MB，请分卷或换方式传 |

---

## 八、已知限制

- **无鉴权**：同一局域网内任何知道 IP 和端口的人都能给你发消息。适合可信内网，不建议暴露到公网。
- **单文件 50MB**：超过直接拒收，没有断点续传。
- **无送达确认**：HTTP 200 表示对方服务端已接收并写盘，但不保证用户马上看见（可能还在通知队列里排队）。
- **明文传输**：HTTP 而非 HTTPS，内容在同网段可被抓包。
- **任务没有状态**：只有「在列表里」和「点完成删掉」两种，没有进行中 / 已完成 / 截止时间，也没有去重。
