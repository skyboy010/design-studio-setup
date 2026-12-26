---
name: design-studio-setup
description: 在 Windows 上为 Codex 及其他 MCP 客户端部署、检查、验收或移除本机设计工作站 MCP，连接 Blender、3ds Max、V-Ray、Corona、SketchUp、After Effects 和 AutoCAD；适用于新电脑迁移与按需安装。
---

# Windows 设计工作站部署 (v1.2.0)

此技能部署自带的 design_studio 批处理服务，不是桌面遥控插件。仅操作用户明确要求的本机环境；不下载、授权或破解商业软件。完整命令、路径覆盖、恢复和验收标准见 references/usage.md。

1. 以本文件所在目录为工作目录。检查 64 位 Python 3.12+、Codex（或其他 MCP 客户端）、本机应用和安装目的地。运行 `py -3.12 -I -B -X utf8 scripts/setup_studio.py scan`（如无 `py` 启动器则用 `python` 或 Python 3.12+ 完整路径）。只读；此时不要打开软件。只看安装登记和固定本地盘路径，不搜索用户图纸或配置中的密钥。
2. 说明选择的程序、未发现项、写入目录和将追加的 MCP 名称。多版本或自定义路径用 --set；不要把用户工程当模板。已有服务先用 check，不覆盖配置。没有要求安装时只报告。安装前确保脚本来源可信、目标版本和用户授权明确。
3. 运行 `py -3.12 -I -B -X utf8 scripts/setup_studio.py install --skills`；如仅需服务则省略 --skills。路径不默认指向项目目录。安装到自定义位置时所有后续命令带同一个 --root。可用 --skills-dir 指定六个工作技能的目标目录；非 Codex 客户端（Claude Code / Cursor / Antigravity）可加 --no-codex，改用生成的 deploy/mcp-config.json 并配合 check --no-codex 做独立握手校验。执行 check，确认真实 MCP 握手和六个工具。提醒在新对话载入工具。
4. 按用户指定目标串行运行 test --target，避免为单项检查启动全部宿主。ae 要求先由本人退出已有 AE；渲染器必须已安装到选定的 Max 并有许可。不要替用户处理登录、恢复、付费或安全授权，不结束已有进程，不修改偏好。超时先检查原作业，不自动重发。只把实际工程、回读与预览验收通过的项目称为已打通。
5. 报告实际安装路径、配置备份、可编辑工程和回执。不要将演示样片说成正式成片，不把文件检查视作许可验证。若需移除，使用 remove 并保留工程；手工停用个人技能按手册操作。

日常调用：studio_status 查环境，run_example(host) 生成独立小样，render_check(renderer) 做 Chaos 引擎小样，inspect_script 和 run_batch 校验并运行已审阅的本地脚本，job_result 复核作业。任务脚本有当前用户权限；不能运行不受信任的下载代码。重复任务用本机脚本，先小样再全量。
