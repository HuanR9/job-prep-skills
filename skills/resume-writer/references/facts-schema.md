# 个人私有事实档案规范（13 键 facts.yaml Schema）

> `facts.yaml` 是求职者的**本地唯一事实源（Single Source of Truth）**。不同岗位的视觉版 HTML、筛选系统纯文本版（ATS）和 PDF 可从这里派生；跨工具续接依赖宿主具备同一路径的本地读写权限，不由 Skill 自动提供同步能力。

---

## 一、目录布局与隐私隔离

### 默认目录：`~/.career-vault/`

个人档案默认存放在用户主目录的隐藏文件夹 `~/.career-vault/`，与工作代码仓库分开。它是普通本地文件，默认不加密，其中可能含有手机号和完整履历。保存前提醒用户检查本机账户权限；共享设备上应限制目录与文件访问权限，或改用加密存储。换工具续接还要求新工具可访问同一路径。

```text
~/.career-vault/
├── facts.yaml                     # 唯一事实底稿（13 键：硬事实 + 证据分级 + 展示权限 + 跨技能反馈队列）
├── interview-log.md               # 可选：若用户同时使用配套 mock-interview 技能，由其维护的错题本
└── versions/
    ├── master/                    # 通用母版渲染产物
    │   ├── resume.json
    │   ├── resume-visual.html
    │   ├── resume-ats.html
    │   └── resume.pdf             # 可选，具备本地无头渲染器时生成
    └── <company-role>/            # 按目标岗位独立存档（例如 bytedance-ai-pm/）
        ├── jd.md                  # 岗位说明原文与拆解记录（绝不混入 facts.yaml）
        ├── resume.json            # 本岗位定制版结构化渲染数据
        ├── resume-visual.html
        ├── resume-ats.html
        └── resume.pdf             # 可选
```

### 首次建档与自定义路径流程

1. 仅在宿主确实能访问本地文件且用户请求使用档案时，检查 `~/.career-vault/facts.yaml`（或用户本轮提供的自定义路径）；存在则加载，并检查 `resume_feedback_queue` 是否有 `status: "open"` 的待处理项（详见第七节）。
2. 若尚无任何档案，用一张决策选择卡确认存放方式：
   - **默认 `~/.career-vault/`（推荐）**：与代码库分开；仅在各宿主均有权限时复用。
   - **自定义本地路径**：用户指定目录后，将实际路径记入 `vault_meta.vault_path`，后续同会话沿用该路径。
   - **纯对话无文件系统模式**：当运行环境无法读写本地文件时，在对话中维护可读的 `facts.yaml` 摘要块，阶段结束时输出完整 YAML 供用户自行保存，下次贴回来即可续接。
3. **隐私与版本控制底线**：
   - 采集前提醒用户脱敏身份证号、详细住址、客户敏感名称与未公开商业机密。
   - 严禁将个人简历或 `facts.yaml` 写入当前工作代码仓库；严禁自动执行 `git init / add / commit / push`，如需版本管理仅提示用户自行操作。

---

## 二、三条底层铁律

1. **背调硬信息逐字锁死**：以下字段会被 HR 和背调机构逐字核验，AI **只能照录用户原文**，不得自行“补全全称”“纠正专业名”“润色职位抬头”或调整起止年月：
   - `profile.name`、`profile.phone`、`profile.email`
   - `education[].school`、`degree`、`major`、`dates`、`gpa`
   - `experience[].company`、`role`、`dates`
   - `campus[].org`、`role`、`dates`
   - `awards[].name`、`issuer`、`date`
2. **`confirmed_claims` 与 `pending_claims` 物理隔离**：
   - 只有用户明确确认过的事实，才能进入 `confirmed_claims` 并参与最终简历生成。
   - 旧简历里说不清口径的数字、JD 缺口引出的待核实问题、尚未验证的推测，一律放在 `pending_claims`；在用户核实并转移前，**绝不允许进入任何视觉版、纯文本版简历或对外交付物**。
3. **JD 信息与个人事实隔离**：
   - 目标 JD 提到的技术栈、业务词、行业要求只保存在 `versions/<company-role>/jd.md`，绝不能直接写进 `facts.yaml` 的 `skills` 或 `confirmed_claims`。

---

## 三、顶层结构（13 个标准键）

`facts.yaml` 固定使用以下 **13 个顶层键**（配套空白模板见 [facts-template.yaml](../templates/facts-template.yaml)）。书写时请使用标准 2 空格缩进的块级 YAML（避免锚点 `&/*` 和复杂单行花括号对象），确保零依赖脚本 `scripts/check_delivery.py` 能稳定读取硬事实字段进行核验。若读取到早期旧版 12 键档案（缺少 `resume_feedback_queue`），自动将其视为空列表 `[]`，向后兼容。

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
| `confirmed_claims` | list | 全部**已确认**的经历要点、成果陈述与定位总结（简历正文的唯一来源） |
| `pending_claims` | list | 全部**待核实**的模糊点、缺失数字与追问记录（严禁进入任何最终交付物） |
| `display_preferences` | mapping | 全局展示偏好、风格设置与隐私过滤规则 |
| `resume_feedback_queue` | list | 跨技能闭环队列：由配套模拟面试技能写入的待改简历建议，本技能启动时读取并经用户确认后应用或忽略 |

---

## 四、`confirmed_claims`、`pending_claims` 与 `resume_feedback_queue` 字段定义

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
  include_in_resume: true          # 可选，默认 true；false 则在所有简历和摘要中隐藏
  allowed_target_roles: []         # 可选，空列表表示不限岗位
  allowed_project_ids: []          # 可选，非空时仅允许在指定项目条目下引用
```

### 2. 待确认条目（`pending_claims`）

```yaml
- pending_id: "pend-01"
  section: "projects"
  parent_id: "proj-01"
  raw_text: "旧简历写“转化率提升 30%”，未说明基线与统计周期"
  question: "这个 30% 是点击到下单还是注册到付费？统计周期多长，面试被问到能否讲清口径？"
  reason: "metric_unverified"
  source: "resume"
  created_at: "2026-06-18"
```

### 3. 跨技能闭环待处理项（`resume_feedback_queue`）

```yaml
- feedback_id: "fb-01"
  kind: "downgrade_or_remove"      # downgrade_or_remove | gold_mine | clarify_metric
  target_claim_id: "exp-01-b1"     # 对应 confirmed_claims 中的 claim_id，新增素材可留空 ""
  source_session: "2026-06-20-字节跳动-后端开发"
  summary: "二层追问中分库分表压测口径讲不清，建议降级为真实参与范围"
  proposed_text: "参与订单表按商户分库后的查询接口适配与回归验证"
  status: "open"                   # open | applied | dismissed
  created_at: "2026-06-20"
```

### 核心枚举权威说明

1. **`section`（归属板块）**：`profile`、`education`、`experience`、`projects`、`campus`、`skills`、`awards`、`summary`。空板块保持空列表，不用占位词凑数。
2. **`source`（事实来源）**：
   - `user`：候选人亲口陈述或明确确认。
   - `resume`：候选人提供的原始简历文本。
   - `artifact`：代码仓库、作品集、上线页面、成绩单、证书或报表等可核验材料。
   - `derived`：仅用于 `summary` 等对已有已确认事实的保守归纳，绝不能凭空引入新事实。`source` 只说明素材来源；进入 `confirmed_claims` 前仍须由用户明确确认归纳没有改变事实边界。
3. **`confidence`（置信度）**：
   - `high`：来源清晰且前后一致，可直接入稿。
   - `medium`：有来源但口径模糊，需先经用户复核确认并将 `confidence` 升级为 `high` 后才能入稿。
   - `low`：来源存疑、过时或与其他记录冲突，入稿前必须核实或移入 `pending_claims`。
4. **`metric_status`（数字核验状态）**：
   - `verified`：数字、比例、规模有明确出处（报表/后台/文档）。
   - `estimated`：用户明确认可的保守估算，入稿必须保留“约 / 近 / 超”等限定词。
   - `unverified`：来源不明或记不清的数字，**禁止直接写入最终简历**，须降级为定性证据或移入 `pending_claims`。
   - `not_applicable`：定性成果或交付物陈述，无数字指标。
5. **`action_verb_level`（动词贡献上限）**：按真实角色严格分五档，不可为了“显得高级”越级拔高：
   - `support`（协助/支持）< `participate`（参与/配合）< `own`（负责/独立完成）< `drive`（推动/协调落地）< `lead`（主导/统筹决策）。
6. **`interview_risk`（面试火力等级，供配套模拟面试技能衔接）**：
   - `ace`（核心王牌）：证据扎实、细节饱满，面试中可主动引导深挖。
   - `deep_dive`（高频深挖）：带关键数字、强动词或直击 JD 核心要求，面试官大概率连追 2–3 层。
   - `minefield`（易崩雷区）：口径偏模糊、跨界迁移或团队边界敏感，投前建议压测或降级改写。
7. **`resume_feedback_queue[].kind` 与 `status`**：
   - `downgrade_or_remove`：模拟面试中扛不住二层追问的条目，建议降级动词、收窄范围或移出简历。
   - `clarify_metric`：数字口径模糊，建议补清统计口径或改写为保守估算/交付物。
   - `gold_mine`：面试口述中冒出的真实高光细节，建议确认后补充进 `confirmed_claims` 与简历。
   - `status`：`open`（待处理，启动时提醒） / `applied`（已确认并写入档案） / `dismissed`（用户明确决定不采纳，不再重复提醒）。

---

## 五、字段级展示权限与隐私裁决

`display_preferences` 与单条 claim 上的展示开关共同生效，冲突时按**更严格（更保守）**的一侧执行：

- `include_in_resume: false`：**最高优先级排除**。该条目保留在 `facts.yaml` 里供私下分析，但绝不能出现在任何简历正文、技能列表、项目描述或 `summary` 概括里（避免换种说法曲线泄露）。
- `display_preferences.hidden_entry_ids`：整段隐藏某个 `experience` / `projects` / `campus` 条目及其全部子 claim。
- `display_preferences.hidden_sections`：整块隐藏某个板块（如 `campus`、`awards`）。
- `allowed_project_ids`：当列表非空时，该事实只能用于所列项目 ID 内，不能挪到其他经历或全局简介。
- `allowed_target_roles`：当列表非空时，该条目仅在对应目标岗位定制版中出现。
- **诊断口径区分**：私下做 JD 差距分析时，把“用户具备且有证据，但选择隐藏”和“真正缺乏证据”分开记录，不把隐藏项误判为能力缺失。

---

## 六、从 `facts.yaml` 组装渲染 JSON（对接 `scripts/render_resume.py`）

调用 `scripts/render_resume.py` 生成网页版或 ATS 版前，按以下过滤闸门从 `facts.yaml` 导出目标版本的 `resume.json`：

1. **准入过滤**：只取 `confirmed_claims` 中同时满足 `include_in_resume != false`、`confidence == "high"`、`metric_status != "unverified"`、且未被 `hidden_sections` / `hidden_entry_ids` / `allowed_target_roles` 排除的条目；`pending_claims` 与未应用的 `resume_feedback_queue` 绝不直接混入导出。
2. **硬事实原样映射**：`profile`、`education`、`experience`、`projects`、`campus`、`awards` 的硬事实字段直接从 `facts.yaml` 拷贝，不二次改写。
3. **目标 JSON 契约字段**：
   - `lang`: `"zh"` 或 `"en"`
   - `profile`: `{name, target_role, phone, email, location, links: [{label, url}], work_authorization, photo_data_uri}`（`work_authorization` 仅海外投递需要时传入；`photo_data_uri` 仅当 `display_preferences.show_photo` 为 `true` 时传入）
   - `summary`: 由 `section == "summary"` 的已确认条目生成
   - `sections_order`: 按候选人资历与目标 JD 动态排序（如 `["summary", "experience", "projects", "education", "skills", "awards"]`）
   - `education`: `[{school, degree, major, dates, gpa, details: []}]`（`gpa` 可选）
   - `experience`: `[{company, role, dates, location, context, bullets: []}]`
   - `projects`: `[{name, role, dates, context, bullets: []}]`
   - `campus`: `[{org, role, dates, context, bullets: []}]`（`context` 可选）
   - `skills`: `[{category, items: []}]`
   - `awards`: `[{name, issuer, date}]`

---

## 七、档案写入与 `resume_feedback_queue` 消费规则

1. **常规写简历定稿后**：把新核实的事实写入 `confirmed_claims`，顺手标注 `interview_risk`，更新 `confirmed_at`、`vault_meta.updated_at` 与 `vault_meta.last_confirmed_at`；仍存疑的留在 `pending_claims`。
2. **启动消费 `resume_feedback_queue`（跨技能闭环）**：
   - `resume-writer` 启动加载 `facts.yaml` 时，扫描所有 `status == "open"` 的队列条目；**绝不未经确认静默改动简历或档案**。
   - 通过 [interaction-protocol.md](interaction-protocol.md) 的「启动闭环确认卡」用自然中文展示给用户（不露底层字段名），按用户的选择处理：
     - **应用 `downgrade_or_remove` / `clarify_metric`**：原地更新 `target_claim_id` 对应的 `confirmed_claims` 条目（调整 `claim`、`action_verb_level`、`metric_status`、`interview_risk`，或若用户选择删除则设 `include_in_resume: false`），并将队列该项 `status` 更新为 `"applied"`；随后重新渲染当前目标岗位版本，**不要静默覆盖其他已投递的历史岗位目录**。
     - **应用 `gold_mine`**：将用户确认的真实细节新增或合并至 `confirmed_claims`（`source: "user"`，补齐 `evidence` 与 `confirmed_at`），并将队列该项 `status` 更新为 `"applied"`。
     - **跳过本次**：保持 `status: "open"`，下次启动继续提醒。
     - **忽略不再提醒**：将对应队列项 `status` 更新为 `"dismissed"`，保持原简历不变。
   - 每次写入后同步更新 `vault_meta.updated_at`。
