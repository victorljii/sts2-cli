# HTTP Bridge 交互经验

> API 的权威说明（endpoint 列表、完整 action 列表、请求/响应格式、环境变量、项目结构）见 **[`http/README.md`](../http/README.md)**，本文只记录实战中踩到的坑和高效交互模式，不再重复 API 定义。

## 常见陷阱

### 1. 卡牌 index 会在出牌后重新编号

手牌 `[0:打击, 1:防御, 2:出击]`，打出 `index=0` 后，原来的防御变为 `index=0`、出击变为 `index=1`。
**每次 action 后必须重新获取状态**（`GET /state`），用最新的 index，不要连续发命令假设 index 不变。

### 2. 攻击牌必须指定 target

对攻击类卡牌省略 `target_index` 会报错或打默认目标。检查 `card.type == "Attack"`，若是则从 `enemies` 列表中选目标。

### 3. 不要在 shell 变量里解析 JSON

用 `curl` 取响应后在 shell 变量中解析 JSON，容易因控制字符、引号导致 `JSONDecodeError`。
用 Python（`urllib.request`）直接发请求和解析，参考 `agent/act.py`。

### 4. 游戏引擎可能卡死

某些状态下（如 boss 战中 0 能量空手牌），`end_turn` / `proceed` 都无法推进。
桥接层会在卡死/崩溃时自动重启并恢复到最近 checkpoint（见 `http/README.md` 的自动存档说明），调试时保留完整命令日志便于复现。

### 5. screen 切换可能不立即生效

执行 action 后立即 `GET /state`，`decision` 可能还未更新。必要时加 200~500ms 延迟或轮询直到状态变化。

## 高效交互模式

**推荐：Python Agent 循环**（手动 curl 只适合调试单步，跑完整对局太慢且易错）：

```python
while True:
    state = api("GET", f"/sessions/{sid}/state")
    dec = state.get("decision", "")
    if dec == "game_over":
        break
    elif dec == "combat_play":
        action = decide_combat(state)
    elif dec == "map_select":
        action = decide_map(state)
    elif dec in ("event_choice", "rest_site"):
        action = decide_event(state)
    elif dec == "card_reward":
        action = decide_card_reward(state)
    else:
        action = {"action": "proceed"}
    api("POST", f"/sessions/{sid}/action", action)
    time.sleep(0.3)
```
