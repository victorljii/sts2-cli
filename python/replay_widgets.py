"""Shared Textual widgets for the replay TUI: header, action panel, nav bar."""

from __future__ import annotations

from rich.text import Text
from textual.app import ComposeResult
from textual.widgets import Static

from replay_parser import (
    DECISION_LABELS,
    Frame,
    FrameDiff,
    GameLog,
    describe_action,
)


class HeaderBar(Static):
    """Top status bar showing run context, HP, gold, progress."""

    DEFAULT_CSS = """
    HeaderBar {
        dock: top;
        height: 2;
        background: $surface;
        color: $text;
        padding: 0 1;
    }
    """

    def update_frame(self, frame: Frame, log: GameLog, diff: FrameDiff):
        character = log.character()
        ctx = frame.response.get("context", {})
        player = frame.response.get("player", {})
        hp = player.get("hp", 0)
        max_hp = player.get("max_hp", 0)
        gold = player.get("gold", 0)
        floor = frame.floor
        room = frame.room_type
        act = ctx.get("act", "?")
        dec_label = DECISION_LABELS.get(frame.decision, frame.decision)

        t = Text()
        t.append(f" {character}", style="bold")
        t.append(f" │ Act{act} F{floor} {room}", style="cyan")
        t.append(f" │ {dec_label}", style="yellow")

        t.append(f" │ 血量 ")
        hp_style = "bold red" if diff.player_hp_delta < 0 else "bold green" if diff.player_hp_delta > 0 else "bold"
        t.append(f"{hp}/{max_hp}", style=hp_style)
        if diff.player_hp_delta != 0:
            sign = "+" if diff.player_hp_delta > 0 else ""
            t.append(f"({sign}{diff.player_hp_delta})", style=hp_style)

        t.append(f" │ 金币 {gold}", style="yellow")
        if diff.gold_delta != 0:
            sign = "+" if diff.gold_delta > 0 else ""
            t.append(f"({sign}{diff.gold_delta})", style="yellow")

        progress = f" │ 步骤 {frame.index + 1}/{log.total}"
        t.append(progress)
        if frame.round is not None:
            t.append(f" │ 回合 {frame.round}")

        self.update(t)


class ActionPanel(Static):
    """Right-side panel showing AI decision, alternatives, and potions."""

    DEFAULT_CSS = """
    ActionPanel {
        width: 32;
        height: 100%;
        border-left: tall $accent;
        padding: 0 1;
        overflow-y: auto;
    }
    """

    def update_frame(self, frame: Frame, log: GameLog, diff: FrameDiff):
        t = Text()
        t.append("╭─ AI 决策 ─╮\n", style="bold cyan")
        action_desc = describe_action(frame.command)
        t.append(f"  {action_desc}\n", style="bold white")

        resp = frame.response
        hand = resp.get("hand", [])
        options = resp.get("options", [])
        cards = resp.get("cards", [])

        cmd = frame.command
        action = cmd.get("action", cmd.get("cmd", ""))
        args = cmd.get("args", {})

        # Show alternatives
        if frame.decision == "combat_play" and hand:
            chosen_idx = args.get("card_index") if action == "play_card" else None
            t.append("\n╭─ 备选项 ─╮\n", style="bold cyan")
            for c in hand:
                ci = c.get("index", "?")
                name = c.get("name", "?")
                cost = c.get("cost", "?")
                stats = c.get("stats", {})
                stat_str = _format_card_stats(stats)
                marker = " ★" if ci == chosen_idx else "  "
                style = "bold green" if ci == chosen_idx else "dim"
                t.append(f" [{ci}]{marker} {name}({cost}) {stat_str}\n", style=style)

        elif frame.decision == "event_choice" and options:
            chosen = args.get("option_index") if action == "choose_option" else None
            t.append("\n╭─ 备选项 ─╮\n", style="bold cyan")
            for i, o in enumerate(options):
                label = o.get("label") or o.get("description", "")[:30] or f"选项 {i}"
                marker = " ★" if i == chosen else "  "
                style = "bold green" if i == chosen else "dim"
                t.append(f" [{i}]{marker} {label}\n", style=style)

        elif frame.decision == "card_reward" and cards:
            chosen = args.get("card_index") if action == "select_card_reward" else None
            skipped = action == "skip_card_reward"
            t.append("\n╭─ 备选项 ─╮\n", style="bold cyan")
            for c in cards:
                ci = c.get("index", "?")
                name = c.get("name", "?")
                ctype = c.get("type", "")
                marker = " ★" if ci == chosen else "  "
                style = "bold green" if ci == chosen else "dim"
                t.append(f" [{ci}]{marker} {name} ({ctype})\n", style=style)
            if skipped:
                t.append("  → 跳过\n", style="bold yellow")

        elif frame.decision == "rest_site" and options:
            chosen = args.get("option_index") if action == "choose_option" else None
            t.append("\n╭─ 备选项 ─╮\n", style="bold cyan")
            for i, o in enumerate(options):
                label = o.get("label") or f"选项 {i}"
                marker = " ★" if i == chosen else "  "
                style = "bold green" if i == chosen else "dim"
                t.append(f" [{i}]{marker} {label}\n", style=style)

        # Potions
        player = resp.get("player", {})
        potions = player.get("potions", [])
        if potions:
            t.append("\n╭─ 药水 ─╮\n", style="bold cyan")
            for i, p in enumerate(potions):
                name = p.get("name", "empty")
                if name and name != "empty":
                    t.append(f"  [{i}] {name}\n", style="magenta")

        # Relics
        relics = player.get("relics", [])
        if relics:
            t.append("\n╭─ 遗物 ─╮\n", style="bold cyan")
            for r in relics:
                t.append(f"  {r.get('name', '?')}\n", style="dim cyan")

        self.update(t)


class NavBar(Static):
    """Bottom navigation hints bar."""

    DEFAULT_CSS = """
    NavBar {
        dock: bottom;
        height: 1;
        background: $surface;
        color: $text-muted;
        padding: 0 1;
    }
    """

    def on_mount(self):
        t = Text()
        t.append(" ←→", style="bold")
        t.append(" 步进  ", style="dim")
        t.append("↑↓", style="bold")
        t.append(" 楼层  ", style="dim")
        t.append("[]", style="bold")
        t.append(" 回合  ", style="dim")
        t.append("g", style="bold")
        t.append(" 跳转  ", style="dim")
        t.append("Home/End", style="bold")
        t.append(" 首尾  ", style="dim")
        t.append("q", style="bold")
        t.append(" 退出", style="dim")
        self.update(t)


def _format_card_stats(stats: dict | None) -> str:
    parts = []
    if not stats:
        return ""
    if "damage" in stats:
        parts.append(f"伤={stats['damage']}")
    if "calculateddamage" in stats:
        parts.append(f"伤={stats['calculateddamage']}")
    if "block" in stats:
        parts.append(f"挡={stats['block']}")
    if "summon" in stats:
        parts.append(f"召={stats['summon']}")
    if "ostydamage" in stats:
        parts.append(f"奥伤={stats['ostydamage']}")
    return " ".join(parts) if parts else ""
