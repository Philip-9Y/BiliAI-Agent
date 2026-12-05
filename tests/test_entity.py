"""培养舱状态与权限策略测试。"""

from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from core.entity import EntityState  # noqa: E402
from core.permissions import PermissionPolicy  # noqa: E402


class EntityTest(unittest.TestCase):
    def test_emotion_state_persists(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            state = EntityState(Path(temp))
            state.observe("user", "谢谢，你做得很好")
            self.assertGreater(state.snapshot()["trust"], 0.45)
            again = EntityState(Path(temp))
            self.assertGreater(again.snapshot()["trust"], 0.45)
            again.reset()
            self.assertEqual(again.snapshot()["trust"], 0.45)

    def test_permission_defaults_to_observe(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            policy = PermissionPolicy(Path(temp))
            self.assertEqual(policy.mode, "observe")
            self.assertFalse(policy.allow("write_text_file")[0])
            self.assertTrue(policy.allow("get_screen_context")[0])
            policy.set_mode("full")
            self.assertTrue(policy.allow("write_text_file")[0])


if __name__ == "__main__":
    unittest.main()
