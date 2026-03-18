import unittest

from lzu_autologin.wifi import WifiManager


class WifiOutputDecodingTests(unittest.TestCase):
    def test_decode_netsh_output_handles_utf16le(self) -> None:
        text = (
            "Name                   : WLAN\r\n"
            "State                  : connected\r\n"
            "SSID                   : iLZU\r\n"
            "Profile                : iLZU\r\n"
        )
        decoded = WifiManager._decode_netsh_output(text.encode("utf-16le"))
        self.assertIn("State                  : connected", decoded)

    def test_decode_netsh_output_handles_utf8(self) -> None:
        text = "All User Profile     : iLZU\r\nAll User Profile     : LZU\r\n"
        decoded = WifiManager._decode_netsh_output(text.encode("utf-8"))
        self.assertIn("All User Profile     : iLZU", decoded)
