# sts2-cli

[English](README.md) | 简体中文

无头运行 **杀戮尖塔 2（Slay the Spire 2）** 并以编程方式驱动它——所有伤害计算、卡牌效果、
敌人 AI、遗物触发和随机数都来自真实游戏引擎，与零售版完全一致。所有内容从一开始就全部解锁：
全角色、全卡牌、全遗物、全药水、全渐进难度等级。

本仓库以 **Go HTTP 桥接层**为核心——把 C# 无头引擎封装成 RESTful HTTP API，外加一个轻量的 **Python CLI（**`agent/act.py`**）**，用于手动或由 agent/LLM 驱动并测试桥接层。

> 旧的交互式播放器已移除。保留的 Python 只有桥接 CLI（`agent/act.py`）和回放查看器
> （`python/replay.py`，见 [日志与回放](#日志与回放)）——后者读取的就是桥接层自己的日志。

## 架构

```
agent/act.py (CLI / REPL)  或  任意 HTTP 客户端
        │  HTTP  (REST, 约定端口 9090)
        ▼
http/  ── Go HTTP 桥接层 ───────────────┐
        • 会话管理                       │  拉起并管理
        • 自动存档 / 崩溃恢复            │  stdin/stdout JSON
        • 命令日志 (JSONL)               ▼
                              src/Sts2Headless (C#)
                                  │  RunSimulator.cs
                                  ▼
                              sts2.dll (游戏引擎, IL patched)
                                + src/GodotStubs (替代 GodotSharp.dll)
                                + Harmony patches (本地化)
```

桥接层是一个纯 HTTP 服务。要从终端与它交互，使用配套 CLI `agent/act.py`
（一次性命令或交互式 REPL）。

## 环境要求

- Steam 上的 [杀戮尖塔 2](https://store.steampowered.com/app/2868840/Slay_the_Spire_2/)（引擎 DLL 从你的安装目录复制）
- [.NET SDK](https://dotnet.microsoft.com/download)（`dotnet` 在 `PATH` 中；支持 .NET 10）
- Go 1.22+
- Python 3.9+（仅用于 `act.py` CLI；只用标准库，无额外依赖）

## 安装

```bash
git clone <this-repo>
cd sts2-cli
./setup.sh      # 从 Steam 复制 DLL → IL patch → 编译 C# 引擎
```

如果你改了 C# 引擎代码，需要重新编译：

```bash
~/.dotnet-arm64/dotnet build src/Sts2Headless/Sts2Headless.csproj
```

## 快速开始

### 1. 启动 HTTP 桥接层

桥接层需要 `STS2_GAME_DIR`（游戏数据目录）。默认端口是 `10086`，但 CLI（`act.py`）连的是
`9090`，所以用 `9090` 启动：

```bash
cd http
STS2_BRIDGE_PORT=9090 \
STS2_GAME_DIR="$HOME/Library/Application Support/Steam/steamapps/common/Slay the Spire 2/SlayTheSpire2.app/Contents/Resources/data_sts2_macos_arm64" \
  go run .
```

检查是否启动成功：

```bash
curl -s http://localhost:9090/api/v1/health
```

#### 环境变量


| 变量                     | 默认值     | 说明                                 |
| ---------------------- | ------- | ---------------------------------- |
| `STS2_GAME_DIR`        | （必填）    | 游戏数据目录（DLL + 内容）                   |
| `STS2_BRIDGE_PORT`     | `10086` | HTTP 端口（用 `act.py` CLI 时设为 `9090`） |
| `STS2_COMMAND_TIMEOUT` | `30s`   | 单条命令超时（Go duration 格式）             |


### 2. 开始游玩（推荐）

桥接层跑起来后，**最省事的方式是用 [skill](skills/play-sts2/SKILL.md)**。skill 中使用的策略在 agent 目录下（目前只有亡灵契约师的策略，最高打到第一层 boss）。

想自己驱动的话，用 CLI 一键开局即可（无需手动建会话）：

```bash
python3 agent/act.py new Necrobinder        # 创建会话 + 开局，一步到位
```

角色：`Ironclad`、`Silent`、`Defect`、`Regent`、`Necrobinder`。完整命令见下一节。

> **手动调用 HTTP API（调试用）**：日常游玩不需要这一步，它主要用于调试或集成。底层开局
> 分两步——先创建会话拿 `session_id`，再带角色开局：
>
> ```bash
> SID=$(curl -s -X POST http://localhost:9090/api/v1/sessions \
>   -H 'Content-Type: application/json' -d '{}' \
>   | python3 -c "import sys,json; print(json.load(sys.stdin)['session_id'])")
> curl -s -X POST "http://localhost:9090/api/v1/sessions/$SID/run" \
>   -H 'Content-Type: application/json' \
>   -d '{"character":"Necrobinder","ascension":0,"lang":"zh"}'
> ```

### 3. 用 `agent/act.py` 驱动 / 测试桥接层

`agent/act.py` 是桥接层的配套 CLI。它通过 `/health` 自动发现活跃会话，所以你不用传 session id；
`new` 一步完成创建会话 + 开局，无需手动 curl。

调用形式：`python3 agent/act.py <命令> [参数...]`。

#### 会话生命周期

```bash
python3 agent/act.py new Necrobinder        # 1. 创建会话 + 开局
python3 agent/act.py new Silent 10 en       #    可选：角色 渐进难度 语言
python3 agent/act.py s                       # 2. 游玩 —— 见下方命令表
# ...
python3 agent/act.py del                     # 3. 停止当前会话
python3 agent/act.py del saves/final.json    #    ...或停止前先存档
```

同一时间只需有一个活跃会话；`act.py` 始终指向 `/health` 报告的运行中会话。

#### 两种驱动方式

**一次性命令**（每次调用发一个 HTTP 请求）：

```bash
python3 agent/act.py s              # 查看当前状态
python3 agent/act.py map            # 查看地图
python3 agent/act.py node 3 0       # 选择地图节点 (col, row)
python3 agent/act.py play 0 1       # 对敌人 1 打出手牌 0
python3 agent/act.py end            # 结束回合
```

**交互式 REPL**（手动测试推荐）：

```bash
python3 agent/act.py repl
```

```
STS2 HTTP 交互模式 — 输入 help 查看命令, 回车查看状态, q 退出
sts2> new Necrobinder   # 开局（若当前无会话）
sts2> s                 # 查看状态
sts2> play 0 1          # 对敌人 1 打出卡牌 0
sts2> end               # 结束回合
sts2> help              # 命令速查
sts2> del               # 停止会话
sts2> q                 # 退出 REPL（会话仍在运行，除非你 del 它）
```

> 每次出牌后手牌 index 会重新编号——发下一条命令前务必看最新输出。

#### `act.py` 命令参考


| 命令        | 用法                                  | 用途               |
| --------- | ----------------------------------- | ---------------- |
| `new`     | `new <角色> [渐进] [语言]`                | 创建会话并开局          |
| `s`       | `s`                                 | 查看当前状态           |
| `map`     | `map`                               | 查看完整地图           |
| `node`    | `node <col> <row>`                  | 选择地图节点           |
| `play`    | `play <card_idx> [target_idx]`      | 打出手牌（攻击牌需指定目标）   |
| `end`     | `end`                               | 结束回合             |
| `opt`     | `opt <idx>`                         | 事件 / 休息站选项       |
| `pick`    | `pick <idx>`                        | 选择卡牌奖励           |
| `skip`    | `skip`                              | 跳过卡牌奖励           |
| `sel`     | `sel <idx>`                         | 选择卡牌（如 Seance）   |
| `skipsel` | `skipsel`                           | 跳过选择             |
| `bundle`  | `bundle <idx>`                      | 选择卡包             |
| `potion`  | `potion <idx> [target]`             | 使用药水             |
| `proceed` | `proceed`                           | 继续 / 确认          |
| `leave`   | `leave`                             | 离开房间             |
| `remove`  | `remove`                            | 商店移除卡牌           |
| `a`       | `a '{"action":"...","args":{...}}'` | 发送原始 action JSON |
| `del`     | `del [存档路径]`                        | 停止当前会话（可选先存档）    |


> `del` 会在桥接层结束会话。REPL 里的 `q`/`quit`/`exit` 只是退出 REPL——会话会一直运行，
> 直到你 `del` 它（或停掉桥接进程）。

## 让 AI agent 来玩（Cursor skill）

本仓库自带一个 [Cursor](https://cursor.com) Agent Skill，位于
[`skills/play-sts2/`](skills/play-sts2/SKILL.md)，它教 agent 通过 HTTP 桥接层
用 `agent/act.py` 游玩。有了它，你只需让 Cursor「玩杀戮尖塔 2」，它就会替你推进对局。

怎么用：

1. **在 9090 端口启动桥接层**（见[快速开始](#1-启动-http-桥接层)）。skill 默认连
  `http://localhost:9090`。
2. **让 Cursor 来玩**，例如「用亡灵契约师开一局 STS2 并打下去」。skill 会自动触发
  （STS2 游玩相关请求会激活它），agent 会：
  - 用 `python3 agent/act.py new <角色>` 开局；
  - 用 `act.py s` / `map` 读状态、做决策，并用 `play` / `end` / `node` / `pick` / `opt` / ... 行动；
  - 遵循内置策略（连击公式、地图规划、Boss 战术）。

skill 里包含：

- `act.py` 命令速查与决策点参考；
- 每回合检查清单与 Boss 速查（以亡灵契约师为主）；
- 指向 `agent/` 下策略/卡牌文档的链接（`STRATEGY.md`、`CARDS.md`、`HTTP_API_NOTES.md`、`GAME_LOG.md`）。

你可以编辑 `SKILL.md` 来修改策略或新增角色；Cursor 会在下次运行时读取改动。
（这是 Cursor 专属功能——没有 Cursor 时，你仍可用 `act.py` 手动驱动桥接层。）

## 日志与回放

每个会话都会自动记录日志。桥接层在 `logs/` 下为每个会话写一个 JSONL 文件：

```
logs/<session_id>/<session_id>_<时间戳>.jsonl
```

每一行是一步——发出的命令、完整的响应/游戏状态、decision 类型以及耗时：

```json
{"step":1,"timestamp":"2026-06-11T17:26:23Z","command":{"cmd":"start_run","character":"Necrobinder"},"response":{...},"response_type":"decision","decision":"event_choice","elapsed_ms":2800}
```

也可以从运行中的会话实时查询最近几步：

```bash
curl -s "http://localhost:9090/api/v1/sessions/$SID/history?limit=10"
```

### 在终端中回放对局

`python/replay.py` 是一个 TUI，逐帧步进展示会话日志——显示 HP / 格挡 / 能量变化、敌人、
地图、奖励等。

```bash
pip install -r requirements.txt    # textual + rich（一次即可）

# 从 logs/<session_id>/ 里挑一个日志文件打开
python3 python/replay.py logs/d6974a9f510e9e27/d6974a9f510e9e27_20260611_172623.jsonl
```

导航键：


| 键         | 操作     | 键              | 操作      |
| --------- | ------ | -------------- | ------- |
| `→` / `l` | 下一步    | `←` / `h`      | 上一步     |
| `↓` / `j` | 下一楼    | `↑` / `k`      | 上一楼     |
| `]`       | 下一回合   | `[`            | 上一回合    |
| `g`       | 跳转到指定步 | `Home` / `End` | 首步 / 末步 |
| `q`       | 退出     |                |         |


## HTTP API

完整的 endpoint 列表、action 目录、响应结构和错误码见
`**[http/README.md](http/README.md)**`。Endpoint（均在 `/api/v1` 下）：


| 方法     | 路径                       | 说明                       |
| ------ | ------------------------ | ------------------------ |
| GET    | `/health`                | 健康检查 + 活跃会话              |
| POST   | `/sessions`              | 创建会话                     |
| DELETE | `/sessions/{id}`         | 销毁会话（`?save_path=` 可先存档） |
| POST   | `/sessions/{id}/run`     | 开局                       |
| GET    | `/sessions/{id}/state`   | 当前决策点 / 游戏状态             |
| POST   | `/sessions/{id}/action`  | 执行操作                     |
| GET    | `/sessions/{id}/map`     | 地图图结构                    |
| POST   | `/sessions/{id}/save`    | 保存 checkpoint            |
| POST   | `/sessions/{id}/load`    | 加载 checkpoint            |
| GET    | `/sessions/{id}/history` | 命令历史（JSONL）              |


## 角色支持


| 角色                  | 状态   |
| ------------------- | ---- |
| 铁甲战士 (Ironclad)     | 完全可玩 |
| 静默猎手 (Silent)       | 完全可玩 |
| 故障机器人 (Defect)      | 完全可玩 |
| 储君 (Regent)         | 完全可玩 |
| 亡灵契约师 (Necrobinder) | 完全可玩 |


## 项目结构

```
http/                 Go HTTP 桥接层（见 http/README.md）
  ├── main.go           入口
  ├── config/           配置 + 环境变量
  ├── engine/           C# 子进程管理
  ├── session/          会话生命周期 + 自动存档
  ├── handler/          HTTP 路由 + 端点
  ├── model/            请求/响应/游戏数据类型
  ├── history/          命令日志 (JSONL)
  └── middleware/        日志 + panic 恢复
agent/                CLI + agent 资源
  ├── act.py            HTTP CLI（一次性命令 + REPL）
  ├── HTTP_API_NOTES.md 交互经验/陷阱
  └── *.md              策略 / 卡牌笔记
python/replay.py      回放会话日志的 TUI（logs/<id>/*.jsonl）
src/Sts2Headless/     C# 无头引擎（stdin/stdout 上的 JSON）
src/GodotStubs/       GodotSharp.dll 的 no-op 替代
localization_eng/     英文游戏数据
localization_zhs/     中文游戏数据
```

## 许可证

见 [LICENSE](LICENSE)。