import unittest

from lzu_autologin.portal import build_login_artifacts, custom_base64_encode, xencode


class PortalCryptoTests(unittest.TestCase):
    def test_custom_base64_encode_matches_reference(self) -> None:
        self.assertEqual(custom_base64_encode(b"hello"), "OCubWC4=")

    def test_xencode_matches_reference_hex(self) -> None:
        self.assertEqual(xencode("hello", "world").hex(), "bb555ab502d14df680522cc4")

    def test_login_artifacts_match_reference_values(self) -> None:
        artifacts = build_login_artifacts(
            username="student@study",
            password="Passw0rd!",
            ip="172.23.210.120",
            token="0123456789abcdef",
            ac_id="2",
            enc_ver="srun_bx1",
            n="200",
            type_="1",
        )

        self.assertEqual(
            artifacts.info,
            "{SRBX1}cRJ+AB/ffMoaRDvwIY1Xg7KgX/3VFvo22r/VGPyMtLfes1lKVEh2liyUg5jI0jthgHlj8FNY6ZcyDNZTuxZ1sLj64vVwp9y5vKNv+p58Xig+M7GND9KgFxrEFw1ei3CYOKkW/VSLH5ppJFtqjpyKiS==",
        )
        self.assertEqual(artifacts.hmd5, "88dcc1b2d7d1f9ebcec852e742c1d3f7")
        self.assertEqual(artifacts.chksum, "6b2eb455c5ba4cd4e084f90c331293dec4e101d0")
