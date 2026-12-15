import unittest
from unittest.mock import patch

try:
    from agent.communication import deck_remote_control
except (ImportError, ModuleNotFoundError) as exc:
    deck_remote_control = None
    IMPORT_ERROR = exc
else:
    IMPORT_ERROR = None


@unittest.skipIf(deck_remote_control is None, f"GI runtime unavailable: {IMPORT_ERROR}")
class RemoteOperationTests(unittest.TestCase):
    def test_move_is_forwarded_to_remote_desktop(self):
        with patch.object(deck_remote_control, "send_motion") as send_motion:
            result = deck_remote_control.execute_backend_operation({
                "action": "move",
                "payload": {"dx": 12.5, "dy": -3},
            })
        send_motion.assert_called_once_with(12.5, -3.0)
        self.assertEqual(result, {"executed": "move"})

    def test_buttons_and_keys_are_forwarded(self):
        with patch.object(deck_remote_control, "send_button") as send_button:
            deck_remote_control.execute_backend_operation({
                "action": "button",
                "payload": {"button": "right", "state": 1},
            })
        send_button.assert_called_once_with("right", 1)

        with patch.object(deck_remote_control, "send_keysym") as send_keysym:
            deck_remote_control.execute_backend_operation({
                "action": "key",
                "payload": {"keysym": 0xff0d, "state": 0},
            })
        send_keysym.assert_called_once_with(0xff0d, 0)

    def test_text_sends_unicode_key_taps(self):
        with patch.object(deck_remote_control, "tap_keysym") as tap:
            result = deck_remote_control.execute_backend_operation({
                "action": "text",
                "payload": {"text": "añ"},
            })
        self.assertEqual([call.args[0] for call in tap.call_args_list], [ord("a"), 0xf1])
        self.assertEqual(result["characters"], 2)

    def test_clear_always_releases_control_key(self):
        with patch.object(deck_remote_control, "send_keysym") as send, patch.object(
            deck_remote_control, "tap_keysym", side_effect=RuntimeError("test")
        ):
            with self.assertRaisesRegex(RuntimeError, "test"):
                deck_remote_control.execute_backend_operation({"action": "clear", "payload": {}})
        self.assertIn(((0xffe3, 0),), send.call_args_list)

    def test_status_returns_system_information(self):
        result = deck_remote_control.execute_backend_operation({"action": "status", "payload": {}})
        self.assertIn("system", result)
        self.assertIn("architecture", result)
