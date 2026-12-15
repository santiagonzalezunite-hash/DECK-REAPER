import unittest

from ai.integrations.provider import DisabledProvider


class DisabledProviderTests(unittest.TestCase):
    def test_disabled_provider_does_not_execute_actions(self):
        provider = DisabledProvider()
        result = provider.interpret("mostrar estado", ["status"])
        self.assertEqual(result["status"], "disabled")
        self.assertEqual(result["allowed_capabilities"], ["status"])
