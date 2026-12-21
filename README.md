# 求职双技能套件：写简历助手 & 模拟面试助手

本仓库提供**两个完全自包含、可独立安装的跨平台求职 Skill**，适配 **Antigravity、Claude Code、Codex、Cursor** 及纯对话网页大模型，脚本全部基于 **Python 3 标准库**零外部依赖运行（不折腾、不生成 Word `.docx`）：

- **[skills/resume-writer/](skills/resume-writer/)**（`resume-writer` 写简历助手）：从零聊天建档、旧简历 30 秒诊断改写、按目标 JD 定制投递版与开场白、压一页与英文重写、5 套排版（4 套克制视觉网页 + ATS 筛选系统纯文本单栏）及可搜索真文字 A4 PDF 导出。
- **[skills/mock-interview/](skills/mock-interview/)**（`mock-interview` 模拟面试助手）：4 种演练模式 × 3 种面试官人格、联网检索近 6 个月面经动态定轮次、10 分钟简历拆雷快问、30/60 秒口语自我介绍与脱稿关键字卡、有区分度的六维复盘与面试官内心视角回放、错题本二刷及单文件 HTML/PDF 复盘报告。

---

## 两个技能定位与分工

| 技能 | 目录 | 核心能力 | 明确不做 |
| :--- | :--- | :--- | :--- |
| **写简历助手** | [skills/resume-writer/](skills/resume-writer/) | 从零建档、旧简历诊断改写、按 JD 定制与 Boss/猎头/内推开场白、压一页/英文重写、视觉 HTML/PDF + ATS 纯文本双轨交付 | 不做模拟面试与面试复盘、不做招聘方起草 JD/批量筛简历、不输出 `.docx`、绝不配合造假 |
| **模拟面试助手** | [skills/mock-interview/](skills/mock-interview/) | 沉浸式实战面、教练陪练拆招面、10 分钟简历拆雷、自我介绍与专项突击、联网动态轮次、六维复盘与面试官内心回放、错题本二刷 | 不做从零写简历/排版美化/ATS 简历、不做企业面试官培训 SOP、不做纯算法刷题或 Offer 谈薪、绝不配合编造圆谎脚本 |

两者共同坚守两条底线：
1. **诚实与背调红线**：姓名、学校、专业、学历、公司、职位、起止时间、奖项全称逐字锁死；已确认事实与待确认项物理隔离；遇到编造经历或数据注水诉求立即触发四步拦截，并给出诚实替代路径。
2. **「选项 + 自定义」低门槛交互**：决策与深挖支持原生弹窗点选或终端编号降级；模拟面试正式提问阶段严禁剧透答案选项，仅在卡壳时弹出「面试救场卡」。

---

## 单独安装 vs 同时安装（`~/.career-vault/` 协同机制）

你可以按需只装其中一个，也可以两个一起装：

- **单独安装任一技能（100% 独立闭环）**：
  - 只装 `resume-writer`：独立建档维护 `~/.career-vault/facts.yaml` 与按岗位拆分的 `versions/<company-role>/`，完成写简历、自检与双轨导出全流程。
  - 只装 `mock-interview`：独立开展 4 种模拟面试并维护 `~/.career-vault/interview-log.md`（需要时可独立初始化 `facts.yaml`）；面后发现的「以面修简」降级建议与「挖矿反哺」新增高光，会直接在对话中输出**可复制替换原简历的干净纯文本句**，不依赖写简历技能也能立刻改稿。
- **同时安装两个技能（自动解锁跨技能双向闭环）**：
  - 两者自动共享主目录下与代码库物理隔离的私有档案目录 `~/.career-vault/`（首次建档也可自定义路径，或选择本次纯对话不落盘）：
    ```text
    ~/.career-vault/
    ├── facts.yaml                 # 个人唯一事实底稿（含跨技能共享的 resume_feedback_queue 待修清单）
    ├── interview-log.md           # 模拟面试错题本与薄弱点记录（下次开面自动抽题二刷）
    └── versions/
        ├── master/                # 通用母版导出
        └── <company-role>/        # 按目标岗位独立存档，绝不覆盖母版、不造万能混拼版
    ```
  - **双向协同流程**：用 `resume-writer` 定稿后，打开 `mock-interview` 可直接读取同一份 `facts.yaml` 做 10 分钟简历拆雷或实战模拟；面试中被追问暴露的雷区条目或口述挖出的真实高光，经你确认后自动写入 `facts.yaml` 的 `resume_feedback_queue`；下次打开 `resume-writer` 启动时会自动检出这些待处理建议，弹窗确认后一键同步改写并重新排版导出。

---

## 快速开始（直接这样说就能用）

- **写简历（`resume-writer`）**：
  - 「我今年应届想投产品助理，还没写过简历，帮我一步步聊出一份。」
  - 「帮我诊断这份旧简历，按下面这个 AI 产品经理 JD 定制一版，顺便写 3 句 Boss 直聘开场白。」
  - 「把我这份中文简历压成一页，再出一份过筛选系统的纯文本版和深蓝双栏视觉版。」
- **模拟面试（`mock-interview`）**：
  - 「我明天下午一面，拿我这份简历做一场 10 分钟简历拆雷快问，专打最容易被问穿的地方。」
  - 「用我档案里的经历和这个字节后端 JD，来一场犀利风格的沉浸式模拟面试，结束后出 HTML 复盘报告。」
  - 「我一讲项目背景就乱，用教练陪练模式带我逐题练，答完立刻点评并让我重答。」

---

## 跨工具安装指南

先将本仓库克隆到本地，然后按你使用的工具选择软链命令（把下面命令里的 `/path/to/job-prep-skills` 替换成你克隆后的实际目录路径）：

```bash
git clone https://github.com/HuanR9/job-prep-skills.git
```

### 1. Antigravity（`~/.gemini/config/skills/`）

同时安装两个技能（推荐，开启跨技能协同）：

```bash
mkdir -p ~/.gemini/config/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.gemini/config/skills/resume-writer
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.gemini/config/skills/mock-interview
```

仅安装写简历助手：

```bash
mkdir -p ~/.gemini/config/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.gemini/config/skills/resume-writer
```

仅安装模拟面试助手：

```bash
mkdir -p ~/.gemini/config/skills
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.gemini/config/skills/mock-interview
```

### 2. Claude Code（`~/.claude/skills/`）

同时安装两个技能：

```bash
mkdir -p ~/.claude/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.claude/skills/resume-writer
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.claude/skills/mock-interview
```

仅安装写简历助手：

```bash
mkdir -p ~/.claude/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.claude/skills/resume-writer
```

仅安装模拟面试助手：

```bash
mkdir -p ~/.claude/skills
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.claude/skills/mock-interview
```

### 3. Codex / 通用 Agent Skills（`~/.agents/skills/`）

同时安装两个技能：

```bash
mkdir -p ~/.agents/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.agents/skills/resume-writer
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.agents/skills/mock-interview
```

仅安装写简历助手：

```bash
mkdir -p ~/.agents/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.agents/skills/resume-writer
```

仅安装模拟面试助手：

```bash
mkdir -p ~/.agents/skills
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.agents/skills/mock-interview
```

安装后新开一个会话即可自动发现（也可在对话里直接提 `$resume-writer` 或 `$mock-interview`）；如果你使用的是早期版本 Codex，把上面目标路径换成 `~/.codex/skills/` 即可。

### 4. Cursor（`~/.cursor/skills/`）

同时安装两个技能（全局生效）：

```bash
mkdir -p ~/.cursor/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.cursor/skills/resume-writer
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.cursor/skills/mock-interview
```

仅安装写简历助手：

```bash
mkdir -p ~/.cursor/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.cursor/skills/resume-writer
```

仅安装模拟面试助手：

```bash
mkdir -p ~/.cursor/skills
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.cursor/skills/mock-interview
```

如果只想在单个项目内启用，把上面目标路径换成项目根目录下的 `.cursor/skills/resume-writer` 或 `.cursor/skills/mock-interview` 即可。

### 5. 纯对话环境（ChatGPT / Claude.ai / 网页大模型）

不支持本地技能目录和终端脚本时，同样可以独立或搭配使用：

1. **只用写简历助手**：新建一个私人项目（Project / Custom Instructions），把 [skills/resume-writer/SKILL.md](skills/resume-writer/SKILL.md) 全文设为系统指令，按需上传 `skills/resume-writer/references/` 下的参考文档作为项目知识库。
2. **只用模拟面试助手**：新建一个私人项目，把 [skills/mock-interview/SKILL.md](skills/mock-interview/SKILL.md) 全文设为系统指令，按需上传 `skills/mock-interview/references/` 下的参考文档作为项目知识库。
3. **两者搭配**：分别建立上述两个项目，对话结束时导出可读的 `facts.yaml` 文本本地留档，在另一边粘贴即可无缝续接；等有本地 Python 3 环境时随时用下方脚本渲染精美 HTML/PDF。

---

## 仓库目录结构

```text
job-prep-skills/
├── README.md                                            # 本说明文档
├── AGENTS.md                                            # Agent 协作与仓库开发约定
├── LICENSE                                              # MIT 开源协议
├── .gitignore                                           # 屏蔽个人档案、本地产物与非 Skill 文件
└── skills/
    ├── resume-writer/                                   # 独立技能 1：写简历助手（12 个文件）
    │   ├── SKILL.md
    │   ├── agents/
    │   │   └── openai.yaml
    │   ├── references/
    │   │   ├── interaction-protocol.md
    │   │   ├── facts-schema.md
    │   │   ├── resume-writing-guide.md
    │   │   ├── role-playbook.md
    │   │   └── quality-gates.md
    │   ├── templates/
    │   │   ├── facts-template.yaml
    │   │   └── resume-base.html
    │   └── scripts/
    │       ├── render_resume.py
    │       ├── export_pdf.py
    │       └── check_delivery.py
    └── mock-interview/                                  # 独立技能 2：模拟面试助手（13 个文件）
        ├── SKILL.md
        ├── agents/
        │   └── openai.yaml
        ├── references/
        │   ├── interaction-protocol.md
        │   ├── facts-schema.md
        │   ├── interview-engine.md
        │   ├── interview-report-and-loop.md
        │   ├── role-probes.md
        │   └── quality-gates.md
        ├── templates/
        │   ├── facts-template.yaml
        │   └── interview-report.html
        └── scripts/
            ├── render_report.py
            ├── export_pdf.py
            └── check_delivery.py
```

---

## 脚本速查

全部脚本仅依赖 **Python 3 标准库**，无需额外装包。以下命令均假设在仓库根目录执行（安装后也可替换为技能绝对路径执行）。

### 写简历助手脚本（`skills/resume-writer/scripts/`）

```bash
# 1. 渲染视觉版单文件 HTML（支持 minimal / classic / sidebar-navy / editorial）
python3 skills/resume-writer/scripts/render_resume.py --input resume.json --theme minimal --accent "#1e3a5f" --output resume.html --json

# 2. 渲染 ATS 筛选系统纯文本单栏 HTML
python3 skills/resume-writer/scripts/render_resume.py --input resume.json --theme ats --output resume-ats.html --json

# 3. 可选：本地无头导出 A4 真文字 PDF 与整页 PNG 预览（无渲染器时平滑降级为浏览器打印）
python3 skills/resume-writer/scripts/export_pdf.py --html resume.html --pdf resume.pdf --preview-dir previews --json

# 4. 交付前质量自检（视觉版）
python3 skills/resume-writer/scripts/check_delivery.py --mode resume --html resume.html --pdf resume.pdf --facts ~/.career-vault/facts.yaml --max-pages 2 --json

# 5. 交付前质量自检（ATS 纯文本版）
python3 skills/resume-writer/scripts/check_delivery.py --mode ats --html resume-ats.html --facts ~/.career-vault/facts.yaml --max-pages 2 --json
```

### 模拟面试助手脚本（`skills/mock-interview/scripts/`）

```bash
# 1. 渲染单文件 HTML 面试复盘报告
python3 skills/mock-interview/scripts/render_report.py --input report.json --accent "#1f6f5b" --output report.html --json

# 2. 可选：本地无头导出 A4 PDF 与整页 PNG 预览
python3 skills/mock-interview/scripts/export_pdf.py --html report.html --pdf report.pdf --preview-dir report-previews --json

# 3. 交付前质量自检（默认即 --mode report）
python3 skills/mock-interview/scripts/check_delivery.py --mode report --html report.html --pdf report.pdf --json
```

> **关于 PDF 导出**：默认直接在浏览器中打开生成的 HTML，点击顶栏「编辑模式」微调文字后点「导出 PDF」（纸张 A4、边距选「无」、勾选「背景图形」）即可得到可搜索、可复制的真文字 PDF。若本机已安装 Playwright Chromium、Chrome for Testing 或 WeasyPrint，`export_pdf.py` 会自动静默导出并生成预览图；脚本严格禁止唤起系统 `/Applications/Google Chrome.app`，无无头渲染器时优雅降级并清晰提示使用浏览器打印。

---

## 开源协议

本项目采用 [MIT License](LICENSE) 开源。
