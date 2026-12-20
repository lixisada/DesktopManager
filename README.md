# 桌面管家（DesktopManager）

一款面向 Windows 的轻量桌面整理与效率工具：顶部常驻工具条、桌面文件分类抽屉、快捷启动、全局搜索、截图、笔记、护眼模式与休息提醒，帮助你把桌面和常用操作收拢到一个顺手的位置。

- 项目主页：<https://github.com/lixisada/DesktopManager>
- 下载最新版本：<https://github.com/lixisada/DesktopManager/releases/latest>
- 更新记录：[CHANGELOG.md](CHANGELOG.md)
- 开源许可证：[MIT](LICENSE)

## 功能介绍

- **顶部常驻工具条**：吸附在屏幕顶部的桌面管家主界面，可拖动、边缘磁吸；贴靠屏幕顶端时可自动隐藏（鼠标移到顶端再次显示），并支持「锁定工具条」固定显示；左侧展示软件 Logo、公历与农历日期，以及天气与万年历入口；集中放置整理、快捷启动、搜索、截图、护眼、休息提醒、笔记、更新与设置入口。
- **桌面分类抽屉**：点击「整理」将桌面根目录中未归类文件自动归入对应分类的格子；支持分类标签拖拽排序、把标签拖出成独立窗口、按分类单独设置排序与查看方式；文件右键可直接重命名、删除、移出抽屉，文本类文件还可用内置笔记直接编辑；退出程序时会把抽屉里的文件还原回桌面。
- **快捷启动**：批量添加常用程序、文件或文件夹到启动面板，一键打开。
- **全局搜索**：支持「全部 / 应用 / 文件」范围切换，实时搜索已安装软件、系统命令、工具条快捷启动项，以及桌面、桌面抽屉、文档、下载、图片和桌面管家记录等位置的文件。
- **多标签笔记 / 文本编辑器**：支持同时打开、编辑和保存多个记录文件（JSON / HTML / BAT / Markdown / 纯文本），文本按窗口宽度自动换行，带行号与语法高亮，内容自动保存，重启后恢复标签；左侧记录文件列表支持右键重命名、删除与打开所在文件夹。
- **AI 助手**：内置 OpenAI 兼容模型接入（DeepSeek、OpenAI、通义千问、阿里云百炼 Token Plan、智谱、Ollama 本地等），独立对话面板，支持流式输出、停止生成、清空会话与 Markdown 展示；支持「联网」实时搜索，以及上传 / 拖拽文件阅读（文本、代码、DOCX、XLSX、PPTX）；API Key 通过 Windows 凭据管理器保存，不写入配置文件。
- **邮箱**：内置 Foxmail 风格轻量邮件客户端，支持多账号 IMAP 收信、SMTP 发信、文件夹与邮件列表、正文预览、回复 / 转发、附件收发与保存、简单搜索、定时刷新与新邮件提醒；授权码保存在 Windows 凭据管理器。
- **截图工具**：区域框选截图，可复制到剪贴板或保存为文件。
- **护眼模式**：全屏半透明暖色覆盖层，鼠标可穿透，不影响正常操作。
- **休息提醒与定时关机**：自定义间隔的休息提醒，到点弹窗提示，并支持定时关机。
- **外观与主题**：多套皮肤风格（含 ThinkPad 黑色科技简约等）、跟随系统深浅色、日 / 夜间定时切换；默认直角窗口，可选圆角；界面元素通过同色系明暗区分层级。
- **系统托盘与开机自启**：常驻系统托盘，支持单实例运行，可一键开启 / 关闭开机自启。
- **在线更新**：优先从阿里云 OSS 国内源检查更新并下载，OSS 不可用时自动回退 GitHub Releases 备用源；优先使用增量补丁，补丁不可用时回退完整安装包，所有下载都经过 SHA256 校验。

## 系统要求

- **操作系统**：Windows 10 / Windows 11（64 位）
- **运行环境**：安装版已内置运行库，**无需安装 Python**
- **磁盘空间**：安装后约占 82 MB，建议预留 200 MB 以上用于更新缓存与个人数据
- **网络**：离线可正常使用全部本地功能；检查更新、下载更新包时需要访问阿里云 OSS 国内下载源（备用源为 GitHub）

## 下载与安装

1. 打开 [Releases](https://github.com/lixisada/DesktopManager/releases/latest)，下载最新的 `DesktopManager_Setup_vX.Y.Z.exe`。
2. 可选：校验安装包完整性。将下载文件的 SHA256 与 Release 中的 `SHA256SUMS.txt` 或 `version.json` 里的 `assets.windows-x64.sha256` 比对：

   ```powershell
   Get-FileHash .\DesktopManager_Setup_vX.Y.Z.exe -Algorithm SHA256
   ```

   也可以使用系统自带命令：

   ```cmd
   certutil -hashfile DesktopManager_Setup_vX.Y.Z.exe SHA256
   ```

3. 双击安装包，确认或点击「浏览…」自定义安装目录后点击「安装」。选择当前用户目录时无需管理员权限；选择 `Program Files` 等受保护目录时会自动请求管理员权限：
   - 默认程序目录：`%LOCALAPPDATA%\Programs\DesktopManager`
   - 自动创建桌面快捷方式与开始菜单快捷方式
   - 在系统「应用和功能」中登记卸载入口
4. 升级安装会保留 `%APPDATA%\DesktopManager` 下的个人配置与记录。

### 从源码运行与构建

环境要求：Windows 10/11 64 位、Python 3.9（64 位）。

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install PyQt5 pywin32 pyinstaller
python main.py
```

构建发布产物（输出到 `dist/`）：

```powershell
python scripts/release.py --dry-run
```

正式发布（需先安装并登录 `gh`，并修改 `utils/version.py` 中的 `APP_VERSION`）：

```powershell
# 配置阿里云 OSS RAM 凭据后，发布时会同时上传 OSS 国内源与 GitHub 备用源
$env:OSS_ACCESS_KEY_ID = "你的 AccessKeyId"
$env:OSS_ACCESS_KEY_SECRET = "你的 AccessKeySecret"
python scripts/release.py --repo lixisada/DesktopManager --notes "本次更新说明"

# 仅把 dist/ 中已生成的当前版本产物补传到 OSS（不重新构建、不上传 GitHub）
python scripts/release.py --version 3.1.0 --oss-only
```

默认 OSS 配置为 `leeagent-desktopmanager-20261220`（`cn-chengdu`），前缀 `DesktopManager/<版本号>/`，清单位于 `DesktopManager/version.json`；可用 `DM_OSS_BUCKET` / `DM_OSS_ENDPOINT` / `DM_OSS_BASE` 覆盖，后续绑定 CDN 自定义域名时只需修改 `DM_OSS_BASE` 与 `utils/version.py` 中的 `DEFAULT_CDN_BASE`。使用 `--no-oss` 可临时跳过 OSS。

发布时会同时生成 / 上传（OSS 与 GitHub Release）：

- `DesktopManager_Setup_vX.Y.Z.exe`：完整安装包
- `DesktopManager_Patch_vX.Y.Z_from_vA.B.C.zip`：文件级增量补丁（存在可用的历史文件基线时）
- `version.json`：版本清单，包含安装包与补丁的下载地址、大小和 SHA256
- `SHA256SUMS.txt`：本次发布全部产物的 SHA256 汇总，供手动核对

## 开机自启

有两种方式开启或关闭开机自启：

- 打开桌面管家「设置」，勾选 / 取消「开机自动启动」；
- 右键系统托盘图标，勾选 / 取消「开机自启」。

开启后会在当前用户注册表 `HKEY_CURRENT_USER\SOFTWARE\Microsoft\Windows\CurrentVersion\Run` 下写入名为 `DesktopManager` 的启动项（无需管理员权限）；关闭或卸载时会自动移除。

## 卸载

- 打开 **Windows 设置 → 应用 → 安装的应用（或「应用和功能」）→ 桌面管家 → 卸载**；或
- 运行以下命令：

  ```powershell
  & "$env:LOCALAPPDATA\Programs\DesktopManager\DesktopManager.exe" --uninstall
  ```

卸载会移除程序目录、桌面与开始菜单快捷方式、系统卸载登记项以及开机自启项。

- 默认**保留**个人配置与便签，位于 `%APPDATA%\DesktopManager`；需要彻底清除时可加 `--purge-data`：

  ```powershell
  & "$env:LOCALAPPDATA\Programs\DesktopManager\DesktopManager.exe" --uninstall --purge-data
  ```

  也可以卸载后手动删除 `%APPDATA%\DesktopManager` 与 `%LOCALAPPDATA%\DesktopManager`。
- 卸载前建议先从托盘菜单正常退出桌面管家，确保桌面抽屉中的文件已还原回桌面。

## 隐私说明

桌面管家是一个本地优先的桌面工具：

- **不收集、不上传**任何个人信息、桌面文件列表、截图、笔记或使用统计；
- **无账号体系、无广告、无遥测 / 埋点**；
- 所有设置、便签、日志与更新缓存都保存在本机：
  - `%APPDATA%\DesktopManager\`：配置 `config.json`、便签 / 记录、崩溃日志 `error.log`；
  - `%LOCALAPPDATA%\DesktopManager\`：更新缓存与安装 / 更新日志；
  - Windows 凭据管理器中的 `DesktopManager/AI_API_Key`：仅在你配置 AI 助手时保存 API Key；
  - 桌面 `%USERPROFILE%\Desktop\.desktopmanager_drawers\`：桌面整理后的文件暂存目录（程序正常退出时会还原回桌面）；
- **网络访问仅用于**：
  1. 检查更新与下载更新包：优先访问阿里云 OSS 下载源（`*.oss-cn-chengdu.aliyuncs.com`），不可用时回退 `api.github.com`、`github.com` 及 GitHub 下载域名；所有文件按 `version.json` 中的 SHA256 校验；
  2. 使用 AI 助手时，你发送的消息、当前会话上下文以及你主动上传的文件文本会从本机**直接发送给你在「模型设置」中配置的服务地址**（例如 DeepSeek、OpenAI、阿里云百炼或本地 Ollama），由该服务商按其隐私政策处理；桌面管家不做中转，也不另存聊天记录或上传的文件内容（当前会话仅保存在内存中，清空或退出即丢弃）；
  3. 开启 AI 助手「联网」开关时，搜索关键词会发送给 Bing 搜索并访问搜索结果页面以获取参考信息；关闭「联网」后不会发起搜索请求；
  4. 使用邮箱功能时，桌面管家会从本机直接连接你在账户设置中填写的 IMAP / SMTP 服务器收发邮件，邮件只保存在本机内存中，不经过桌面管家的任何服务器；邮箱授权码保存在 Windows 凭据管理器；
  5. 由你主动触发的浏览器打开操作（如快捷启动、搜索结果中的网址）会交给系统默认浏览器处理。
- 你可以编辑 `%APPDATA%\DesktopManager\config.json` 中 `update` 下的 `enabled` / `check_on_start` 来关闭在线检查，或直接删除上述本地目录以清除个人数据。

## 许可证

本项目源码采用 [MIT License](LICENSE) 开源，Copyright (c) 2026 lixisada。

项目使用的第三方组件（包括但不限于 PyQt5、pywin32、Python 及 PyInstaller 打包的运行库）遵循其各自的许可证；分发或再发布安装包时请同时遵守这些第三方许可证。
