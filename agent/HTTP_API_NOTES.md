# HTTP Bridge API 交互经验

与 STS2 HTTP Bridge（Go 实现）交互过程中积累的实操经验。

---

## 一、API 基础

- **端口**：`STS2_BRIDGE_PORT=9090`（默认 8080）
- **基础路径**：`http://localhost:9090/api/v1`
- **超时**：长操作（如创建 session、战斗 action）建议 60s 超时

### 核心 Endpoint

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | `/health` | 健康检查 |
| POST | `/sessions` | 创建会话（传入 `character`, `ascension`） |
| GET | `/sessions/{sid}/state` | 获取当前游戏状态 |
| POST | `/sessions/{sid}/run` | 开始一局游戏 |
| POST | `/sessions/{sid}/action` | 执行操作 |
| GET | `/sessions/{sid}/map` | 获取地图信息 |
| DELETE | `/sessions/{sid}` | 删除会话 |

---

## 二、游戏状态结构

### `screen_type` 生命周期

```
neow_event → map → combat/event/rest_site/treasure/shop → map → ... → boss_combat → game_over
```

### 关键字段

```json
{
  "screen_type": "combat",
  "hp": 52,
  "max_hp": 58,
  "energy": 3,
  "hand": [
    {
      "name": "出击",
      "index": 0,
      "cost": 1,
      "type": "Attack",
      "can_play": true,
      "description": "..."
    }
  ],
  "enemies": [
    {
      "name": "史莱姆",
      "index": 0,
      "hp": 15,
      "max_hp": 15,
      "intent": "attack_10"
    }
  ],
  "osty": {
    "hp": 6,
    "max_hp": 12
  },
  "relics": [...],
  "draw_pile_count": 5,
  "discard_pile_count": 3
}
```

### 敌人意图解读

| intent 格式 | 含义 |
|-------------|------|
| `attack_N` | 攻击 N 点伤害 |
| `attack_NxM` | 攻击 M 次，每次 N 伤害 |
| `buff` | 给自己加 buff |
| `debuff` | 给玩家加 debuff |
| `defend` | 加格挡 |
| `unknown` | 未知意图 |

---

## 三、操作指令格式

### 打出卡牌

```json
// 无目标（技能类）
{"command": "play_card", "index": 0}

// 有目标（攻击类）
{"command": "play_card", "index": 0, "target": 1}
```

### 结束回合

```json
{"command": "end_turn"}
```

### 地图选择

```json
{"command": "choose", "index": 2}
```

### 选择事件选项

```json
{"command": "choose", "index": 0}
```

### 继续/跳过

```json
{"command": "proceed"}
```

---

## 四、常见陷阱

### 1. 卡牌 index 会在出牌后重新编号

**问题**：手牌 [0:打击, 1:防御, 2:出击]，打出 index=0 后，原来的防御变为 index=0、出击变为 index=1。  
**解决**：每次出牌后必须重新获取状态 (`GET /state`)，用最新的 index。

### 2. 攻击牌必须指定 target

**问题**：对攻击类卡牌省略 `target` 会报错或打默认目标。  
**解决**：检查 `card.type == "Attack"`，如果是则从 `enemies` 列表中选择目标。

### 3. JSON 解析在 shell 中容易出错

**问题**：用 `curl` 获取响应后在 shell 变量中解析 JSON，容易因控制字符、引号等导致 `json.decoder.JSONDecodeError`。  
**解决**：使用 Python 脚本通过 `urllib.request` 直接发请求和解析，不要在 shell 变量中处理 JSON。

### 4. 游戏引擎可能卡死

**问题**：在某些状态下（如 boss 战中 0 能量空手牌），`end_turn` 和 `proceed` 都无法推进游戏。  
**解决**：目前无有效解决方案。建议：
- 定期保存游戏状态用于调试
- 记录完整操作日志便于复现

### 5. screen_type 响应可能不立即变化

**问题**：执行 action 后立即 GET state，screen_type 可能还未更新。  
**解决**：加入 200~500ms 延迟后再获取状态，或轮询直到状态变化。

---

## 五、高效交互模式

### 推荐：Python Agent 循环

```python
while True:
    state = api("GET", f"/sessions/{sid}/state")
    screen = state.get("screen_type", "")
    
    if screen == "game_over":
        break
    elif screen == "combat":
        action = decide_combat(state)
    elif screen == "map":
        action = decide_map(state)
    elif screen in ("event", "neow_event"):
        action = decide_event(state)
    elif screen == "rest_site":
        action = decide_rest(state)
    elif screen == "card_reward":
        action = decide_card_reward(state)
    else:
        action = {"command": "proceed"}
    
    api("POST", f"/sessions/{sid}/action", action)
    time.sleep(0.3)
```

### 不推荐：手动 curl

- 手动 curl 适合调试单步操作
- 不适合完整对局，太慢且容易出错
- 每次都需要手动解析 JSON 找 index，效率极低
