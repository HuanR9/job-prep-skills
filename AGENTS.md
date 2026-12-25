# AGENTS.md

本仓库包含两个可独立安装的跨平台求职 Skill（`skills/resume-writer/` 与 `skills/mock-interview/`），共享 `~/.career-vault/` 实现写简历与模拟面试的双向闭环；安装与使用说明见 [README.md](README.md)。

## 验证与运行

- 本地回归测试（由 `.gitignore` 屏蔽，不上传至 GitHub）：`python3 -B -m unittest discover -s tests -v`
- 各技能脚本位于各自 `scripts/` 目录；完整命令行参数与用法见 [README.md](README.md)。

## 技术栈与硬边界

- **标准库核心与跨系统兼容**：渲染和基础检查逻辑使用 Python 3 标准库；PDF 导出/检查可选使用 Playwright、WeasyPrint、PDF 命令行工具或已安装的 PDF Python 包。Windows 下通过 `python` / `py -3` 调用，脚本均需保留 `ensure_utf8_stdio()`、`utf-8-sig` 容错读取及 `.expanduser()`。
- **PDF 导出红线**：`export_pdf.py` 仅自动检测 Playwright/Puppeteer 缓存中的 Chromium / Chrome for Testing 或 WeasyPrint，严禁启动 Windows / macOS / Linux 系统自带 Google Chrome，无渲染器时平滑降级为浏览器打印。
- **网页版提示词纯净性**：`docs/web-chat-prompt.md` 为纯对话协议，不得混入本地脚本路径、`.py` 文件名或 `~/.career-vault` 指令。
- **Git 格式**：仓库采用 `sha256` 对象格式，远程 `origin` 为 HTTPS（`https://github.com/HuanR9/job-prep-skills.git`，主分支 `main`）。

## 目录与机械约定（由 `tests/test_skills.py` 守卫）

- **100% 自包含**：`skills/resume-writer/` 与 `skills/mock-interview/` 内部禁止出现越出技能根目录的 `../../` 相对链接或跨领域文件残留。
- **跨技能同源**：两技能的 `templates/facts-template.yaml` 与 `scripts/export_pdf.py` 必须逐字节一致；`resume_feedback_queue` 的 8 个字段（`feedback_id`、`kind`、`target_claim_id`、`source_session`、`summary`、`proposed_text`、`status`、`created_at`）在两份 `facts-schema.md`、`interview-report-and-loop.md` 与模板中保持一致。
- **入口体量门禁**：两份 `SKILL.md` 均不超过 180 行、`description` 不超过 1024 字符且不含 `<` / `>`。
- **入库屏蔽**：`tests/`、`evals/` 及个人隐私档案（`.career-vault/`、`facts.yaml`、`interview-log.md`、`versions/`）禁止提交进仓库。

## 当前状态与维护提醒

- **最近记录（2026-12-22）**：双技能、跨系统脚本与网页提示词已同步至 `origin/main`（30 个受跟踪文件）。测试和评测目录由 `.gitignore` 排除，干净克隆无法复现本地测试；“本地自动化测试全绿”是该日期的维护记录，不代表当前验证结果。本机当时未在各工具全局技能目录建立启用软链。
- **改动收尾**：每次修改文档、模板或脚本后，务必复跑本地测试并同步核对双技能同源性与 [README.md](README.md) 目录及命令说明。
