import unittest

from lzu_autologin.portal import explain_login_error
from lzu_autologin.tasks import _clean_powershell_error


class ErrorFormattingTests(unittest.TestCase):
    def test_explain_login_error_for_unknown_user(self) -> None:
        message = explain_login_error({"ecode": "E2531"}, "E2531: User not found.")
        self.assertIn("用户不存在", message)
        self.assertIn("邮箱账号或域名后缀填错了", message)

    def test_clean_powershell_error_removes_clixml_wrapper(self) -> None:
        raw = (
            '#< CLIXML <Objs Version="1.1.0.1">'
            '<S S="Error">Register-ScheduledTask : Access is denied._x000D__x000A_</S>'
            '<S S="Error"> + FullyQualifiedErrorId : HRESULT 0x80070005,Register-ScheduledTask_x000D__x000A_</S>'
            "</Objs>"
        )
        cleaned = _clean_powershell_error(raw)
        self.assertIn("Access is denied.", cleaned)
        self.assertIn("0x80070005", cleaned)
        self.assertNotIn("CLIXML", cleaned)
