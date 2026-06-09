"""Decision-specific view widgets for the replay TUI."""

from __future__ import annotations

from rich.table import Table
from rich.text import Text
from rich.panel import Panel
from rich.columns import Columns
from textual.widgets import Static

from replay_parser import Frame, FrameDiff, describe_action, DECISION_LABELS


class CombatView(Static):
    """Display combat state: enemies, hand, energy/block."""

    DEFAULT_CSS = """
    CombatView { height: 100%; padding: 0 1; }
    """

    def update_frame(self, frame: Frame, diff: FrameDiff):
        resp = frame.response
        player = resp.get("player", {})
        enemies = resp.get("enemies", [])
        hand = resp.get("hand", [])
        energy = resp.get("energy", 0)
        max_energy = resp.get("max_energy", 3)
        block = player.get("block", 0)
        allies = resp.get("allies", [])

        cmd = frame.command
        action = cmd.get("action", "")
        args = cmd.get("args", {})
        played_idx = args.get("card_index") if action == "play_card" else None
        target_idx = args.get("target_index") if action == "play_card" else None

        renderables = []

        # Energy / Block bar
        energy_text = Text()
        energy_text.append("能量 ", style="bold")
        e_style = "bold yellow" if diff.energy_delta != 0 else "bold"
        energy_text.append(f"{energy}/{max_energy}", style=e_style)
        energy_text.append("  格挡 ", style="bold")
        b_style = "bold cyan" if diff.player_block_delta != 0 else "bold"
        energy_text.append(str(block), style=b_style)
        if allies:
            for a in allies:
                energy_text.append(f"  {a.get('name','Osty')} ", style="bold magenta")
                energy_text.append(f"{a.get('hp',0)}/{a.get('max_hp',0)}", style="magenta")
        renderables.append(energy_text)
        renderables.append(Text(""))

        # Enemies table
        if enemies:
            etable = Table(title="敌人", expand=True, show_edge=False, pad_edge=False)
            etable.add_column("序号", width=4, justify="center")
            etable.add_column("名称", min_width=16)
            etable.add_column("血量", width=12, justify="center")
            etable.add_column("格挡", width=5, justify="center")
            etable.add_column("意图", min_width=12)

            for e in enemies:
                eidx = e.get("index", 0)
                name = e.get("name", "?")
                hp = e.get("hp", 0)
                max_hp = e.get("max_hp", 0)
                eblock = e.get("block", 0)

                hp_delta = diff.enemy_hp_deltas.get(eidx, 0)
                hp_text = Text(f"{hp}/{max_hp}")
                if hp_delta < 0:
                    hp_text.stylize("red")
                    hp_text.append(f" ({hp_delta})", style="bold red")
                elif hp_delta > 0:
                    hp_text.stylize("green")
                    hp_text.append(f" (+{hp_delta})", style="bold green")

                intents = e.get("intents", [])
                intent_text = _format_intents(intents)

                idx_style = "bold yellow" if eidx == target_idx else ""
                name_style = "bold yellow" if eidx == target_idx else ""

                etable.add_row(
                    Text(f"E{eidx}", style=idx_style),
                    Text(name, style=name_style),
                    hp_text,
                    str(eblock) if eblock else "",
                    intent_text,
                )

            for killed in diff.enemies_killed:
                etable.add_row("", Text(killed, style="dim strike"), Text("击杀", style="dim red"), "", "")

            renderables.append(etable)
            renderables.append(Text(""))

        # Hand table
        if hand:
            htable = Table(title="手牌", expand=True, show_edge=False, pad_edge=False)
            htable.add_column("序号", width=4, justify="center")
            htable.add_column("卡牌", min_width=14)
            htable.add_column("费用", width=4, justify="center")
            htable.add_column("类型", width=6, justify="center")
            htable.add_column("效果", min_width=16)

            for c in hand:
                cidx = c.get("index", 0)
                name = c.get("name", "?")
                cost = c.get("cost", "?")
                ctype = c.get("type", "")
                stats = c.get("stats", {})
                is_played = cidx == played_idx

                idx_text = Text(f"[{cidx}]")
                name_text = Text(name)
                if is_played:
                    idx_text.stylize("bold green")
                    name_text.append(" ★", style="bold green")
                    name_text.stylize("bold green")

                stat_parts = _stat_text(stats)
                type_short = {"Attack": "攻击", "Skill": "技能", "Power": "能力", "Status": "状态", "Curse": "诅咒"}.get(ctype, ctype)

                htable.add_row(idx_text, name_text, str(cost), type_short, stat_parts)

            renderables.append(htable)

        group = Text("\n").join(renderables) if not any(isinstance(r, Table) for r in renderables) else None
        if group is None:
            from rich.console import Group as RichGroup
            self.update(RichGroup(*renderables))
        else:
            self.update(group)


class MapView(Static):
    """Display map selection state."""

    DEFAULT_CSS = """
    MapView { height: 100%; padding: 0 1; }
    """

    def update_frame(self, frame: Frame, diff: FrameDiff):
        resp = frame.response
        nodes = resp.get("available_nodes", [])
        cmd = frame.command
        args = cmd.get("args", {})
        chosen_col = args.get("col") if cmd.get("action") == "select_map_node" else None
        chosen_row = args.get("row") if cmd.get("action") == "select_map_node" else None

        t = Text()
        t.append("╭─ 可选节点 ─╮\n", style="bold cyan")

        if nodes:
            for n in nodes:
                col = n.get("col", "?")
                row = n.get("row", "?")
                ntype = n.get("type", "?")
                is_chosen = col == chosen_col and row == chosen_row
                marker = " ★" if is_chosen else "  "
                style = "bold green" if is_chosen else ""
                t.append(f" R{row} C{col}{marker} {ntype}\n", style=style)
        else:
            t.append("  (无可选节点数据)\n", style="dim")

        self.update(t)


class EventView(Static):
    """Display event choices."""

    DEFAULT_CSS = """
    EventView { height: 100%; padding: 0 1; }
    """

    def update_frame(self, frame: Frame, diff: FrameDiff):
        resp = frame.response
        options = resp.get("options", [])
        event_name = resp.get("event_name", resp.get("context", {}).get("room_type", ""))
        cmd = frame.command
        args = cmd.get("args", {})
        chosen = args.get("option_index") if cmd.get("action") == "choose_option" else None

        t = Text()
        t.append(f"╭─ 事件: {event_name} ─╮\n", style="bold cyan")

        for i, o in enumerate(options):
            label = o.get("label") or f"选项 {i}"
            desc = o.get("description", "")
            is_chosen = i == chosen
            marker = " ★" if is_chosen else "  "
            style = "bold green" if is_chosen else ""
            t.append(f"\n [{i}]{marker} {label}\n", style=style)
            if desc:
                t.append(f"    {desc[:60]}\n", style="dim" if not is_chosen else "green")

        self.update(t)


class CardRewardView(Static):
    """Display card reward selection."""

    DEFAULT_CSS = """
    CardRewardView { height: 100%; padding: 0 1; }
    """

    def update_frame(self, frame: Frame, diff: FrameDiff):
        resp = frame.response
        cards = resp.get("cards", [])
        cmd = frame.command
        action = cmd.get("action", "")
        args = cmd.get("args", {})
        chosen = args.get("card_index") if action == "select_card_reward" else None
        skipped = action == "skip_card_reward"

        t = Text()
        t.append("╭─ 卡牌奖励 ─╮\n", style="bold cyan")

        for c in cards:
            ci = c.get("index", "?")
            name = c.get("name", "?")
            ctype = c.get("type", "")
            desc = c.get("description", "")
            is_chosen = ci == chosen
            marker = " ★" if is_chosen else "  "
            style = "bold green" if is_chosen else ""
            t.append(f"\n [{ci}]{marker} {name} ({ctype})\n", style=style)
            if desc:
                clean = desc.replace("{", "").replace("}", "").replace(":diff()", "")
                t.append(f"    {clean[:60]}\n", style="dim" if not is_chosen else "green")

        if skipped:
            t.append("\n → 跳过所有卡牌\n", style="bold yellow")

        self.update(t)


class RestSiteView(Static):
    """Display rest site options."""

    DEFAULT_CSS = """
    RestSiteView { height: 100%; padding: 0 1; }
    """

    def update_frame(self, frame: Frame, diff: FrameDiff):
        resp = frame.response
        options = resp.get("options", [])
        cmd = frame.command
        args = cmd.get("args", {})
        chosen = args.get("option_index") if cmd.get("action") == "choose_option" else None

        t = Text()
        t.append("╭─ 休息站 ─╮\n", style="bold cyan")

        labels = ["休息 (回复血量)", "铁匠 (升级卡牌)"]
        for i, o in enumerate(options):
            label = o.get("label") or (labels[i] if i < len(labels) else f"选项 {i}")
            desc = o.get("description", "")
            is_chosen = i == chosen
            marker = " ★" if is_chosen else "  "
            style = "bold green" if is_chosen else ""
            t.append(f"\n [{i}]{marker} {label}\n", style=style)
            if desc:
                t.append(f"    {desc[:60]}\n", style="dim" if not is_chosen else "green")

        self.update(t)


class ShopView(Static):
    """Display shop state."""

    DEFAULT_CSS = """
    ShopView { height: 100%; padding: 0 1; }
    """

    def update_frame(self, frame: Frame, diff: FrameDiff):
        resp = frame.response
        cards = resp.get("cards", [])
        relics = resp.get("relics", [])
        potions = resp.get("potions", [])
        removal_cost = resp.get("card_removal_cost", resp.get("card_remove_cost"))
        cmd = frame.command
        action = cmd.get("action", "")
        args = cmd.get("args", {})

        t = Text()
        t.append("╭─ 商店 ─╮\n", style="bold cyan")

        if cards:
            t.append("\n  卡牌:\n", style="bold")
            bought_idx = args.get("card_index") if action == "buy_card" else None
            for c in cards:
                ci = c.get("index", "?")
                name = c.get("name", "?")
                cost = c.get("cost", 0)
                stocked = c.get("is_stocked", True)
                sale = c.get("on_sale", False)
                is_bought = ci == bought_idx
                if not stocked:
                    t.append(f"  [{ci}]   {name} (已售)\n", style="dim strike")
                else:
                    marker = " ★" if is_bought else "  "
                    price = f"${cost}"
                    if sale:
                        price += " 特价"
                    style = "bold green" if is_bought else ""
                    t.append(f"  [{ci}]{marker} {name} {price}\n", style=style)

        if relics:
            t.append("\n  遗物:\n", style="bold")
            for r in relics:
                name = r.get("name", "?")
                cost = r.get("cost", 0)
                stocked = r.get("is_stocked", True)
                style = "dim strike" if not stocked else ""
                t.append(f"    {name} ${cost}\n", style=style)

        if potions:
            t.append("\n  药水:\n", style="bold")
            for p in potions:
                name = p.get("name", "?")
                cost = p.get("cost", 0)
                stocked = p.get("is_stocked", True)
                style = "dim strike" if not stocked else ""
                t.append(f"    {name} ${cost}\n", style=style)

        if removal_cost is not None:
            is_remove = action == "remove_card"
            style = "bold green" if is_remove else ""
            marker = " ★" if is_remove else "  "
            t.append(f"\n {marker}移除卡牌 ${removal_cost}\n", style=style)

        self.update(t)


class CardSelectView(Static):
    """Display card selection (e.g., upgrade at rest site, Seance)."""

    DEFAULT_CSS = """
    CardSelectView { height: 100%; padding: 0 1; }
    """

    def update_frame(self, frame: Frame, diff: FrameDiff):
        resp = frame.response
        cards = resp.get("cards", [])
        cmd = frame.command
        action = cmd.get("action", "")
        args = cmd.get("args", {})
        chosen = args.get("card_index") if action == "select_card" else None

        t = Text()
        t.append("╭─ 选择卡牌 ─╮\n", style="bold cyan")

        for c in cards:
            ci = c.get("index", "?")
            name = c.get("name", "?")
            cost = c.get("cost", "?")
            is_chosen = ci == chosen
            marker = " ★" if is_chosen else "  "
            style = "bold green" if is_chosen else ""
            t.append(f" [{ci}]{marker} {name}({cost})\n", style=style)

        self.update(t)


class GameOverView(Static):
    """Display game over summary."""

    DEFAULT_CSS = """
    GameOverView { height: 100%; padding: 0 1; }
    """

    def update_frame(self, frame: Frame, diff: FrameDiff):
        resp = frame.response
        victory = resp.get("victory", False)
        player = resp.get("player", {})

        t = Text()
        if victory:
            t.append("\n   ★ 胜 利 ★\n\n", style="bold green on dark_green")
        else:
            t.append("\n   ✗ 失 败 ✗\n\n", style="bold red")

        t.append(f"  角色: {player.get('name', '?')}\n")
        t.append(f"  血量: {player.get('hp', 0)}/{player.get('max_hp', 0)}\n")
        t.append(f"  金币: {player.get('gold', 0)}\n")
        t.append(f"  牌组: {player.get('deck_size', '?')} 张\n")

        deck = player.get("deck", [])
        if deck:
            t.append("\n  牌组列表:\n", style="bold")
            for c in deck:
                name = c.get("name", "?")
                upgraded = c.get("upgraded", False)
                suffix = "+" if upgraded else ""
                t.append(f"    {name}{suffix}\n", style="dim")

        relics = player.get("relics", [])
        if relics:
            t.append("\n  遗物:\n", style="bold")
            for r in relics:
                t.append(f"    {r.get('name', '?')}\n", style="cyan")

        self.update(t)


def _format_intents(intents: list) -> Text:
    t = Text()
    for i, intent in enumerate(intents):
        itype = intent.get("type", "?")
        if itype == "Attack":
            dmg = intent.get("damage", "?")
            hits = intent.get("hits", 1)
            if hits > 1:
                t.append(f"攻击 {dmg}x{hits}", style="bold red")
            else:
                t.append(f"攻击 {dmg}", style="red")
        elif itype == "Defend":
            t.append("防御", style="blue")
        elif itype == "Buff":
            t.append("增益", style="yellow")
        elif itype == "Debuff":
            t.append("减益", style="magenta")
        else:
            t.append(itype, style="dim")
        if i < len(intents) - 1:
            t.append(" + ")
    if not intents:
        t.append("?", style="dim")
    return t


def _stat_text(stats: dict | None) -> Text:
    t = Text()
    parts = []
    if not stats:
        return t
    if "damage" in stats:
        parts.append(("伤害", str(stats["damage"]), "red"))
    if "calculateddamage" in stats:
        parts.append(("伤害", str(stats["calculateddamage"]), "red"))
    if "block" in stats:
        parts.append(("格挡", str(stats["block"]), "blue"))
    if "summon" in stats:
        parts.append(("召唤", str(stats["summon"]), "magenta"))
    if "ostydamage" in stats:
        parts.append(("奥伤", str(stats["ostydamage"]), "red"))
    if "cards" in stats:
        parts.append(("抽牌", str(stats["cards"]), "cyan"))
    for i, (label, val, color) in enumerate(parts):
        if i > 0:
            t.append(" ")
        t.append(f"{label}={val}", style=color)
    return t
