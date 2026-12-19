# 更新说明

本项目版本变更记录，格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循语义化版本。

## [Unreleased]

### Added

- 补充面向公众发布的 `README.md`：功能介绍、系统要求、安装、开机自启、卸载、隐私与许可证说明。
- 新增 MIT `LICENSE` 与本更新说明 `CHANGELOG.md`。
- 发布流程生成并上传 `SHA256SUMS.txt`，与 `version.json` 一起提供完整校验信息。
- 在线更新支持文件级增量补丁（`DesktopManager_Patch_*.zip`），补丁不可用时自动回退完整安装包。
- 新增 AI 助手：OpenAI 兼容模型配置（预设 DeepSeek / OpenAI / 通义千问 / 阿里云百炼 Token Plan / 智谱 / Ollama 本地）、独立对话面板、流式输出、停止生成、清空会话、Markdown 展示；API Key 存入 Windows 凭据管理器，不写入 `config.json`。
- AI 助手支持联网搜索（Bing RSS + 网页正文摘录）与上传 / 拖拽文件阅读（文本、代码、DOCX、XLSX、PPTX），可关闭「联网」开关。

## [2.4.1] - 2026-12-18

### Changed

- 缩小常用软件图标右上角的删除「−」角标，界面更协调。
- 优化界面细节，补齐发布清单中的更新仓库配置。

## [2.4.0] - 2026-12-18

### Added

- 首个公开版本：顶部常驻工具条、桌面分类抽屉、快捷启动、全局搜索、多标签笔记、截图、护眼模式、休息提醒、多套皮肤与在线更新。
