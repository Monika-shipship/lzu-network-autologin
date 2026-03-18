import unittest

from lzu_autologin.portal import explain_login_success


class PortalMessageTests(unittest.TestCase):
    def test_explain_login_success_for_login_ok(self) -> None:
        message = explain_login_success({"suc_msg": "login_ok"}, "login_ok")
        self.assertEqual(message, "登录成功。")
