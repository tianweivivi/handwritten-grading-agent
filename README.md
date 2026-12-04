# Handwritten Report Grading Agent

Grade any scanned, handwritten student report against your own marking scheme — per-point scores, evidence-linked judgments, bilingual feedback, and an interactive review site where every score can be checked against the original page and edited.

**It is not tied to physics lab reports.** Any hand-written assessment works — lab reports, homework, field notes, open-book answers, problem sets — as long as you can describe your expectations in a clear `.tex` rubric (the plain-text file you already use for the official solution). One rubric file per assessment; the same agent grades all of them.

**The AI never invents the standard.** Your rubric drives every judgment; the model only finds evidence in the student's handwriting. Every uncertain judgment is flagged for you, and every score stays editable with a full audit trail.

---

## English

### What it does

- One scanned PDF per student → a score for each marking point, the reason behind every deduction, the total, and a **bilingual (Chinese/English) feedback document** for the student.
- A local **review site**: search a student, click any point, and the original scanned page appears beside it — verify, filter, and **edit scores with notes**; totals, feedback, and the class spreadsheet update instantly.
- **Model-agnostic**: any vision model behind an OpenAI-compatible API or Anthropic. Switching models is a config change; it can even follow your Codex CLI config automatically.
- **Resumable**: interrupted runs pick up where they left off — already-graded students are skipped at zero cost.
- **Multiple experiments in one workspace**, and results graded on **different computers merge with one command**.

### Quick start

```bash
# 1. Install (Windows: double-click deploy.bat · macOS/Linux:)
bash deploy.sh

# 2. Grade — pick your reports folder by number when prompted
python -m grader.run_batch --rubric <your-marking-scheme>.tex --config config.yaml

# 3. Review — search students, verify pages, edit scores
python -m grader.serve --out grading_out --port 7100
# → http://localhost:7100/review/
```

Docs: **[QUICKSTART.md](QUICKSTART.md)** (one page) · **[USAGE.md](USAGE.md)** (full bilingual guide, incl. multi-computer merging, re-grading, strict/lenient modes, troubleshooting).

### Repository layout

```
grader/            the agent (Python package: pipeline, providers, review site, prompts/)
deploy.bat         one-command setup for Windows
deploy.sh          one-command setup for macOS / Linux
config.example.yaml  model + grading configuration (no secrets)
USAGE.md           full user guide (bilingual)
QUICKSTART.md      one-page quick start (bilingual)
intro-5min-en.md   a ready-to-present 5-minute introduction script
LICENSE            MIT
```

Your API key is read from an environment variable, a local `.env` file, or `~/.codex/auth.json` — never hard-coded. Student reports and grades never leave your machine; nothing is uploaded anywhere except the report pages you send to your chosen model API.

---

## 中文说明

### 它能做什么

- **不限于物理实验报告**：任何手写作业都可以——实验报告、课后作业、野外记录、开卷作答、习题集……只要评分标准能用清晰的 `.tex` 评分点文件（也就是教师写官方答案用的那种纯文本文件）描述，批改 agent 就能批。每个实验/作业准备一份评分标准文件即可，同一套 agent 批所有作业。
- 一人一份手写报告扫描 PDF → 每个评分点的得分、失分原因、总分，以及给学生的**中英双语反馈文档**（先表扬优点 → 逐条失分点与修改建议 → 注意事项 → 鼓励结语）。
- 本地**可视化复核台**：搜索学生、点击任意评分点，右侧直接显示原始报告页面；可筛选"只看扣分点 / 只看待复核"，**改分带备注**，总分、反馈文档、成绩表即时联动更新，原始分数永久保留。
- **模型无关**：任何挂在 OpenAI 兼容 API 或 Anthropic 上的视觉模型（GPT、Claude、Kimi、DeepSeek、本地模型均可）；可配置为自动跟随 Codex CLI 的模型设置。
- **断点续批**：中断后重跑同一条命令即可，已批学生自动跳过，不重复消耗。
- 多实验共用工作区；**多台电脑批改的结果一条命令合并**到同一个复核台。

### 快速上手

```bash
# 1. 安装（Windows 双击 deploy.bat；macOS/Linux：）
bash deploy.sh

# 2. 批改 —— 出现文件夹列表时输序号选择
python -m grader.run_batch --rubric <你的评分标准>.tex --config config.yaml

# 3. 复核台 —— 搜索学生、核对原页、改分
python -m grader.serve --out grading_out --port 7100
# → http://localhost:7100/review/
```

详细文档：**[QUICKSTART.md](QUICKSTART.md)**（一页上手）· **[USAGE.md](USAGE.md)**（完整双语指南：多电脑合并、重批、从宽/从严、常见问题排查）。

### 说明

- **AI 不制定评分标准**：评分点、分值、判据、标准答案全部来自教师自己的 `.tex` 文件，模型只负责在学生纸面上找证据；每个判定带置信度，存疑的自动进入人工复核队列。
- API 密钥从环境变量、本地 `.env` 或 `~/.codex/auth.json` 读取，不写死在配置里；学生报告和成绩只存在你自己的电脑上。
- 本仓库不含任何真实评分标准和学生数据；请按 [USAGE.md](USAGE.md) 第 3 节「评分标准 `.tex` 格式」编写自己的评分点文件（`\mk{}` 任务头 + `\pt{}` 评分点）。
- 协议：MIT（见 [LICENSE](LICENSE)），教学用途可自由使用与修改。
