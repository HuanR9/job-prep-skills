# AGENTS.md

本仓库包含两个可独立安装的跨平台求职 Skill（`skills/resume-writer/` 与 `skills/mock-interview/`），共享 `~/.career-vault/` 实现写简历与模拟面试的双向闭环；安装与使用说明见 [README.md](README.md)。

## 验证与运行

- 本地回归测试（由 `.gitignore` 屏蔽，不上传至 GitHub）：`python3 -B -m unittest discover -s tests -v`
- 各技能脚本位于各自 `scripts/` 目录；完整命令行参数与用法见 [README.md](README.md)。

## 技术栈与硬边界

- **纯标准库**：所有脚本仅使用 Python 3 标准库；不引入第三方包硬依赖，不支持也不承诺 Word `.docx`。
- **PDF 导出红线**：`export_pdf.py` 仅自动检测 Playwright Chromium / Chrome for Testing / WeasyPrint，严禁启动系统 `/Applications/Google Chrome.app`，无渲染器时平滑降级为浏览器打印。
- **Git 格式**：仓库采用 `sha256` 对象格式，远程 `origin` 为 HTTPS（`https://github.com/HuanR9/job-prep-skills.git`，主分支 `main`）。

## 目录与机械约定（由 `tests/test_skills.py` 守卫）

- **100% 自包含**：`skills/resume-writer/` 与 `skills/mock-interview/` 内部禁止出现越出技能根目录的 `../../` 相对链接或跨领域文件残留。
- **跨技能同源**：两技能的 `templates/facts-template.yaml` 与 `scripts/export_pdf.py` 必须逐字节一致；`resume_feedback_queue` 的 8 个字段（`feedback_id`、`kind`、`target_claim_id`、`source_session`、`summary`、`proposed_text`、`status`、`created_at`）在两份 `facts-schema.md`、`interview-report-and-loop.md` 与模板中保持一致。
- **入口体量门禁**：两份 `SKILL.md` 均不超过 180 行、`description` 不超过 1024 字符且不含 `<` / `>`。
- **入库屏蔽**：`tests/`、`evals/` 及个人隐私档案（`.career-vault/`、`facts.yaml`、`interview-log.md`、`versions/`）禁止提交进仓库。

## 当前状态与维护提醒

- **当前状态（2026-12-21）**：双技能与仓库说明已推送至 `origin/main`（29 个仓库文件），本地 27 项自动化测试全部通过；本机暂未在各工具全局技能目录建立启用软链。
- **改动收尾**：每次修改文档、模板或脚本后，务必复跑本地测试并同步核对双技能同源性与 [README.md](README.md) 目录及命令说明。
