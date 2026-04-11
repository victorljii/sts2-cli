"""Regression tests for agent/act.py display helpers."""

import io
import unittest
from contextlib import redirect_stdout
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path


ACT_PATH = Path(__file__).resolve().parents[1] / "agent" / "act.py"


def load_act_module():
    spec = spec_from_file_location("agent_act", ACT_PATH)
    module = module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


class TestActDisplay(unittest.TestCase):
    def test_show_uses_enemy_intents_list(self):
        act = load_act_module()
        state = {
            "decision": "combat_play",
            "context": {"act": 1, "floor": 2, "room_type": "Monster"},
            "player": {"hp": 66, "max_hp": 66, "gold": 99, "block": 0},
            "energy": 1,
            "hand": [],
            "enemies": [
                {
                    "name": "毛绒伏地虫",
                    "hp": 36,
                    "max_hp": 55,
                    "block": 0,
                    "intents": [{"type": "Buff"}],
                    "intends_attack": False,
                }
            ],
        }

        buf = io.StringIO()
        with redirect_stdout(buf):
            act.show(state)

        out = buf.getvalue()
        self.assertIn("Buff", out)
        self.assertNotIn("[?]", out)
