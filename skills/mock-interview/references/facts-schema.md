# 个人私有事实档案与错题本规范（facts.yaml Schema）

> `~/.career-vault/facts.yaml` 是 `mock-interview` 与 `resume-writer` 约定共享的**本地事实源**，采用一致的 **13 键结构**。跨技能读取依赖两个宿主都能访问同一路径；Skill 本身不提供文件系统权限或后台同步。

---

## 一、目录布局与隐私隔离

### 默认目录：`~/.career-vault/`

个人档案默认存放在用户主目录的隐藏文件夹 `~/.career-vault/`，与工作代码仓库分开。它是普通本地文件，默认不加密，其中可能含有手机号、完整履历和面试记录。保存前提醒用户检查本机账户权限；共享设备上应限制目录与文件访问权限，或改用加密存储。换工具续接还要求新工具可访问同一路径。

```text
~/.career-vault/
├── facts.yaml                     # 唯一事实底稿（13 个标准顶层键，含跨技能 resume_feedback_queue）
├── interview-log.md               # 模拟面试错题本、薄弱点与表达习惯成长档案
├── reports/                       # 可选：按场次留档的单文件 HTML/PDF 复盘报告
│   └── 2026-06-20-bytedance-backend.html
└── versions/                      # 若安装了 resume-writer，由其管理的分岗位简历目录（mock-interview 不直接覆写）
    └── <company-role>/
```

### 独立建档与直奔面试延迟确认流程

1. **检测续接**：只有在宿主提供本地读权限且用户请求使用档案时，才检查 `~/.career-vault/facts.yaml`（或用户提供的自定义路径）与同级 `interview-log.md`；存在则加载，不再重复询问路径。
2. **直奔面试延迟建档**：若用户带着简历/背景和明确设定直接开练，且本地尚无 `facts.yaml`，**先不弹建档路径卡，直接开始第 1 题**；等面试结束准备保存 `interview-log.md` 或回写简历待修队列时，再一次性弹出路径确认卡（默认 `~/.career-vault/` / 自定义本地目录 / 本次不落盘）。
3. **未装 `resume-writer` 时的独立初始化**：仅在宿主有本地写权限且用户确认保存路径后执行。
   - 复制 [../templates/facts-template.yaml](../templates/facts-template.yaml) 的 13 键骨架到目标路径（默认 `~/.career-vault/facts.yaml`）。
   - 填写 `vault_meta`（`vault_path`、`created_at`、`updated_at`、`default_lang`），将用户本场提供的简历或口述背景按真实边界拆入 `profile`、`education`、`experience`、`projects` 等基础段；已确认事实写入 `confirmed_claims`，追问中口径存疑的条目写入 `pending_claims`，用户确认的改简历建议追加至 `resume_feedback_queue`。
4. **纯对话无文件系统降级**：当宿主无本地读写权限时，在复盘末尾输出干净可读的 `interview-log.md` 片段、可复制的简历修改句与增量 YAML 块，方便用户自行留档。
5. **隐私与版本控制底线**：
   - 提醒用户脱敏身份证号、详细住址、客户敏感名称与未公开商业机密。
   - 绝不将个人档案或面试复盘写入当前工作代码仓库；绝不自动执行 `git init / add / commit / push`。

---

## 二、三条底层铁律

1. **背调硬信息逐字锁死**：以下字段会被 HR 和背调机构逐字核验，AI **只能照录用户原文**，不得自行“补全全称”“纠正专业名”“润色职位抬头”或修改起止年月：
   - `profile.name`、`profile.phone`、`profile.email`
   - `education[].school`、`degree`、`major`、`dates`、`gpa`
   - `experience[].company`、`role`、`dates`
   - `campus[].org`、`role`、`dates`
   - `awards[].name`、`issuer`、`date`
2. **`confirmed_claims` 与 `pending_claims` 物理隔离**：
   - 只有用户明确确认过的真实事实才能进入 `confirmed_claims`，作为面试深挖基准与示范改答素材。
   - 追问中发现口径存疑的数字、待核实问题或暂未证实的估算，一律放入 `pending_claims`；严禁把待确认猜测包装成确凿成绩写进示范改答或建议替换句。
3. **JD 信息与个人事实隔离**：
   - 目标岗位的 JD 要求和公司面经是考场外部要求，绝不直接写入 `facts.yaml` 的 `skills` 或 `confirmed_claims`。

---

## 三、顶层结构（13 个标准键，与 `resume-writer` 100% 对齐）

`facts.yaml` 固定使用以下 **13 个顶层键**（配套空白模板见 [../templates/facts-template.yaml](../templates/facts-template.yaml)）。书写时统一采用标准 2 空格缩进的块级 YAML（避免锚点 `&/*` 和复杂单行花括号对象），确保零依赖 Python 脚本在两个技能之间稳定互通。

| 顶层键 | 类型 | 作用说明 |
| :--- | :--- | :--- |
| `schema_version` | string | 固定为 `"1.0"`，用于后续结构演进兼容 |
| `vault_meta` | mapping | 档案元信息：`vault_path`、`created_at`、`updated_at`、`last_confirmed_at`、`default_lang`（`zh`/`en`） |
| `profile` | mapping | 基本信息：`name`、`phone`、`email`、`location`、`target_roles`、`links`（`[{label, url}]`）、`work_authorization`（可选）、`photo_path`（可选） |
| `education` | list | 教育背景：`id`、`school`、`degree`、`major`、`dates`、`gpa`、`honors`、`courses`、`verified` |
| `experience` | list | 工作与实习经历：`id`、`company`、`role`、`dates`、`location`、`employment_type`、`context`（一句话业务背景）、`verified` |
| `projects` | list | 项目经历：`id`、`name`、`role`、`dates`、`linked_experience_id`、`context`（一句话项目背景）、`artifacts`、`verified` |
| `campus` | list | 校园组织、社团与志愿经历：`id`、`org`、`role`、`dates`、`context`、`verified` |
| `skills` | list | 技能分组：`category`、`items`、`evidence_ref`（关联证明该技能真实用过的 `claim_id`） |
| `awards` | list | 奖项与证书：`id`、`name`、`issuer`、`date`、`level`、`verified` |
| `confirmed_claims` | list | 全部**已确认**的经历要点、成果陈述与定位总结（面试拆雷、项目深挖与示范改答的唯一事实来源） |
| `pending_claims` | list | 全部**待核实**的模糊点、缺失数字与追问记录（严禁冒充确凿事实写入示范改答或简历） |
| `display_preferences` | mapping | 全局展示偏好、风格设置与隐私过滤规则（含 `hidden_sections`、`hidden_entry_ids`） |
| `resume_feedback_queue` | list | 跨技能待处理建议：宿主可写且用户确认保存后由 `mock-interview` 写入；用户请求续接且宿主可读时，`resume-writer` 检查并询问是否应用 |

---

## 四、`confirmed_claims`、`pending_claims` 与 `resume_feedback_queue` 定义

### 1. 已确认条目（`confirmed_claims`）

```yaml
- claim_id: "exp-01-b1"
  section: "experience"            # profile | education | experience | projects | campus | skills | awards | summary
  parent_id: "exp-01"              # 对应的 experience/projects/campus/education 条目 id，全局项可为 null
  claim: "重构订单对账跑批脚本，将运营每周手工核对耗时从约 4 小时降至 30 分钟以内"
  action_verb_level: "own"         # support | participate | own | drive | lead
  source: "user"                   # user | resume | artifact | derived
  confidence: "high"               # high | medium | low
  evidence:
    - "候选人确认本人独立编写并维护该 Python 对账脚本"
    - "耗时变化来自运营团队周报记录，按保守估算口径表述"
  metric_status: "estimated"       # verified | estimated | unverified | not_applicable
  metric_note: "按月度复盘记忆保守估算，简历中需保留“约”字"
  interview_risk: "deep_dive"      # ace | deep_dive | minefield
  confirmed_at: "2026-06-18"
  include_in_resume: true          # 可选，默认 true；false 表示从正式简历隐藏
  allowed_target_roles: []         # 可选，空列表表示不限岗位
  allowed_project_ids: []          # 可选，非空时仅限在指定项目条目下引用
```

### 2. 待确认条目（`pending_claims`）

```yaml
- pending_id: "pend-01"
  section: "projects"
  parent_id: "proj-01"
  raw_text: "旧简历写“异常发现率提升 30%”，追问时未说明基线与统计周期"
  question: "这个 30% 是按单量还是按工单数统计？是否有后台截图或复盘依据？"
  reason: "metric_unverified"
  source: "resume"
  created_at: "2026-06-18"
```

### 3. 跨技能简历反馈队列（`resume_feedback_queue`）

由 `mock-interview` 在面后复盘且**经用户明确确认保存**后追加；若后续 `resume-writer` 可访问此档案且用户请求续接，它会检查这些待处理项：

```yaml
resume_feedback_queue:
  - feedback_id: "fb-01"
    kind: "downgrade_or_remove"      # downgrade_or_remove | gold_mine | clarify_metric
    target_claim_id: "exp-01-b1"     # 对应 confirmed_claims 中的 claim_id，新增素材可留空 ""
    source_session: "2026-06-20-字节跳动-后端开发"
    summary: "二层追问中分库分表压测口径讲不清，建议降级为真实参与范围"
    proposed_text: "参与订单表按商户分库后的查询接口适配与回归验证"
    status: "open"                   # open | applied | dismissed
    created_at: "2026-06-20"
```

**字段语义与写入边界**：
- `feedback_id`：顺序递增编号（`fb-01`、`fb-02`…），追加时检查已有最大编号避免冲突。
- `kind`：
  - `downgrade_or_remove`：以面修简——二层追问扛不住，建议降级动词/范围或从简历暂隐。
  - `gold_mine`：挖矿反哺——追问中口述冒出且经用户核实的真实亮点，建议补写进简历。
  - `clarify_metric`：口径澄清——事情真做过但原指标表述易误解，建议补清限定词或改保守估算。
- `target_claim_id`：命中已有 `confirmed_claims` 时填对应 `claim_id`；新增独立素材或尚未建立 `claim_id` 时留空 `""`（绝不伪造不存在的 ID）。
- `status`：`mock-interview` 写入时固定为 `"open"`；待 `resume-writer` 提示用户处理后由其改为 `"applied"` 或 `"dismissed"`。
- **职责边界**：`mock-interview` **只写入 `facts.yaml`（含 `resume_feedback_queue`）与 `interview-log.md`**，绝不直接覆写 `~/.career-vault/versions/` 下由 `resume-writer` 生成的历史简历文件；同时在对话中直接给出 `proposed_text` 方便未装 `resume-writer` 的用户手动复制替换。

### 4. 核心枚举权威说明

1. **`action_verb_level`（动词贡献阶梯）**：`support`（协助/支持）< `participate`（参与/配合）< `own`（负责/独立完成）< `drive`（推动/协调落地）< `lead`（主导/统筹决策）。
2. **`metric_status`（数字核验状态）**：`verified`（有据可查实数）/ `estimated`（用户认可的保守估算，保留“约/近/超”）/ `unverified`（记不清口径，禁止当实数用）/ `not_applicable`（交付物、范围或流程变化）。
3. **`interview_risk`（面试火力等级）**：`ace`（核心王牌，主动展开）/ `deep_dive`（高频深挖，必追 2–3 层）/ `minefield`（易崩雷区，拆雷头号重点）。
4. **`source`（事实来源）**：`user`（本人陈述/确认）/ `resume`（原简历文本）/ `artifact`（代码库、作品集、证书等可核验材料）/ `derived`（对已有事实的保守归纳）。`source` 只说明素材来源；任何进入 `confirmed_claims` 的归纳仍需用户明确确认没有改变事实边界。

---

## 五、展示权限尊重与 `interview-log.md` 布局

### 1. 隐私与隐藏项读取规则

在读取已有 `facts.yaml` 准备模拟面试时，尊重用户在档案里设置的展示开关：
- 标为 `include_in_resume: false` 或位于 `display_preferences.hidden_entry_ids` / `hidden_sections` 的经历，默认**不在用户投出去的简历上**；除非用户本轮亲口贴出或主动要求练它，否则面试官不假装“你在简历上写了这段”来追问。
- 但如果用户在私下备考中主动问起如何解释空窗、短经历或隐藏经历，可结合这些信息帮你提前备好诚实稳妥的应对口径。

### 2. `interview-log.md` 错题本结构概览

与 `facts.yaml` 存放在同一目录（默认 `~/.career-vault/interview-log.md`），固定包含四个板块（完整 Markdown 模板与二刷机制见 [interview-report-and-loop.md](interview-report-and-loop.md)）：
1. **历史场次总览**：日期、目标公司/岗位、模式与风格、综合分、本次练习结论、核心失分主题。
2. **待攻克弱项题库**：题号（`W-01`…）、记录日期、关联要点、原题、当场状态（`🚨 崩` / `⚠️ 一般`）、失分原因、5–7 个脱稿关键字、练习状态（`待二刷` / `已攻克`）。
3. **反复出现的表达毛病**：累计出现次数与具体纠偏动作（如“前 40 秒绕背景不先给结论”）。
4. **待补事实与知识清单**：需回查原始口径的条目与待补业务/反问功课。
