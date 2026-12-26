# 安装和使用 1.2.0

## 获取方式（GitHub 或离线包）
- **通过 `npx skills` 从 GitHub 安装**：
  ~~~powershell
  npx --yes skills add https://github.com/skyboy010/design-studio-setup -g -a codex --copy -y
  ~~~
  也可以加 `-p` 仅安装到当前项目，或使用 `-l` 列出仓库内的技能。
- **通过 `git clone`**：仓库根目录已配置 `.gitattributes`（强制 LF 换行），在 Windows `core.autocrlf=true` 下检出也可通过 `manifest.json` 校验。
- **通过离线压缩包**：只分享压缩包与附带的 SHA-256 校验值。解压到普通本地目录，不以管理员身份运行。不要复制原机工作目录、用户配置、登录信息或软件二进制。可以把解压后的 `design-studio-setup` 整个目录放到 `%USERPROFILE%\.agents\skills\` 下，再在 Codex 新对话说「用 $design-studio-setup 检查并部署本机可用设计软件，先告诉我会改哪些内容」。

要求 Windows x64、64 位 Python 3.12 或更高版本。主程序仅用标准库，不需要 pip、Node、uv 或 Git。宿主必须已自行安装、授权，并由用户完成首次启动。如果 `py` 不存在，可用 `python` 或可信 Python 3.12+ 的完整路径替换 `py -3.12`。`deploy\Studio.ps1` 会自动解析 64 位 Python 3.12+。安装器不向公网下载代码。`manifest.json` 用于检测包内文件是否改变，不是发布者数字签名。不要用来运行来源不明的包。

## 先只读扫描
在含 `SKILL.md` 的目录打开 PowerShell：
~~~powershell
$tool = '.\scripts\setup_studio.py'
py -3.12 -I -B -X utf8 $tool scan
~~~
扫描会自动探测所有本地固定磁盘（跳过网络盘/光驱/U盘）上的 `Program Files`、`Program Files (x86)` 与注册表全版本子键，并给出 `selected` 和 `candidates`。确认 `selected` 中每个路径。空字符串表示未选中；可以只安装部分软件。发现不止一个版本时优先匹配已验收的版本或留空。手动选择用 `--set`，例如 `--set 'max=D:\Autodesk\3ds Max 2024\3dsmax.exe'`；设为空可跳过。可选键为 `blender`、`max`、`sketchup`、`ae`、`autocad`、`autocad_template`。`ae` 填 `AfterFX.exe`，`autocad` 填 `accoreconsole.exe`，模板必须是可信的新建公制 DWT（默认优先 `%LOCALAPPDATA%` 下的 `acadiso.dwt`，回退到安装目录 `UserDataCache`），不用用户原图。

## 部署
~~~powershell
py -3.12 -I -B -X utf8 $tool install --skills
py -3.12 -I -B -X utf8 $tool check
codex mcp get design_studio
~~~
- 默认工作站为 `%LOCALAPPDATA%\DesignStudio`。自定义目录用 `--root 'D:\DesignStudio'`，每条命令都带同一参数。安装时也要带上 `scan` 中使用的 `--set`。已有目录或同名服务会停止，不静默覆盖。
- `--skills` 额外复制六个工作技能到 `%USERPROFILE%\.agents\skills`；可用 `--skills-dir 'D:\MySkills'` 指定目标目录。同名冲突时请先核对。
- `--no-codex` 跳过修改 Codex 的 `config.toml`，仍会在工作站 `deploy\` 下生成 `config.toml` 和标准 JSON 格式的 `mcp-config.json`（可直接合入 Claude Code、Cursor、Antigravity 等支持 stdio MCP 的客户端）。配合 `check --no-codex` 或 `test --no-codex --target <host>` 可脱离 Codex 配置独立校验。
- 工作站根目录有独立 `AGENTS.md`，不会改其他项目。用户配置在 `CODEX_HOME` 或 `%USERPROFILE%\.codex`，修改前备份在其 `design-studio-backups`，含私有信息，勿分享。旧对话没有新工具时新开对话或重启 Codex。

## 实机检查
只运行需要的目标，下列命令实际创建新作业；不建议一次并发启动。主机参考验收版本：Blender 5.3.1、3ds Max 2024、V-Ray 6 Update 1.1、Corona 12 Update 1、SketchUp 2024、AE 24.6.2、AutoCAD 2022。其他机器、插件和版本需复测；AE 适配器支持 22.x+（参考验收 24.x）。
~~~powershell
py -3.12 -I -B -X utf8 $tool test --target blender
py -3.12 -I -B -X utf8 $tool test --target sketchup
py -3.12 -I -B -X utf8 $tool test --target autocad
py -3.12 -I -B -X utf8 $tool test --target max
py -3.12 -I -B -X utf8 $tool test --target vray
py -3.12 -I -B -X utf8 $tool test --target corona
py -3.12 -I -B -X utf8 $tool test --target ae
~~~
- Blender：`Orbit.blend`、摄影机动画、静帧，不渲完整影片。
- SketchUp：使用本机 `SketchUpAPI.dll` 新建箱体，生成 `design.skp`，重开统计组、面、边、材质和单位。Ruby 模式支持多语言及回退模板搜索，但受启动页影响，未承诺可用。
- AutoCAD：新建 `plan.dwg`，再用 Core Console 重开，逐个核对句柄对应的图层、实体与尺寸；自动识别控制台 UTF-16-LE / UTF-8 输出。仅限毫米平面中的线、矩形和圆。SVG 是示意图。
- Max：独立 `3dsmax.exe`，勿操作自动启动的临时窗口。一般样例使用扫描线。V-Ray 和 Corona 为 Max 内的独立引擎测试，各自保存和重开 `.max`，输出 `renderer.txt` 和 320×200 PNG；目视检查不是黑帧或授权错误。单帧不代表 GPU、网络或长动画测试。
- AE：自行保存并退出已有 AE。样片由控制台启动，重开 `project.aep`，验证合成及 PNG。日志在工作目录。未授权脚本写文件时回执可能不完整；不自动放宽安全设置。超时排查启动对话框和日志，不重复提交。

## 日常与回退
工作站 `library/scripts` 保存 UTF-8 任务脚本，英文文件名；`work/<host>/<id>` 内是原生工程、预览和 `receipt.json`。服务使用 stdio，不开放 TCP。脚本不在沙箱中，审批前核对文件内容，哈希匹配不代表安全。版本变化时先保存 `studio/apps.json` 的副本，再修正路径并复测；示例文件不要覆盖。可用 `studio/prepare_pair.py` 按同一毫米清单生成一套新 Blender 脚本，不能直接转换任意 SKP。

~~~powershell
py -3.12 -I -B -X utf8 $tool remove
~~~
仅移除本工具的 Codex 配置，保留其他设置、工程和个人技能。要停用技能，将自己安装的 `studio-blender`、`studio-ae`、`studio-sketchup`、`studio-autocad`、`studio-max`、`studio-handoff` 或 `design-studio-setup` 单独移出个人技能目录。配置改过需手动核对 `design_studio` 表及子表，不要整份回滚个人配置。中途失败先查看目标目录和配置状态，不删除任何工程。
