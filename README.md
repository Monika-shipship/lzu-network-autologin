# 自动登录 lzu 网络

这个仓库现在已经包含一套 Windows 可用的自动登录实现：

- 开机登录后自动尝试连接 `iLZU` / `LZU`
- 检测到 `10.10.0.166` 门户可达时，自动执行深澜登录
- 本地配置里的密码使用 Windows DPAPI 加密保存，不以明文写入仓库
- 可通过计划任务在每次登录 Windows 后自动运行

## 当前结构

- `src/lzu_autologin/`: 主程序
- `tests/`: 单元测试
- `docs/`: 接口分析、抓包结论、开发笔记
- `config/`: 示例配置和本地加密配置
- `scripts/`: Windows 启动与计划任务脚本

## 建议开发方式

1. 先运行一次 `scripts/setup.ps1`
2. 按提示输入学号、域名和密码
3. 脚本会写入 `config/settings.local.json`，并注册开机登录后的计划任务
4. 之后也可以手动执行 `scripts/run-autologin.ps1` 进行调试

## 配置约定

- 参考 `config/settings.example.json`
- 实际本地配置写入 `config/settings.local.json`
- `settings.local.json` 已被 `.gitignore` 忽略
- `password_protected` 字段使用当前 Windows 用户上下文加密

## 主要命令

- 首次配置：`powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1`
- 手动执行一次：`powershell -ExecutionPolicy Bypass -File .\scripts\run-autologin.ps1`
- 打开详细日志执行：`powershell -ExecutionPolicy Bypass -File .\scripts\run-autologin.ps1 -VerboseLog`
- 查看状态：`$env:PYTHONPATH="$PWD\src"; py -3 -m lzu_autologin status`
- 删除计划任务：`powershell -ExecutionPolicy Bypass -File .\scripts\remove-task.ps1`

## 说明

- 当前实现基于你的抓包结论：`ac_id=2`、门户地址 `10.10.0.166`、深澜 `get_challenge -> srun_portal` 流程
- 脚本不会在门户不可达时强行报错，离开学校网络后它会直接跳过
- 默认不会从其他正在使用的 Wi-Fi 强切到校园网，除非本地配置里显式打开 `force_switch_wifi`
- 运行日志写入 `logs/lzu-autologin.log`

## 首次配置

请在仓库根目录执行：

`powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1`

这个命令会完成两件事：

1. 调用 `lzu_autologin configure` 生成本地加密配置 `config/settings.local.json`
2. 自动创建 Windows 计划任务 `LZU Auto Login`

计划任务实际执行的脚本是：

`powershell.exe -NoProfile -ExecutionPolicy Bypass -File "<仓库路径>\scripts\run-autologin.ps1"`

它的触发条件是：

- 当前用户登录 Windows 时自动运行一次

## 域名说明

- 默认域名就是 `@study`
- 按目前两次 HAR 抓包结果，浏览器真实提交给门户的用户名都是 `学号@study`
- 因此在 `setup.ps1` 提示 `Domain [@study]:` 时，直接按回车即可
- 除非你后续重新抓包并确认真实登录请求已经改成别的后缀，否则不要改成 `@elearning` 或 `@lzu.edu.cn`

## 隐私说明

- 抓包文件、保存页面等敏感原始材料不再纳入 git 管理
- 仓库默认忽略 `*.har`、`*.htm`、`*.html`
- 如果你需要保留这些材料，请单独放在仓库外部的本地目录中
