# Go HTTP Bridge 设计文档

## 概述

用 Go 重新实现 `agent/sts2_bridge.py` 的 HTTP 桥接层，放在 `http/` 目录下。新实现是一个有状态的智能代理网关，不仅做协议翻译，还承担会话管理、自动存档、健康监控和崩溃恢复等职责。

## 动机

1. **性能**：Python `http.server` 是单线程阻塞模型，Go 的 goroutine 和 `net/http` 提供更好的并发能力
2. **API 设计**：现有"万能 POST /"缺乏结构，新设计采用 RESTful 风格，方便对接 Web UI、AI Agent 等多种客户端

## 架构

```
Agent / Web UI / CLI
        │
        ▼
  HTTP RESTful API (Go)
        │
  ┌─────┴─────┐
  │ middleware │  logging → recovery → autosave
  └─────┬─────┘
        │
  ┌─────┴─────┐
  │  handler   │  RESTful 参数 → C# JSON 命令
  └─────┬─────┘
        │
  ┌─────┴─────┐
  │  session   │  会话管理 / 状态缓存 / 崩溃恢复
  └─────┬─────┘
        │
  ┌─────┴─────┐
  │  engine    │  C# 子进程 stdin/stdout JSON 行协议
  └─────┬─────┘
        │
        ▼
  Sts2Headless (C# / dotnet)
        │
        ▼
  sts2.dll (游戏逻辑)
```

### 数据流

1. 客户端发送 HTTP 请求
2. middleware 链处理（日志、panic 恢复）
3. handler 将 RESTful 参数转为 C# JSON 命令
4. session 层管理会话状态，转发命令到 engine
5. engine 写入 C# stdin，读取 stdout 响应
6. 响应经 handler 映射为 HTTP 状态码 + JSON body
7. autosave 中间件在成功响应后触发自动存档
8. recorder 记录命令历史

## 目录结构

```
http/
├── main.go                  # 入口：启动 HTTP server + 信号处理
├── go.mod
├── go.sum
├── config/
│   └── config.go            # 配置（端口、dotnet 路径、游戏目录、超时等）
├── engine/
│   ├── process.go           # C# 子进程管理（spawn/kill/restart）
│   ├── protocol.go          # stdin/stdout JSON 行协议读写
│   └── health.go            # 健康检查 + 卡死检测
├── session/
│   ├── session.go           # 会话状态（当前 decision、checkpoint 路径等）
│   └── manager.go           # 会话管理器（当前单例，预留 map[string]*Session）
├── handler/
│   ├── router.go            # 路由注册
│   ├── run.go               # POST /sessions/{id}/run
│   ├── action.go            # POST /sessions/{id}/action
│   ├── state.go             # GET  /sessions/{id}/state
│   ├── map.go               # GET  /sessions/{id}/map
│   ├── save.go              # POST /sessions/{id}/save
│   ├── load.go              # POST /sessions/{id}/load
│   ├── session.go           # POST /sessions + DELETE /sessions/{id}
│   └── history.go           # GET  /sessions/{id}/history
├── model/
│   ├── command.go           # 请求类型
│   ├── response.go          # 响应类型
│   ├── decision.go          # 决策点类型
│   ├── player.go            # 游戏对象
│   └── context.go           # RunContext
├── history/
│   └── recorder.go          # 命令/响应日志记录（JSONL）
└── middleware/
    ├── autosave.go          # 自动存档中间件
    ├── logging.go           # 请求/响应日志
    └── recovery.go          # panic 恢复
```

## HTTP API 协议

### 基础约定

- **Base URL**: `http://localhost:{port}/api/v1`
- **Content-Type**: 请求和响应均为 `application/json`
- **Session ID**: 路径参数 `{id}`，第一版为固定值 `default`（单会话），后续扩展为 UUID

### 端点总览

| 方法 | 路径 | 说明 | C# cmd |
|------|------|------|--------|
| `POST` | `/sessions` | 创建会话（spawn C# 进程） | — |
| `DELETE` | `/sessions/{id}` | 销毁会话 | `quit` |
| `GET` | `/sessions/{id}/state` | 获取当前决策点状态（缓存） | — |
| `POST` | `/sessions/{id}/run` | 开始新局 | `start_run` |
| `POST` | `/sessions/{id}/action` | 执行游戏操作 | `action` |
| `GET` | `/sessions/{id}/map` | 获取完整地图 | `get_map` |
| `POST` | `/sessions/{id}/save` | 手动存档 | `write_continue_save` |
| `POST` | `/sessions/{id}/load` | 读取存档 | `load_save` |
| `GET` | `/sessions/{id}/history` | 获取命令历史 | — |
| `GET` | `/health` | 服务健康检查 | — |

### 端点详细定义

#### POST /sessions — 创建会话

请求体：
```json
{
  "game_dir": "/path/to/sts2"
}
```
- `game_dir`: 可选，默认读环境变量 `STS2_GAME_DIR`

成功响应 `201 Created`：
```json
{
  "session_id": "default",
  "status": "ready",
  "engine_version": "0.1.0"
}
```

#### POST /sessions/{id}/run — 开始新局

请求体：
```json
{
  "character": "Ironclad",
  "ascension": 0,
  "seed": "ABC123",
  "lang": "en"
}
```

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `character` | string | 是 | 角色名：Ironclad, Silent, Defect, Regent, Necrobinder |
| `ascension` | int | 否 | 攀升难度 0-20，默认 0 |
| `seed` | string | 否 | 随机种子，不传则随机生成 |
| `lang` | string | 否 | 游戏文本语言 "en" 或 "zh"，默认 "en" |

成功响应 `200 OK`：返回第一个 decision 状态（通常是 `map_select`）。

#### POST /sessions/{id}/action — 执行游戏操作

请求体：
```json
{
  "action": "play_card",
  "args": {
    "card_index": 0,
    "target_index": 1
  }
}
```

支持的 action 列表：

| action | 参数 | 说明 |
|--------|------|------|
| `select_map_node` | `col` int, `row` int | 选择地图节点 |
| `play_card` | `card_index` int, `target_index` int? | 打出手牌 |
| `end_turn` | — | 结束回合 |
| `choose_option` | `option_index` int | 事件/休息点选项 |
| `select_card_reward` | `card_index` int | 选择卡牌奖励 |
| `skip_card_reward` | — | 跳过卡牌奖励 |
| `buy_card` | `card_index` int | 商店购买卡牌 |
| `buy_relic` | `relic_index` int | 商店购买遗物 |
| `buy_potion` | `potion_index` int | 商店购买药水 |
| `remove_card` | — | 商店移除卡牌（触发 card_select） |
| `select_bundle` | `bundle_index` int | 选择卡包 |
| `select_cards` | `indices` string | 选择卡牌（逗号分隔索引） |
| `skip_select` | — | 跳过选择 |
| `use_potion` | `potion_index` int, `target_index` int? | 使用药水 |
| `discard_potion` | `potion_index` int | 丢弃药水 |
| `leave_room` | — | 离开房间 |
| `proceed` | — | 继续 |

成功响应 `200 OK`：返回执行后的新 decision 状态。

#### GET /sessions/{id}/state — 获取当前状态

无请求体。返回 Go 缓存的最近一次 decision 响应，不会向 C# 发命令。

成功响应 `200 OK`：当前 decision 完整 JSON。

#### GET /sessions/{id}/map — 获取完整地图

成功响应 `200 OK`：
```json
{
  "type": "map",
  "rows": [...],
  "boss": {"id": "...", "name": "..."},
  "current_coord": {"col": 0, "row": 3},
  "context": {...}
}
```

#### POST /sessions/{id}/save — 手动存档

请求体：
```json
{
  "path": "saves/my_save.json"
}
```
- `path`: 可选，默认自动生成

成功响应 `200 OK`：
```json
{
  "type": "save_result",
  "success": true,
  "path": "saves/my_save.json",
  "size": 12345
}
```

#### POST /sessions/{id}/load — 读档

请求体：
```json
{
  "path": "saves/my_save.json"
}
```
或直接传存档内容：
```json
{
  "json": "{...}"
}
```

成功响应 `200 OK`：返回加载后的 decision 状态。

#### DELETE /sessions/{id} — 销毁会话

可选查询参数 `?save_path=xxx` 退出前存档。

成功响应 `200 OK`：
```json
{
  "type": "quit_result"
}
```

#### GET /sessions/{id}/history — 命令历史

查询参数：`?offset=0&limit=50`

成功响应 `200 OK`：
```json
{
  "total": 42,
  "entries": [
    {
      "step": 0,
      "timestamp": "2026-04-02T10:30:00Z",
      "command": {"cmd": "start_run", "character": "Ironclad"},
      "response_type": "decision",
      "decision": "map_select",
      "elapsed_ms": 1200
    }
  ]
}
```

#### GET /health — 健康检查

成功响应 `200 OK`：
```json
{
  "status": "ok",
  "sessions": {
    "default": {
      "status": "running",
      "step_count": 42,
      "engine_pid": 12345
    }
  }
}
```

### 错误响应格式

所有错误遵循统一格式：

```json
{
  "error": {
    "code": "invalid_action",
    "message": "Cannot play_card: not in combat",
    "details": {}
  }
}
```

HTTP 状态码映射：

| 状态码 | error.code 示例 | 场景 |
|--------|-----------------|------|
| `400` | `invalid_request`, `missing_field`, `invalid_action` | 参数错误、非法操作 |
| `404` | `session_not_found` | session ID 不存在 |
| `409` | `conflict`, `run_already_active`, `no_active_run` | 状态冲突 |
| `500` | `engine_error`, `internal_error` | C# 返回错误或 Go 内部异常 |
| `503` | `engine_restarting`, `engine_unavailable` | C# 进程崩溃重启中 |

## 核心模块设计

### engine — C# 进程管理

#### process.go

管理 C# 子进程的生命周期。

- **Spawn**: 执行 `dotnet run --project src/Sts2Headless/Sts2Headless.csproj`，设置 `STS2_GAME_DIR` 环境变量，工作目录为仓库根
- **就绪检测**: 启动后读 stdout，忽略非 JSON 行，直到收到 `{"type":"ready"}`
- **请求/响应**: 加锁写一行 JSON 到 stdin → 阻塞读 stdout 下一行 JSON
- **关闭**: 发送 `{"cmd":"quit"}` → 等待退出（超时 kill）

#### protocol.go

stdin/stdout 的 JSON 行协议读写。过滤非 JSON 行（C# 进程偶尔混入的日志输出）。

#### health.go

- **命令超时**: 每次 Send() 有 context deadline，默认 30s
- **进程存活**: 检查 cmd.Process 是否存活
- **卡死处理**: 超时后触发 session 层的崩溃恢复流程

不做主动心跳轮询（C# 侧无心跳命令）。

### session — 会话管理

#### session.go

单个会话的状态管理。

状态机：
```
created → running → game_over → (destroyed)
   │         │
   │         └→ restarting → running  (崩溃恢复)
   │
   └→ (destroyed)
```

核心职责：
- 转发命令到 engine，更新状态缓存
- 触发 recorder 记录命令日志
- 在成功的 decision 响应后触发自动存档
- 崩溃恢复：kill → respawn → load checkpoint → 恢复状态

#### manager.go

会话管理器，当前单会话（"default"），预留 `map[string]*Session` 支持多会话扩展。

### 自动存档策略

在 Session.Execute() 内部，成功收到 C# 响应后：

- `response.type == "decision"` → 覆盖写 `saves/{session_id}/latest.json`
- `response.type == "game_over"` → 不存档，标记 status = game_over
- `response.type == "error"` → 不存档，保留上一次 checkpoint

只保留 latest checkpoint（崩溃恢复用），命令日志记录完整历史（后续 rollback 用）。

### 崩溃恢复流程

1. 检测到命令超时或进程崩溃
2. 标记 session.status = restarting
3. Kill C# 进程
4. Spawn 新 C# 进程 → 等待 ready
5. load_save(latest.json) 恢复状态
6. 更新 lastDecision 缓存
7. 标记 session.status = running
8. 返回 `503 {"error":{"code":"engine_restarted"}}` 给当前等待的客户端

### history — 命令日志

#### recorder.go

- 每次 Execute() 后记录一条 Entry（step、timestamp、command、response、elapsed_ms）
- 写入 `logs/{session_id}/{timestamp}.jsonl`
- 内存中保留轻量索引供 GET /history 查询
- 每局新游戏创建新日志文件

## 游戏数据类型

### Decision 类型

| decision | 关键字段 |
|----------|----------|
| `map_select` | choices, act, floor |
| `combat_play` | hand, enemies, energy, max_energy, round, player_powers |
| `card_reward` | cards, can_skip |
| `card_select` | cards, min_select, max_select |
| `bundle_select` | bundles |
| `event_choice` | event_name, description, options |
| `rest_site` | options |
| `shop` | cards, relics, potions, card_removal_cost |
| `game_over` | victory, act, floor |

### 建模策略

先用 `json.RawMessage` 做宽松解析，只对需要做逻辑判断的字段定义强类型。后续根据需要逐步细化。

## 技术选型

- **路由**: Go 标准库 `net/http`（Go 1.22+ 支持路径参数），不引入重框架
- **JSON**: 标准库 `encoding/json`
- **进程管理**: `os/exec`
- **并发**: goroutine + channel + sync.Mutex

## 后续扩展（不在第一版）

- 多会话支持（UUID session ID）
- 回放/回溯端点（POST /sessions/{id}/rollback, POST /sessions/replay）
- 检查点管理（多级存档而非仅 latest）
- WebSocket 推送（实时状态变更通知）
