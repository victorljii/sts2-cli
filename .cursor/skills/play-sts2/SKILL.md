---
name: play-sts2
description: Play Slay the Spire 2 interactively via HTTP Bridge API. Covers game startup, act.py command reference, combat decisions, map navigation, and strategy. Use when the user wants to play STS2, start a new game, continue a game, make combat or map decisions, or asks about STS2 gameplay.
---

# Play Slay the Spire 2

## 1. Prerequisites

HTTP Bridge 必须已启动（端口 9090）。检查方法：

```bash
curl -s http://localhost:9090/api/v1/health
```

如果未启动：

```bash
cd http
STS2_BRIDGE_PORT=9090 \
STS2_GAME_DIR="$HOME/Library/Application Support/Steam/steamapps/common/Slay the Spire 2/SlayTheSpire2.app/Contents/Resources/data_sts2_macos_arm64" \
  go run .
```

如果修改了 C# 引擎代码，需先编译：

```bash
~/.dotnet-arm64/dotnet build src/Sts2Headless/Sts2Headless.csproj
```

## 2. 开始新游戏

一键创建 session 并开局（可选角色：Ironclad / Silent / Defect / Regent / Necrobinder）：

```bash
python3 agent/act.py new Necrobinder        # 角色
python3 agent/act.py new Necrobinder 10 zh  # 角色 渐进难度 语言

# 查看当前状态
python3 agent/act.py s
```

恢复存档（bridge 重启后 session 丢失时）：

```bash
# 查看可用存档
ls -lt saves/

# 创建新 session 后加载 checkpoint
curl -s -X POST "http://localhost:9090/api/v1/sessions/$SID/load" \
  -H 'Content-Type: application/json' \
  -d '{"path": "saves/<session_id>/checkpoints/latest.json"}'
```

## 3. act.py 命令速查

交互工具 `python3 agent/act.py <cmd> [args...]`，自动发现活跃 session。也可用 `python3 agent/act.py repl` 进入交互式 REPL（回车看状态、`help` 看命令、`q` 退出），命令与下表一致：

| 命令 | 用法 | 场景 |
|------|------|------|
| `new` | `act.py new <角色> [渐进] [语言]` | 创建 session 并开局（一键） |
| `s` | `act.py s` | 查看当前状态 |
| `map` | `act.py map` | 查看完整地图 |
| `node` | `act.py node <col> <row>` | 选择地图节点 |
| `play` | `act.py play <card_idx> [target_idx]` | 打出手牌（攻击牌需指定目标） |
| `end` | `act.py end` | 结束回合 |
| `opt` | `act.py opt <idx>` | 选择事件/休息站选项 |
| `pick` | `act.py pick <idx>` | 选择卡牌奖励 |
| `skip` | `act.py skip` | 跳过卡牌奖励 |
| `sel` | `act.py sel <idx>` | 选择卡牌（card_select 类决策，如 Seance） |
| `skipsel` | `act.py skipsel` | 跳过选择 |
| `bundle` | `act.py bundle <idx>` | 选择卡包 |
| `potion` | `act.py potion <idx> [target]` | 使用药水 |
| `proceed` | `act.py proceed` | 继续/确认 |
| `leave` | `act.py leave` | 离开房间 |
| `remove` | `act.py remove` | 商店移除卡牌 |
| `a` | `act.py a '{"action":"...","args":{...}}'` | 发送原始 action JSON |
| `del` | `act.py del [存档路径]` | 停止当前 session（可选先存档） |

**关键注意**：每次出牌后卡牌 index 会重排，必须看最新输出的 index。

## 4. 决策点类型

| decision | 含义 | 操作 |
|----------|------|------|
| `combat_play` | 战斗中出牌 | `play` / `end` / `potion` |
| `map_select` | 选择地图节点 | `node` |
| `card_reward` | 战斗后选卡 | `pick` / `skip` |
| `event_choice` | 事件选项 | `opt` |
| `rest_site` | 休息站 | `opt 0`(休息) / `opt 1`(铁匠) |
| `bundle_select` | 选卡包 | `bundle` |
| `card_select` | 选择卡牌（Seance等） | `sel` / `skipsel` |
| `shop` | 商店 | `a '{"action":"buy_card",...}'` / `remove` / `leave` |
| `treasure` | 宝箱 | `proceed` |
| `game_over` | 游戏结束 | 查看 `victory` 字段 |

## 5. 每回合检查清单

战斗中每个回合开始时，按此顺序决策：

1. **检查药水**：HP < 50% 时考虑格挡/回血药水；斩杀回合用攻击药水
2. **检查敌人意图**：高伤害意图优先防御，buff/debuff 意图可进攻
3. **0 费牌先出**：Soul(抽牌)、Seance(变牌)等 0 费牌先打
4. **投资 Osty**：Bodyguard/Dirge 堆奥斯提 HP
5. **输出**：Unleash/Strike/Scourge 对敌造伤
6. **防御**：剩余能量用 Defend/Grave Warden 格挡
7. **Dirge 收尾**：如有 Dirge 且还有能量，放在最后打出

## 6. Boss 速查（密林/暗港）

进入 Boss 战前必须读 `agent/STRATEGY.md` 的"Boss 资料"章节。以下是速查：

| Boss | HP | 核心机制 | 亡灵要点 |
|------|----|----------|----------|
| **仪式兽** | 252 | T1 纯 Buff 不攻击→耕犁(18伤+力量+2)循环；HP≤150 眩晕1回合+失去所有力量；阶段二兽吼施加鸣叫→手牌全昏眩跳过1回合 | T1 设置钙化/唤起→速打穿150→眩晕回合全力爆发→阶段二在非兽吼回合集中行动 |
| **同族小队** | 190+58+59 | 神官+2信徒；神官死→信徒逃跑 | 爆发够就速杀神官；否则先清信徒 |
| **墨影幽灵** | 173 | 9层滑溜(每次攻击仅1伤害)；T3大攻击+塞3伤口 | 亡灵单次攻击清滑溜慢，需多段牌(骨碎)；T3必须留格挡 |

### Boss 战前检查

- [ ] HP > 60%（理想 > 70%）
- [ ] 核心连击组件就绪（戳击+重压 / 响指+重压）
- [ ] 有设置牌（钙化/唤起）
- [ ] 药水栏备用（格挡/能量药水）
- [ ] 牌组精简（≤15 张）

## 7. 参考文档

| 文档 | 路径 | 内容 |
|------|------|------|
| 策略文档 | `agent/STRATEGY.md` | 四维均衡选牌、连击公式、地图规划、Boss 资料、遗物/卡牌评价 |
| API 笔记 | `agent/HTTP_API_NOTES.md` | 状态结构、操作格式、常见陷阱 |
| 对局记录 | `agent/GAME_LOG.md` | 历史对局复盘、失败原因分析 |
| Bridge 文档 | `http/README.md` | 完整 API endpoint 列表、环境变量、项目结构 |
| 经验库索引 | `agent/README.md` | agent 目录总览 |

## 8. 关键教训（来自实战）

- **药水是关键资源**：每回合必须检查，HP 低时立即用格挡药水
- **出牌后 index 重排**：不要连续发命令假设 index 不变，看最新输出
- **Seance 触发 card_select**：打 Seance 后需要 `sel <idx>` 选牌，不能直接出下一张
- **Doom 策略需快速启动**：Scourge/Shroud 是 Necrobinder 核心，尽早打出
- **每层开头规划路线**：用 `act.py map` 看全图，规划 Boss 前有 RestSite 的路线
- **Boss 前 HP > 60%**：否则大概率翻车
- **Stone Humidifier + Rest 极强**：休息同时 +5 MaxHP + 回血
- **了解 Boss 机制再进 Boss 战**：不了解鸣叫/滑溜等机制会导致意外翻车，进 Boss 前查阅上方速查表
- **仪式兽 T1 不攻击**：是免费设置回合，打钙化/唤起而非防御
- **鸣叫 = 跳过一回合**：兽吼后手牌全昏眩无法出牌，需提前规划节奏
