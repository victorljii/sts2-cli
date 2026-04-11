"""Parse HTTP Bridge JSONL logs into navigable Frame sequences."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Frame:
    index: int
    step: int
    timestamp: str
    command: dict
    response: dict
    decision: str
    floor: int
    room_type: str
    round: int | None
    elapsed_ms: int


@dataclass
class FrameDiff:
    """Delta between two consecutive frames."""
    player_hp_delta: int = 0
    player_block_delta: int = 0
    energy_delta: int = 0
    gold_delta: int = 0
    enemy_hp_deltas: dict[int, int] = field(default_factory=dict)
    enemies_killed: list[str] = field(default_factory=list)


DECISION_LABELS: dict[str, str] = {
    "combat_play": "战斗出牌",
    "map_select": "地图选择",
    "card_reward": "卡牌奖励",
    "event_choice": "事件选择",
    "rest_site": "休息站",
    "shop": "商店",
    "card_select": "卡牌选择",
    "bundle_select": "卡包选择",
    "treasure": "宝箱",
    "game_over": "游戏结束",
}

ACTION_LABELS: dict[str, str] = {
    "play_card": "出牌",
    "end_turn": "结束回合",
    "choose_option": "选择选项",
    "select_card_reward": "选卡",
    "skip_card_reward": "跳过",
    "select_map_node": "选择节点",
    "buy_card": "购买卡牌",
    "buy_relic": "购买遗物",
    "buy_potion": "购买药水",
    "remove_card": "移除卡牌",
    "leave_shop": "离开商店",
    "use_potion": "使用药水",
    "select_card": "选择卡牌",
    "skip_select": "跳过选择",
    "select_bundle": "选卡包",
    "start_run": "开始游戏",
}


class GameLog:
    """Parsed game log with indexed navigation."""

    def __init__(self, frames: list[Frame]):
        self.frames = frames
        self.floor_index: dict[int, int] = {}
        self.round_index: dict[tuple[int, int], int] = {}
        self.decision_index: dict[str, list[int]] = {}
        self._build_indices()

    @property
    def total(self) -> int:
        return len(self.frames)

    def _build_indices(self):
        for f in self.frames:
            if f.floor not in self.floor_index:
                self.floor_index[f.floor] = f.index
            if f.round is not None:
                key = (f.floor, f.round)
                if key not in self.round_index:
                    self.round_index[key] = f.index
            self.decision_index.setdefault(f.decision, []).append(f.index)

    def diff(self, cur_idx: int) -> FrameDiff:
        """Compute state diff between frame at cur_idx and previous frame."""
        d = FrameDiff()
        if cur_idx <= 0 or cur_idx >= self.total:
            return d
        cur = self.frames[cur_idx].response
        prev = self.frames[cur_idx - 1].response
        cp = cur.get("player", {})
        pp = prev.get("player", {})
        d.player_hp_delta = cp.get("hp", 0) - pp.get("hp", 0)
        d.player_block_delta = cp.get("block", 0) - pp.get("block", 0)
        d.gold_delta = cp.get("gold", 0) - pp.get("gold", 0)
        d.energy_delta = cur.get("energy", 0) - prev.get("energy", 0)

        prev_enemies = {e["index"]: e for e in prev.get("enemies", [])}
        cur_enemies = {e["index"]: e for e in cur.get("enemies", [])}
        for idx, pe in prev_enemies.items():
            if idx in cur_enemies:
                delta = cur_enemies[idx]["hp"] - pe["hp"]
                if delta != 0:
                    d.enemy_hp_deltas[idx] = delta
            else:
                d.enemies_killed.append(pe.get("name", f"E{idx}"))
        return d

    def floor_at(self, idx: int) -> int:
        return self.frames[idx].floor if 0 <= idx < self.total else 0

    def next_floor_idx(self, cur_idx: int) -> int | None:
        cur_floor = self.floor_at(cur_idx)
        floors = sorted(self.floor_index.keys())
        for fl in floors:
            if fl > cur_floor:
                return self.floor_index[fl]
        return None

    def prev_floor_idx(self, cur_idx: int) -> int | None:
        cur_floor = self.floor_at(cur_idx)
        floors = sorted(self.floor_index.keys(), reverse=True)
        for fl in floors:
            if fl < cur_floor:
                return self.floor_index[fl]
        return None

    def next_round_idx(self, cur_idx: int) -> int | None:
        f = self.frames[cur_idx]
        if f.round is not None:
            key = (f.floor, f.round + 1)
            if key in self.round_index:
                return self.round_index[key]
        return self.next_floor_idx(cur_idx)

    def prev_round_idx(self, cur_idx: int) -> int | None:
        f = self.frames[cur_idx]
        if f.round is not None and f.round > 1:
            key = (f.floor, f.round - 1)
            if key in self.round_index:
                return self.round_index[key]
        return self.prev_floor_idx(cur_idx)

    def character(self) -> str:
        if self.frames:
            p = self.frames[0].response.get("player", {})
            return p.get("name", "Unknown")
        return "Unknown"

    def boss_name(self) -> str:
        if self.frames:
            ctx = self.frames[0].response.get("context", {})
            boss = ctx.get("boss", {})
            return boss.get("name", "")
        return ""

    def is_victory(self) -> bool | None:
        for f in reversed(self.frames):
            if f.decision == "game_over":
                return f.response.get("victory", False)
        return None


def load(path: str | Path) -> GameLog:
    """Load a JSONL log file into a GameLog."""
    path = Path(path)
    frames: list[Frame] = []
    idx = 0
    with path.open() as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                entry = json.loads(line)
            except json.JSONDecodeError:
                continue

            resp = entry.get("response", {})
            decision = resp.get("decision") or entry.get("decision", "")
            if not decision:
                continue
            resp_type = resp.get("type", "")
            if resp_type not in ("decision",):
                continue

            ctx = resp.get("context", {})
            frame = Frame(
                index=idx,
                step=entry.get("step", 0),
                timestamp=entry.get("timestamp", ""),
                command=entry.get("command", {}),
                response=resp,
                decision=decision,
                floor=ctx.get("floor", 0),
                room_type=ctx.get("room_type", ""),
                round=resp.get("round"),
                elapsed_ms=entry.get("elapsed_ms", 0),
            )
            frames.append(frame)
            idx += 1

    return GameLog(frames)


def describe_action(command: dict) -> str:
    """Translate a command dict into a human-readable Chinese description."""
    action = command.get("action", command.get("cmd", ""))
    label = ACTION_LABELS.get(action, action)
    args = command.get("args", {})

    if action == "play_card":
        card_idx = args.get("card_index", "?")
        target = args.get("target_index")
        s = f"{label} [{card_idx}]"
        if target is not None:
            s += f" → E{target}"
        return s
    elif action == "choose_option":
        return f"{label} [{args.get('option_index', '?')}]"
    elif action == "select_card_reward":
        return f"{label} [{args.get('card_index', '?')}]"
    elif action == "skip_card_reward":
        return label
    elif action == "select_map_node":
        return f"{label} ({args.get('col', '?')},{args.get('row', '?')})"
    elif action == "buy_card":
        return f"{label} [{args.get('card_index', '?')}]"
    elif action == "remove_card":
        return label
    elif action == "select_card":
        return f"{label} [{args.get('card_index', '?')}]"
    elif action == "use_potion":
        pi = args.get("potion_index", "?")
        t = args.get("target_index")
        s = f"{label} [{pi}]"
        if t is not None:
            s += f" → E{t}"
        return s
    elif action == "end_turn":
        return label
    elif action == "start_run":
        char = command.get("character", "?")
        return f"{label} ({char})"
    else:
        return label or str(command)[:40]
