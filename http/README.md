# STS2 HTTP Bridge

Go 实现的 Slay the Spire 2 HTTP 桥接层，将 C# 无头引擎（`Sts2Headless`）的 stdin/stdout JSON 协议封装为 RESTful HTTP API。

## 特性

- RESTful API，语义化 HTTP 状态码
- 自动存档：每个决策点自动保存 checkpoint
- 崩溃恢复：C# 进程卡死/崩溃时自动重启并恢复到最近 checkpoint
- 命令日志：每步操作记录为 JSONL，支持历史查询
- 多会话架构：当前单会话，预留多会话扩展

## 前置条件

- Go 1.22+
- .NET SDK（`dotnet` 命令可用）
- 已完成 `setup.sh`（游戏 DLL 已拷贝到 `lib/`）

## Quick Start

### 1. 启动服务

```bash
cd http

export STS2_GAME_DIR="$HOME/Library/Application Support/Steam/steamapps/common/Slay the Spire 2/SlayTheSpire2.app/Contents/Resources/data_sts2_macos_arm64" \

# macOS ARM
STS2_GAME_DIR="$HOME/Library/Application Support/Steam/steamapps/common/Slay the Spire 2/SlayTheSpire2.app/Contents/Resources/data_sts2_macos_arm64" \
  go run .

# 自定义端口
STS2_BRIDGE_PORT=9090 STS2_GAME_DIR=/path/to/game go run .
```

启动后输出：

```
2026/04/02 10:30:00 INFO starting server port=8080
```

### 2. 创建会话

```bash
curl -s -X POST http://localhost:8080/api/v1/sessions \
  -H 'Content-Type: application/json' \
  -d '{}' | jq
```

```json
{
  "session_id": "a1b2c3d4e5f67890",
  "status": "created"
}
```

记住返回的 `session_id`，后续请求都需要它：

```bash
SID=a1b2c3d4e5f67890
```

### 3. 开始新局

```bash
curl -s -X POST http://localhost:8080/api/v1/sessions/$SID/run \
  -H 'Content-Type: application/json' \
  -d '{
    "character": "Ironclad",
    "ascension": 0,
    "lang": "zh"
  }' | jq .decision
```

```
"map_select"
```

返回第一个决策点（通常是地图选择）。可选角色：`Ironclad`、`Silent`、`Defect`、`Regent`、`Necrobinder`。

### 4. 查看当前状态

```bash
curl -s http://localhost:8080/api/v1/sessions/$SID/state | jq '{
  decision: .decision,
  floor: .context.floor,
  hp: .player.hp,
  gold: .player.gold
}'
```

```json
{
  "decision": "map_select",
  "floor": 0,
  "hp": 75,
  "gold": 99
}
```

### 5. 选择地图节点

```bash
curl -s -X POST http://localhost:8080/api/v1/sessions/$SID/action \
  -H 'Content-Type: application/json' \
  -d '{
    "action": "select_map_node",
    "args": {"col": 3, "row": 0}
  }' | jq .decision
```

### 6. 战斗中打牌

```bash
# 打出手牌 index=0
curl -s -X POST http://localhost:8080/api/v1/sessions/$SID/action \
  -H 'Content-Type: application/json' \
  -d '{
    "action": "play_card",
    "args": {"card_index": 0, "target_index": 0}
  }' | jq '{decision: .decision, energy: .energy}'

# 结束回合
curl -s -X POST http://localhost:8080/api/v1/sessions/$SID/action \
  -H 'Content-Type: application/json' \
  -d '{"action": "end_turn"}' | jq .decision
```

### 7. 查看地图

```bash
curl -s http://localhost:8080/api/v1/sessions/$SID/map | jq '.rows | length'
```

### 8. 手动存档 / 读档

```bash
# 存档
curl -s -X POST http://localhost:8080/api/v1/sessions/$SID/save \
  -H 'Content-Type: application/json' \
  -d '{"path": "saves/my_save.json"}' | jq

# 读档
curl -s -X POST http://localhost:8080/api/v1/sessions/$SID/load \
  -H 'Content-Type: application/json' \
  -d '{"path": "saves/my_save.json"}' | jq .decision
```

### 9. 查看命令历史

```bash
curl -s "http://localhost:8080/api/v1/sessions/$SID/history?limit=5" | jq '.entries[] | {step, response_type, decision}'
```

```json
{"step": 1, "response_type": "decision", "decision": "map_select"}
{"step": 2, "response_type": "decision", "decision": "combat_play"}
{"step": 3, "response_type": "decision", "decision": "combat_play"}
```

### 10. 健康检查

```bash
curl -s http://localhost:8080/api/v1/health | jq
```

```json
{
  "status": "ok",
  "sessions": {
    "a1b2c3d4e5f67890": {
      "status": "running",
      "step_count": 42,
      "engine_pid": 12345
    }
  }
}
```

### 11. 销毁会话

```bash
# 退出前存档
curl -s -X DELETE "http://localhost:8080/api/v1/sessions/$SID?save_path=saves/final.json" | jq

# 直接退出
curl -s -X DELETE http://localhost:8080/api/v1/sessions/$SID | jq
```

## 完整 Action 列表


| action               | 参数                              | 场景       |
| -------------------- | ------------------------------- | -------- |
| `select_map_node`    | `col`, `row`                    | 地图选择     |
| `play_card`          | `card_index`, `target_index`?   | 战斗出牌     |
| `end_turn`           | —                               | 结束回合     |
| `choose_option`      | `option_index`                  | 事件/休息点选项 |
| `select_card_reward` | `card_index`                    | 选择卡牌奖励   |
| `skip_card_reward`   | —                               | 跳过卡牌奖励   |
| `buy_card`           | `card_index`                    | 商店买牌     |
| `buy_relic`          | `relic_index`                   | 商店买遗物    |
| `buy_potion`         | `potion_index`                  | 商店买药水    |
| `remove_card`        | —                               | 商店移除卡牌   |
| `select_bundle`      | `bundle_index`                  | 选择卡包     |
| `select_cards`       | `indices`（逗号分隔）                 | 多选卡牌     |
| `skip_select`        | —                               | 跳过选择     |
| `use_potion`         | `potion_index`, `target_index`? | 使用药水     |
| `discard_potion`     | `potion_index`                  | 丢弃药水     |
| `leave_room`         | —                               | 离开房间     |
| `proceed`            | —                               | 继续       |


## 错误处理

所有错误返回统一格式：

```json
{
  "error": {
    "code": "invalid_action",
    "message": "Cannot play_card: not in combat"
  }
}
```


| HTTP 状态码 | 含义                   |
| -------- | -------------------- |
| `400`    | 参数错误、非法操作            |
| `404`    | Session 不存在          |
| `409`    | 状态冲突（如未开局就执行 action） |
| `500`    | C# 引擎错误              |
| `503`    | 引擎重启中                |


## 环境变量


| 变量                     | 默认值    | 说明                     |
| ---------------------- | ------ | ---------------------- |
| `STS2_GAME_DIR`        | （必填）   | 游戏数据目录                 |
| `STS2_BRIDGE_PORT`     | `8080` | HTTP 端口                |
| `STS2_COMMAND_TIMEOUT` | `30s`  | 单条命令超时（Go duration 格式） |


## 项目结构

```
http/
├── main.go              # 入口
├── config/              # 配置
├── engine/              # C# 子进程管理
├── session/             # 会话管理 + 自动存档
├── handler/             # HTTP 路由 + 端点
├── model/               # 请求/响应/游戏数据类型
├── history/             # 命令日志（JSONL）
└── middleware/           # 日志 + panic 恢复
```

