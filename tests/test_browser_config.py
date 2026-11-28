from __future__ import annotations

import unittest

import otj_log


class BrowserConfigTests(unittest.TestCase):
    def test_browser_connection_urls_use_separate_ports(self) -> None:
        self.assertEqual(
            otj_log.browser_cdp_url("brave"), "http://127.0.0.1:9222"
        )
        self.assertEqual(
            otj_log.browser_cdp_url("edge"), "http://127.0.0.1:9223"
        )

    def test_unsupported_browser_is_rejected(self) -> None:
        with self.assertRaisesRegex(ValueError, "unsupported browser"):
            otj_log.browser_cdp_url("firefox")


if __name__ == "__main__":
    unittest.main()
