# 求职双技能套件：写简历助手 & 模拟面试助手

本仓库提供**两个可独立安装的求职 Skill**，附带免安装的[网页对话版提示词](docs/web-chat-prompt.md)。安装示例覆盖 **Windows、macOS、Linux** 和 **Antigravity、Claude Code、Codex、Cursor、WorkBuddy**；具体发现方式与本地读写能力取决于各工具当前版本及权限，未逐一实测的组合不构成兼容保证。核心脚本使用 Python 3 标准库；无头 PDF 导出与 PDF 检查可选调用本机渲染器或 PDF 工具。项目不生成 Word `.docx`：

变更记录按提交日期维护，见 [CHANGELOG.md](CHANGELOG.md)。

- **[skills/resume-writer/](skills/resume-writer/)**（`resume-writer` 写简历助手）：从零聊天建档、旧简历 30 秒诊断改写、按目标 JD 定制投递版与开场白、压一页与英文重写、5 套排版（4 套克制视觉网页 + ATS 筛选系统纯文本单栏）及可搜索真文字 A4 PDF 导出。
- **[skills/mock-interview/](skills/mock-interview/)**（`mock-interview` 模拟面试助手）：4 种演练模式 × 3 种面试官人格、联网检索近 6 个月面经动态定轮次、10 分钟简历拆雷快问、30/60 秒口语自我介绍与脱稿关键字卡、六维练习评分与可能的考官顾虑分析、错题本二刷及单文件 HTML/PDF 复盘报告。

---

## 两个技能定位与分工

| 技能 | 目录 | 核心能力 | 明确不做 |
| :--- | :--- | :--- | :--- |
| **写简历助手** | [skills/resume-writer/](skills/resume-writer/) | 从零建档、旧简历诊断改写、按 JD 定制与 Boss/猎头/内推开场白、压一页/英文重写、视觉 HTML/PDF + ATS 纯文本双轨交付 | 不做模拟面试与面试复盘、不做招聘方起草 JD/批量筛简历、不输出 `.docx`、绝不配合造假 |
| **模拟面试助手** | [skills/mock-interview/](skills/mock-interview/) | 沉浸式实战面、教练陪练拆招面、10 分钟简历拆雷、自我介绍与专项突击、联网动态轮次、六维练习复盘与可能的考官顾虑、错题本二刷 | 不做从零写简历/排版美化/ATS 简历、不做企业面试官培训 SOP、不做纯算法刷题或 Offer 谈薪、绝不配合编造圆谎脚本 |

两者共同坚守两条底线：
1. **诚实与背调红线**：姓名、学校、专业、学历、公司、职位、起止时间、奖项全称逐字锁死；已确认事实与待确认项物理隔离；遇到编造经历或数据注水诉求立即触发四步拦截，并给出诚实替代路径。
2. **「选项 + 自定义」低门槛交互**：决策与深挖支持原生弹窗点选或终端编号降级；模拟面试正式提问阶段严禁剧透答案选项，仅在卡壳时弹出「面试救场卡」。

---

## 单独安装 vs 同时安装（`~/.career-vault/` 协同机制）

你可以按需只装其中一个，也可以两个一起装：

- **单独安装任一技能（可单独使用）**：
  - 只装 `resume-writer`：在宿主允许访问本地文件且用户确认保存时，维护 `~/.career-vault/facts.yaml` 与按岗位拆分的 `versions/<company-role>/`，完成写简历、自检与双轨导出全流程。
  - 只装 `mock-interview`：独立开展 4 种模拟面试；在宿主允许本地写入且用户确认保存时维护错题本和档案。无本地文件能力时，在对话里输出可复制的错题记录、增量 YAML 和简历修改句。
- **同时安装两个技能（可按需共享档案）**：
  - 若两个宿主都能访问同一路径并且用户同意保存，两者可共享与代码库分开的档案目录 `~/.career-vault/`（也可自定义路径或选择本次不落盘）。Skills 不提供后台同步或文件系统权限：
    ```text
    ~/.career-vault/
    ├── facts.yaml                 # 个人唯一事实底稿（含跨技能共享的 resume_feedback_queue 待修清单）
    ├── interview-log.md           # 模拟面试错题本与薄弱点记录（续接时可安排二刷）
    └── versions/
        ├── master/                # 通用母版导出
        └── <company-role>/        # 按目标岗位独立存档，绝不覆盖母版、不造万能混拼版
    ```
  - **双向协同流程**：当宿主可访问本地档案时，`mock-interview` 可读取同一份 `facts.yaml`；建议只有在用户确认保存后才写入待处理队列。下次启动 `resume-writer` 时，若它仍有同一路径权限，可读取队列并询问是否应用。新事实只有用户核实后才进入已确认事实区。

> **档案隐私**：`~/.career-vault/` 是普通本地文件，默认不加密。共享设备上请限制目录和文件访问权限，或使用加密存储；不要保存不必要的身份证号、详细住址或客户机密。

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

## 跨工具与多系统安装指南

先将本仓库克隆到本地，然后按你的系统与工具选择安装命令（将下面命令里的 `/path/to/job-prep-skills` 或 `C:\path\to\job-prep-skills` 替换成你实际的路径）：

```bash
git clone https://github.com/HuanR9/job-prep-skills.git
```

> **防冲突与兼容性提醒**：
> 1. **防重名冲突 / 套娃软链**：建软链或复制前，先检查目标目录里是否已存在同名的 `resume-writer` 或 `mock-interview`（例如曾安装过第三方同名 skill）。如果目标文件夹已存在，`ln -s` 会把链接套进旧文件夹内部导致无法识别；请先备份或删除旧目录再执行安装。
> 2. **Git 版本提醒**：本仓库采用 Git SHA-256 对象格式；GitHub 当前文档要求 Git 2.30+，空 SHA-256 仓库克隆需要 Git 2.41+。如果旧客户端不支持，可从 GitHub 下载 ZIP 解压使用。

### 1. macOS / Linux 安装（软链，默认指向同一真身）

#### Antigravity（`~/.gemini/config/skills/`）

```bash
# 同时安装两个技能（推荐，开启跨技能协同）
mkdir -p ~/.gemini/config/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.gemini/config/skills/resume-writer
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.gemini/config/skills/mock-interview

# 或按需只装一个：
# ln -s /path/to/job-prep-skills/skills/resume-writer ~/.gemini/config/skills/resume-writer
# ln -s /path/to/job-prep-skills/skills/mock-interview ~/.gemini/config/skills/mock-interview
```

#### Claude Code（`~/.claude/skills/`）

```bash
mkdir -p ~/.claude/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.claude/skills/resume-writer
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.claude/skills/mock-interview
```

#### Codex / 通用 Agent Skills（`~/.agents/skills/`）

```bash
mkdir -p ~/.agents/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.agents/skills/resume-writer
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.agents/skills/mock-interview
```

若该工具版本支持对应目录，安装后新开会话即可发现（Codex 中也可提 `$resume-writer` 或 `$mock-interview`）；早期 Codex 版本的发现路径可能不同，请按该版本文档核对。

#### Cursor（`~/.cursor/skills/`）与 WorkBuddy（`~/.workbuddy/skills/`）

```bash
# Cursor（项目内启用可换成 <项目根>/.cursor/skills/）
mkdir -p ~/.cursor/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.cursor/skills/resume-writer
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.cursor/skills/mock-interview

# WorkBuddy（腾讯 CodeBuddy / WorkBuddy）
mkdir -p ~/.workbuddy/skills
ln -s /path/to/job-prep-skills/skills/resume-writer ~/.workbuddy/skills/resume-writer
ln -s /path/to/job-prep-skills/skills/mock-interview ~/.workbuddy/skills/mock-interview
```

### 2. Windows 安装（PowerShell，无需管理员权限）

Windows 下请不要用 `ln -s` 或直接双击运行 `.py`；用 PowerShell 的目录联接（`Junction`，免管理员权限）即可与仓库实时同步：

```powershell
# 示例以 Codex/通用 ~/.agents/skills 为例；按需把 $dest 换为下面任意工具目录：
#   Antigravity: "$HOME\.gemini\config\skills"
#   Claude Code: "$HOME\.claude\skills"
#   Codex/通用 : "$HOME\.agents\skills"
#   Cursor     : "$HOME\.cursor\skills"
#   WorkBuddy  : "$HOME\.workbuddy\skills"
$repo = "C:\path\to\job-prep-skills"
$dest = "$HOME\.agents\skills"
New-Item -ItemType Directory -Force -Path $dest | Out-Null

# 若只需单技能，保留对应那一行即可（若同名目录已存在，先确认备份并移除再建联接）
New-Item -ItemType Junction -Path "$dest\resume-writer" -Target "$repo\skills\resume-writer"
New-Item -ItemType Junction -Path "$dest\mock-interview" -Target "$repo\skills\mock-interview"
```

如果公司电脑限制创建目录联接，也可以直接复制文件夹：

```powershell
Copy-Item -Recurse -Force "$repo\skills\resume-writer" "$dest\resume-writer"
Copy-Item -Recurse -Force "$repo\skills\mock-interview" "$dest\mock-interview"
```

### 3. 鸿蒙（HarmonyOS PC / 平板 / 手机）与网页对话版（零安装）

- **本地终端 / Agent 环境**（鸿蒙电脑端支持 Agent Skills 与 Python 3 时）：将 `skills/resume-writer/` 或 `skills/mock-interview/` 复制到对应工具的技能目录即可。
- **网页对话与移动端（ChatGPT / Claude / Gemini / DeepSeek / Kimi / 豆包 / 通义千问 / 元宝，无需终端）**：直接打开 [docs/web-chat-prompt.md](docs/web-chat-prompt.md)，复制对应提示词即可使用；提示词会在需要时生成可复制的 `【求职档案存档】`，由用户在窗口间手动续接。生成的 HTML 简历与复盘报告已内置多系统字体栈，可在浏览器微调与打印导出 PDF。

---

## 仓库目录结构

```text
job-prep-skills/
├── README.md                                            # 本说明文档
├── AGENTS.md                                            # Agent 协作与仓库开发约定
├── LICENSE                                              # MIT 开源协议
├── .gitignore                                           # 屏蔽个人档案、本地产物与非 Skill 文件
├── docs/
│   └── web-chat-prompt.md                               # 网页对话版双提示词（免安装，含跨窗口存档块）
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

渲染与基础检查使用 **Python 3 标准库**。PDF 自动导出/文字检查会尝试使用已安装的可选渲染器或 PDF 工具；缺少时按各脚本说明降级。以下命令均假设在仓库根目录执行（安装后也可替换为技能绝对路径执行）。

> **跨系统 Python 调用提示**：macOS / Linux 请使用 `python3`；Windows 请使用 `python` 或 `py -3`（不要直接依赖 shebang 执行 `.py` 文件）。所有脚本已统一处理 Windows 控制台 UTF-8 输出、UTF-8 BOM 输入兼容与 `~` 家目录路径展开。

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

> **关于 PDF 导出**：默认直接在浏览器中打开生成的 HTML，点击顶栏「编辑模式」微调文字后点「导出 PDF」（纸张 A4、边距选「无」、勾选「背景图形」）即可得到可搜索、可复制的真文字 PDF。若本机已安装 Playwright Chromium、Chrome for Testing 或 WeasyPrint，`export_pdf.py` 会自动静默导出并生成预览图；脚本严格禁止唤起 Windows / macOS / Linux 系统自带 Google Chrome，无无头渲染器时优雅降级并清晰提示使用浏览器打印。

---

## 本地验证边界

维护者的回归测试与 Skill 评测文件目前由 `.gitignore` 排除，不包含在公开仓库中；从 GitHub 干净克隆的用户无法复现这些测试结果。不要把维护者本机的“通过”记录理解为当前公开版本已由 CI 验证。

## 开源协议

本项目采用 [MIT License](LICENSE) 开源。
