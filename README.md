# design-studio-setup (v1.2.0)

在 Windows x64 上为 **Codex** 以及其他支持 stdio MCP 的 AI 客户端（Claude Code、Cursor、Antigravity 等）部署、检查、验收和移除本机设计工作站 MCP（`design_studio`），连接：

- **Blender**（后台 `--background --factory-startup` 模式）
- **3ds Max**（独立 `3dsmax.exe -silent -U MAXScript`，支持 **V-Ray** / **Corona** 独立引擎小样渲染）
- **SketchUp**（独立 `SketchUpAPI.dll` C API 离线构建 + 可选 Ruby 启动路径）
- **Adobe After Effects**（`AfterFX.com -r` 临时 JSX 批处理，支持 AE 22.x+，参考验收 24.x）
- **AutoCAD**（独立 `accoreconsole.exe` 毫米制二维 DWG 构建与句柄回读校验）

> 本仓库部署的是**自带的离线批处理服务**（纯 Python 标准库，无第三方 pip 依赖、无 TCP 端口、无联网下载），不会下载、授权或破解任何商业软件。

---

## 快速安装

### 方式一：通过 `npx skills` 从 GitHub 安装（推荐）

```powershell
# 列出仓库中的技能
npx --yes skills add https://github.com/skyboy010/design-studio-setup -l

# 全局安装到 ~/.agents/skills
npx --yes skills add https://github.com/skyboy010/design-studio-setup -g -a codex --copy -y

# 或仅安装到当前项目
npx --yes skills add https://github.com/skyboy010/design-studio-setup -p -a codex --copy -y
```

### 方式二：通过 `git clone` 安装

仓库根目录已配置 `.gitattributes`（强制 LF 换行），在 Windows `core.autocrlf=true` 环境下检出也能通过 `manifest.json` 完整性校验。

```powershell
git clone https://github.com/skyboy010/design-studio-setup.git
cd design-studio-setup\skills\design-studio-setup
```

### 方式三：离线 ZIP 分发

从 Releases 下载 `design-studio-setup-1.2.0.zip` 与对应 `.sha256` 校验值，解压后放入 `%USERPROFILE%\.agents\skills\design-studio-setup` 或在解压目录内直接执行脚本。

---

## 环境要求

- **操作系统**：Windows x64
- **Python**：64 位 Python 3.12 或更高版本（纯标准库，无需 pip / Node / uv）
- **宿主软件**：需用户自行合法安装、授权并至少完成过一次首次启动；可只安装其中部分软件

---

## 常用命令

进入 `skills\design-studio-setup` 目录（或已安装的技能目录）：

```powershell
$tool = '.\scripts\setup_studio.py'

# 1. 只读扫描（自动探测多盘符固定磁盘与多版本注册表）
py -3.12 -I -B -X utf8 $tool scan

# 2. 部署（默认安装到 %LOCALAPPDATA%\DesignStudio 并写入 Codex 配置）
py -3.12 -I -B -X utf8 $tool install --skills

#    如需自定义路径或指定软件版本：
#    py -3.12 -I -B -X utf8 $tool install --root 'D:\DesignStudio' --skills --set 'max=D:\Autodesk\3ds Max 2024\3dsmax.exe'

#    如需安装到指定技能目录且不修改 Codex 配置（供 Cursor / Claude Code / Antigravity 使用）：
#    py -3.12 -I -B -X utf8 $tool install --root 'D:\DesignStudio' --skills --skills-dir 'D:\MySkills' --no-codex

# 3. 校验 MCP 握手与 6 个工具（--no-codex 模式下使用 deploy\config.toml 独立校验）
py -3.12 -I -B -X utf8 $tool check
# 或：py -3.12 -I -B -X utf8 $tool check --root 'D:\DesignStudio' --no-codex

# 4. 按目标串行实机验收（不建议并发启动）
py -3.12 -I -B -X utf8 $tool test --target blender
py -3.12 -I -B -X utf8 $tool test --target sketchup
py -3.12 -I -B -X utf8 $tool test --target autocad
py -3.12 -I -B -X utf8 $tool test --target max
py -3.12 -I -B -X utf8 $tool test --target vray
py -3.12 -I -B -X utf8 $tool test --target corona
py -3.12 -I -B -X utf8 $tool test --target ae

# 5. 移除 MCP 配置（保留用户工程与个人技能）
py -3.12 -I -B -X utf8 $tool remove
```

如果系统未安装 `py.exe` 启动器，可直接用 `python` 或 Python 3.12+ 的完整路径替代 `py -3.12`。`deploy\Studio.ps1` 已内置多级 Python 自动解析。

---

## 多客户端 MCP 支持

执行 `install` 后，工作站 `deploy\` 目录会同时生成：

- `deploy\config.toml`：Codex TOML 格式配置（未指定 `--no-codex` 时自动安全追加到 `CODEX_HOME\config.toml` 并备份原文件）
- `deploy\mcp-config.json`：标准 JSON `mcpServers` 配置，可直接合并到 **Claude Code / Cursor / Antigravity** 等客户端

---

## v1.2.0 跨机普适性改进

1. **标准仓库结构**：迁移至 `skills/design-studio-setup/`，兼容 `npx skills` 自动发现，根文档与 `manifest.json` 彻底解耦。
2. **LF 换行锁定**：增加 `.gitattributes`，彻底解决 Windows `core.autocrlf=true` 导致的 `manifest.json` 与 `RENDER_PRESETS` 校验失败。
3. **多盘符与多版本自动探测**：自动扫描所有本地固定磁盘（跳过网络盘/光驱/U盘）下的 `Program Files` 与 `Program Files (x86)`，并通过注册表子键枚举支持全版本 Blender / 3ds Max / After Effects / AutoCAD 及 `UserDataCache` 模板兜底。
4. **解耦 Codex 硬绑定**：新增 `--skills-dir` 与 `--no-codex` 参数，生成 `deploy/mcp-config.json`，`verify_mcp.py` 支持 `--standalone` 离线校验。
5. **宿主适配增强**：
   - `Studio.ps1` 自动解析 64 位 Python >= 3.12（不再强依赖 `py.exe -3.12`）。
   - AE 适配器支持注册表全版本枚举并放宽至 AE 22.x+（参考验收 24.x）。
   - SketchUp 适配器支持多语言与任意 `Templates/*.skp` 模板回退，错误与引擎信息去版本硬编码。
   - AutoCAD 适配器自动识别 `accoreconsole.exe` 输出编码（UTF-16-LE / UTF-8）。
   - Blender 适配器统一使用 `utf-8-sig` 读取 `apps.json`。
   - 修正 `studio-blender` 与 `studio-sketchup` 文档中遗漏的 `autocad` host 说明。

---

## 仓库结构

```text
.
├── .gitattributes
├── .gitignore
├── LICENSE
├── README.md
├── tools/
│   └── rebuild_manifest.py          # 规范化 LF、同步渲染预设哈希并重建 manifest.json
└── skills/
    └── design-studio-setup/
        ├── SKILL.md
        ├── manifest.json
        ├── agents/openai.yaml
        ├── references/usage.md
        ├── scripts/setup_studio.py
        └── assets/workstation/
            ├── AGENTS.md.in
            ├── deploy/              # setup.py, Studio.ps1
            ├── Design-Skills/       # 6 个配套工作技能模板
            ├── library/             # handoff 示例与 vray/corona 校验脚本
            └── studio/              # studio.py, hosts/*, prepare_pair.py, tests/verify_mcp.py
```

---

## 安全边界与维护

- `manifest.json` 仅用于校验包内容是否被改动，不代表发布者数字签名；仅从可信来源获取并运行。
- 任务脚本以当前用户权限在本地执行，不运行未审阅的外部代码。
- 维护者在修改 `skills/design-studio-setup/` 内的任何文件后，请运行：
  ```powershell
  py -3.12 -I -B -X utf8 tools/rebuild_manifest.py
  ```
- 许可证：MIT License
