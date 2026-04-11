# STS2 Agent 经验库

本目录汇总了通过 HTTP Bridge API 打 Slay the Spire 2 的实战经验，用于指导后续 Agent 开发。

## 文件说明

| 文件 | 内容 |
|------|------|
| [STRATEGY.md](STRATEGY.md) | 亡灵契约师完整策略：连击公式、地图规划、Boss 攻略、遗物评价 |
| [CARDS.md](CARDS.md) | 卡牌图鉴：全部亡灵契约师卡牌的效果、数值、评级与实战理解 |
| [HTTP_API_NOTES.md](HTTP_API_NOTES.md) | HTTP Bridge API 交互经验：请求格式、状态结构、常见陷阱 |
| [GAME_LOG.md](GAME_LOG.md) | 实战对局记录与复盘：时间线、牌组变化、失败原因分析 |

## 核心结论

1. **亡灵契约师的核心是奥斯提 HP 管理**：护卫堆 HP → 0 费连击（戳击→重压→出击）输出
2. **牌组精简 > 盲目拿牌**：10 张以内的精简牌组远强于 15+ 张的肥胖牌组
3. **手动 curl 不适合完整对局**：必须用 Python Agent 循环自动化战斗
4. **每次出牌后必须重新获取状态**：卡牌 index 会重新编号
5. **Boss 前血量管理是胜负关键**：路线规划时必须确保 Boss 前有休息机会
