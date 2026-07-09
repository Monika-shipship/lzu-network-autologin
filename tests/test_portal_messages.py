import logging
import unittest

from lzu_autologin.config import AppConfig
from lzu_autologin.portal import OnlineStatus, PortalClient, explain_login_success


class PortalMessageTests(unittest.TestCase):
    def test_explain_login_success_for_login_ok(self) -> None:
        message = explain_login_success({"suc_msg": "login_ok"}, "login_ok")
        self.assertEqual(message, "登录成功。")

    def test_describe_status_includes_domain_and_plan(self) -> None:
        status = OnlineStatus(
            online=True,
            username="student@study",
            ip="172.21.75.141",
            raw={
                "domain": "study",
                "billing_name": "学生学习免计",
                "products_name": "学生办公",
                "online_device_total": "3",
            },
        )

        message = PortalClient.describe_status(status)

        self.assertIn("账号=student@study", message)
        self.assertIn("domain=study", message)
        self.assertIn("计费=学生学习免计", message)
        self.assertIn("套餐=学生办公", message)

    def test_get_challenge_sends_ac_id(self) -> None:
        config = AppConfig.create(username="student", password="Passw0rd!")
        client = RecordingPortalClient(config)

        challenge = client.get_challenge("student@study", "172.21.75.141")

        self.assertEqual(challenge.token, "token")
        self.assertEqual(challenge.ip, "172.21.75.141")
        self.assertEqual(client.last_path, "/cgi-bin/get_challenge")
        self.assertEqual(client.last_params["ac_id"], "1")
        self.assertEqual(client.last_params["username"], "student@study")


class RecordingPortalClient(PortalClient):
    def __init__(self, config: AppConfig) -> None:
        super().__init__(config, logger=logging.getLogger("test"))
        self.last_path = ""
        self.last_params: dict[str, str] = {}

    def _request_jsonp(self, path: str, params: dict[str, str]) -> dict:
        self.last_path = path
        self.last_params = params
        return {"challenge": "token", "client_ip": "172.21.75.141"}
