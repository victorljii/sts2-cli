#!/usr/bin/env python3
"""STS2 Game Replay TUI — visualize a game log step by step."""

from __future__ import annotations

import sys
from pathlib import Path

from textual.app import App, ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical
from textual.screen import ModalScreen
from textual.widgets import Input, Static

import replay_parser as parser
from replay_widgets import HeaderBar, ActionPanel, NavBar
from replay_views import (
    CombatView,
    MapView,
    EventView,
    CardRewardView,
    RestSiteView,
    ShopView,
    CardSelectView,
    GameOverView,
)

DECISION_VIEW_MAP: dict[str, str] = {
    "combat_play": "view_combat",
    "map_select": "view_map",
    "event_choice": "view_event",
    "card_reward": "view_card_reward",
    "rest_site": "view_rest_site",
    "shop": "view_shop",
    "card_select": "view_card_select",
    "bundle_select": "view_card_reward",
    "treasure": "view_event",
    "game_over": "view_game_over",
}


class GotoScreen(ModalScreen[int | None]):
    """Modal dialog to jump to a specific step."""

    BINDINGS = [Binding("escape", "dismiss_modal", "取消")]

    DEFAULT_CSS = """
    GotoScreen {
        align: center middle;
    }
    #goto_container {
        width: 40;
        height: 7;
        border: thick $accent;
        background: $surface;
        padding: 1 2;
    }
    #goto_label {
        height: 1;
        margin-bottom: 1;
    }
    """

    def __init__(self, total: int):
        super().__init__()
        self.total = total

    def compose(self) -> ComposeResult:
        with Vertical(id="goto_container"):
            yield Static(f"输入步骤号 (1-{self.total}):", id="goto_label")
            yield Input(placeholder="步骤号...", id="goto_input")

    def on_mount(self):
        self.query_one("#goto_input", Input).focus()

    def on_input_submitted(self, event: Input.Submitted):
        try:
            val = int(event.value)
            if 1 <= val <= self.total:
                self.dismiss(val - 1)
            else:
                self.dismiss(None)
        except ValueError:
            self.dismiss(None)

    def action_dismiss_modal(self):
        self.dismiss(None)


class ReplayApp(App):
    """Main TUI application for game log replay."""

    TITLE = "STS2 回放"

    CSS = """
    #main_area {
        height: 1fr;
    }
    #main_view_container {
        width: 1fr;
        height: 100%;
        overflow-y: auto;
    }
    .view_hidden {
        display: none;
    }
    """

    BINDINGS = [
        Binding("right,l", "next_step", "下一步", priority=True),
        Binding("left,h", "prev_step", "上一步", priority=True),
        Binding("down,j", "next_floor", "下一楼", priority=True),
        Binding("up,k", "prev_floor", "上一楼", priority=True),
        Binding("bracketright", "next_round", "下一回合", priority=True),
        Binding("bracketleft", "prev_round", "上一回合", priority=True),
        Binding("g", "goto", "跳转", priority=True),
        Binding("home", "first", "首步", priority=True),
        Binding("end", "last", "末步", priority=True),
        Binding("q", "quit", "退出", priority=True),
    ]

    def __init__(self, log_path: str):
        super().__init__()
        self.game_log = parser.load(log_path)
        self.cursor = 0
        self._current_view_type: str = ""

    def compose(self) -> ComposeResult:
        yield HeaderBar(id="header")
        with Horizontal(id="main_area"):
            with Vertical(id="main_view_container"):
                yield CombatView(id="view_combat", classes="view_hidden")
                yield MapView(id="view_map", classes="view_hidden")
                yield EventView(id="view_event", classes="view_hidden")
                yield CardRewardView(id="view_card_reward", classes="view_hidden")
                yield RestSiteView(id="view_rest_site", classes="view_hidden")
                yield ShopView(id="view_shop", classes="view_hidden")
                yield CardSelectView(id="view_card_select", classes="view_hidden")
                yield GameOverView(id="view_game_over", classes="view_hidden")
            yield ActionPanel(id="action_panel")
        yield NavBar(id="navbar")

    def on_mount(self):
        if self.game_log.total == 0:
            return
        self._render_frame()

    def _render_frame(self):
        frame = self.game_log.frames[self.cursor]
        diff = self.game_log.diff(self.cursor)

        self.query_one(HeaderBar).update_frame(frame, self.game_log, diff)
        self.query_one(ActionPanel).update_frame(frame, self.game_log, diff)

        decision = frame.decision
        target_id = DECISION_VIEW_MAP.get(decision, "view_event")

        if self._current_view_type != target_id:
            if self._current_view_type:
                old = self.query_one(f"#{self._current_view_type}")
                old.add_class("view_hidden")
            new_view = self.query_one(f"#{target_id}")
            new_view.remove_class("view_hidden")
            self._current_view_type = target_id

        view = self.query_one(f"#{target_id}")
        view.update_frame(frame, diff)

        self.sub_title = f"步骤 {self.cursor + 1}/{self.game_log.total}"

    def _goto(self, idx: int):
        if 0 <= idx < self.game_log.total:
            self.cursor = idx
            self._render_frame()

    def action_next_step(self):
        self._goto(self.cursor + 1)

    def action_prev_step(self):
        self._goto(self.cursor - 1)

    def action_next_floor(self):
        idx = self.game_log.next_floor_idx(self.cursor)
        if idx is not None:
            self._goto(idx)

    def action_prev_floor(self):
        idx = self.game_log.prev_floor_idx(self.cursor)
        if idx is not None:
            self._goto(idx)

    def action_next_round(self):
        idx = self.game_log.next_round_idx(self.cursor)
        if idx is not None:
            self._goto(idx)

    def action_prev_round(self):
        idx = self.game_log.prev_round_idx(self.cursor)
        if idx is not None:
            self._goto(idx)

    def action_goto(self):
        def _on_result(result: int | None):
            if result is not None:
                self._goto(result)
        self.push_screen(GotoScreen(self.game_log.total), _on_result)

    def action_first(self):
        self._goto(0)

    def action_last(self):
        self._goto(self.game_log.total - 1)


def main():
    if len(sys.argv) < 2:
        print("用法: python3 replay.py <log_file.jsonl>")
        print("示例: python3 replay.py logs/7499574b5613d2db/7499574b5613d2db_20260407_105335.jsonl")
        sys.exit(1)

    log_path = sys.argv[1]
    if not Path(log_path).exists():
        print(f"文件不存在: {log_path}")
        sys.exit(1)

    app = ReplayApp(log_path)
    app.run()


if __name__ == "__main__":
    main()
