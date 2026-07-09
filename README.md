# 兰州大学校园网自动登录工具

这是一个给 Windows 用户准备的校园网自动登录工具，目标是尽量做到：

- 普通用户双击 `exe` 就能使用
- 需要时自动连接 `iLZU` / `LZU`
- 检测到门户 `10.10.0.166` 可达时自动执行深澜登录
- 本地密码使用 Windows DPAPI 加密保存，不以明文形式写入配置文件
- 可以安装为 Windows 开机登录后自动执行

## 小白版快速开始

如果你只是想“装好就用”，看这一节就够了。

### 1. 下载试用包后怎么用

解压发布包后，你会看到至少这两个文件：

- `lzu-autologin.exe`
- `README-trial.txt`

最简单的方式：

1. 双击 `lzu-autologin.exe`
2. 程序会打开一个中文菜单
3. 第一次使用，请选择：
   `1. 首次设置（推荐）：保存账号密码、安装开机自动登录、立即执行一次`

### 2. 首次设置时要注意什么

- 账号：这里填写学校邮箱账号，例如 `xiaoming2025`
- 域名后缀：默认 `@study` 一般不用改，大多数情况下直接回车即可
- 密码：通常就是邮箱/个人工作台密码
- Wi-Fi 名称：默认 `iLZU,LZU` 通常就是对的，大多数情况下直接回车即可
- 密码输入时，屏幕上不会显示任何字符，这是正常现象，不是卡住了，输入完直接按回车即可

### 3. 首次设置完成后会发生什么

首次设置流程会尝试做三件事：

1. 保存本机配置
2. 安装“开机自动登录”任务
3. 立即执行一次自动登录

如果你选择的是“首次设置”，程序会先检测当前是不是管理员模式。

- 如果不是管理员模式，程序会先提醒你退出，然后右键使用“管理员身份运行”后再回来
- 因为不开管理员模式的话，“安装开机自动登录任务”这一步大概率会失败
- 如果你现在只是想先保存邮箱账号和密码，也可以继续，但开机任务可能暂时装不上

### 4. 平时怎么用

如果已经设置过了，之后常用的就是这几个菜单项：

- `3. 立即执行一次自动登录（显示详细日志）`
- `4. 查看当前在线状态（显示详细日志）`
- `5. 删除开机自动登录任务`

每次手动登录成功后，建议再打开 `http://10.10.0.166` 看一眼当前在线状态，确认门户显示正常。

### 5. 日志和配置文件在哪里

默认位置：

- 配置文件：`%LOCALAPPDATA%\LZU Auto Login\config\settings.local.json`
- 日志文件：`%LOCALAPPDATA%\LZU Auto Login\logs\lzu-autologin.log`

如果你以前在源码目录里跑过旧版本，程序也可能继续复用旧路径：

- `config/settings.local.json`
- `logs/lzu-autologin.log`

### 6. 什么时候看日志

遇到这些情况时，优先看日志文件：

- 明明在学校里，但没有自动登录
- 提示门户不可达
- 提示 Wi-Fi 没连上
- 提示已经在线，但你觉得状态不对

## 菜单说明

`lzu-autologin.exe` 无参数启动时会直接进入中文菜单。

当前菜单项如下：

1. 首次设置（推荐）：保存账号密码、安装开机自动登录、立即执行一次
2. 修改账号密码或校园网名称
3. 立即执行一次自动登录（显示详细日志）
4. 查看当前在线状态（显示详细日志）
5. 删除开机自动登录任务
6. 查看配置文件和日志文件位置
0. 退出

## 域名说明

这个点很重要。

- 默认域名就是 `@study`
- 按当前抓包结论，浏览器真实提交给门户的用户名格式是 `账号@study`
- 因此首次设置时，如果看到域名默认值是 `@study`，一般直接回车即可
- 除非后续重新抓包确认真实登录请求已经变化，否则不要改成 `@elearning` 或 `@lzu.edu.cn`

## 隐私与安全

这个项目刻意避免把你的敏感信息放进仓库或发布包：

- 本地密码使用 Windows DPAPI 加密保存
- 仓库默认忽略本地配置文件
- 仓库默认忽略日志文件
- 仓库默认忽略 `*.har`、`*.htm`、`*.html`
- 发布 zip 只包含 `exe` 和试用说明，不包含你的本地配置和日志

使用时也请注意：

- 不要把 `settings.local.json` 发到公开仓库或公开群聊
- 不要把 `logs/lzu-autologin.log` 发到公开仓库或公开群聊
- 抓包文件、网页登录页面保存文件，也不要放到公开仓库里

## 适合普通用户的使用方式

如果你已经拿到打包好的 `exe`，推荐只使用以下方式：

1. 双击 `lzu-autologin.exe`
2. 选择中文菜单里的对应选项
3. 遇到问题时看日志文件

不需要安装 Python，也不需要手动配置 `PYTHONPATH`。

## 命令行方式

如果你更习惯命令行，也可以直接执行这些命令。

### exe 模式

- 打开中文菜单：`.\lzu-autologin.exe`
- 配置账号：`.\lzu-autologin.exe configure`
- 手动运行一次并显示详细日志：`.\lzu-autologin.exe run --verbose`
- 查看当前状态：`.\lzu-autologin.exe status --verbose`
- 安装开机自动登录任务：`.\lzu-autologin.exe install-task`
- 删除开机自动登录任务：`.\lzu-autologin.exe remove-task`

### 源码模式

- 首次配置：`powershell -ExecutionPolicy Bypass -File .\scripts\setup.ps1`
- 手动执行一次：`powershell -ExecutionPolicy Bypass -File .\scripts\run-autologin.ps1`
- 打开详细日志执行：`powershell -ExecutionPolicy Bypass -File .\scripts\run-autologin.ps1 -VerboseLog`
- 查看状态：`py -3 .\launcher.py status`
- 删除计划任务：`powershell -ExecutionPolicy Bypass -File .\scripts\remove-task.ps1`
- 直接构建 exe：`powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1`

## 当前配置约定

- 门户地址：`http://10.10.0.166`
- `ac_id=1`
- 编码版本：`srun_bx1`
- `n=200`
- `type=1`
- 默认 Wi-Fi：`iLZU`、`LZU`
- 默认登录检查次数：`5`

## 当前仓库结构

- `src/lzu_autologin/`: 主程序
- `scripts/`: Windows 脚本
- `config/`: 示例配置
- `tests/`: 单元测试
- `docs/`: 抓包分析和架构说明

## 打包说明

在仓库根目录执行：

`powershell -ExecutionPolicy Bypass -File .\scripts\build.ps1`

这个脚本会做四件事：

1. 安装本项目的构建依赖 `.[build]`
2. 通过 `PyInstaller` 生成单文件 `dist\lzu-autologin.exe`
3. 复制中文试用说明到 `dist\README-trial.txt`
4. 生成发布包 `dist\lzu-autologin-v0.1.1-windows-x64.zip`

## 测试

在仓库根目录执行：

`py -3 -m unittest discover -s tests -v`

## 给开发者的补充说明

- 新安装默认写入 `%LOCALAPPDATA%\LZU Auto Login\config\settings.local.json`
- 如果源码仓库里已经存在旧的 `config/settings.local.json`，CLI 会继续优先复用它
- 新安装默认日志写入 `%LOCALAPPDATA%\LZU Auto Login\logs\lzu-autologin.log`
- 如果源码仓库里已经存在旧的 `logs/lzu-autologin.log`，CLI 会继续优先复用它
- 默认不会从其他正在使用的 Wi-Fi 强切到校园网，除非显式启用 `force_switch_wifi`
