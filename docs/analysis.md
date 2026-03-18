# 登录流程分析

这里用于记录：

- 登录页来源
- 表单字段名称
- Cookie / Session 行为
- 登录成功与失败的判定方式
- 需要定时检查的接口

## 已确认信息

- 门户地址: `http://10.10.0.166`
- 登录页: `srun_portal_pc?ac_id=2&theme=pro`
- `ac_id`: `2`
- 认证流程: `get_challenge -> srun_portal?action=login`
- 编码方式: `xEncode + custom base64 + HMAC-MD5 + SHA1 chksum`
- 校园网 SSID: `iLZU` / `LZU`
- 当前机器上的 `iLZU` 和 `LZU` profile 已存在
- 从 HAR 看，登录账号实际提交为 `username@study`

## 关键请求

1. `GET /cgi-bin/get_challenge`
2. `GET /cgi-bin/srun_portal?action=login`
3. `GET /cgi-bin/rad_user_info`

## 运行策略

- 开机登录后先检查是否已连到目标校园 Wi-Fi
- 若当前未连目标 Wi-Fi，则只在目标 SSID 可见时尝试连接
- 若门户不可达，则判定当前不在校园网环境，直接跳过
- 若已在线且账号一致，则不重复登录
