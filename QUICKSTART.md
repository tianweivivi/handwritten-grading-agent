# 快速上手 · Quick Start

批改手写实验报告，四步搞定。详细说明见 [USAGE.md](USAGE.md)。
Grade handwritten lab reports in four steps. Full details in [USAGE.md](USAGE.md).

---

## ① 装依赖 / Install（一次）

**一键部署 / One-shot**：Windows 双击 `deploy.bat`；macOS 跑 `bash deploy.sh`。
自动建虚拟环境并装依赖。/ Creates the venv and installs everything.

或手动 / or manually:

```bash
pip install openai pyyaml pillow
```

## ② 放报告 + 评分标准 / Prepare

- 同一实验的报告 PDF 放一个文件夹（一人一份，如 `reports-Lab1/`）
  One folder per experiment, one PDF per student (e.g. `reports-Lab1/`)
- 评分标准 `.tex` 放项目目录（如 `<your-marking-scheme>.tex`）
  The `.tex` marking scheme in the project folder (e.g. `<your-marking-scheme>.tex`）

## ③ 批改 / Grade

```bash
python -m grader.run_batch --rubric <your-marking-scheme>.tex --config config.yaml
```

出现文件夹列表时输序号回车，等它跑完（每人约 1–2 分钟）。
Pick the reports folder by number when prompted; wait until done (~1–2 min per student).

已批过的自动跳过；中断后重新执行同一条命令即可续批。
Already-graded students are skipped; re-run the same command to resume after an interruption.

## ④ 打开复核台 / Review

```bash
python -m grader.serve --out grading_out --port 7100
```

浏览器打开 `http://localhost:7100/review/`：
Open `http://localhost:7100/review/` in your browser:

| 操作 / To do | 方法 / How |
|---|---|
| 找学生 / find a student | 顶部搜索框输姓名或学号 / type name or ID in the search box |
| 看原始报告 / see the original page | 点任意评分点，右侧显示扫描页，可翻页 / click a point; pages show on the right |
| 只看扣分 / lost points only | 勾"只看扣分点" / tick "Lost only" |
| 复核存疑判定 / review uncertain points | 勾"只看待复核" / tick "Needs review" |
| 改分 / edit a score | 点开评分点 → 输入新分数 → 保存 / open a point → enter score → Save |

改分自动同步到总分、反馈文档和成绩表。每次更新页面后按 **Ctrl+F5** 刷新。
Edits sync to totals, feedback docs and the CSV automatically. Press **Ctrl+F5** after updates.

---

**密钥 / API key**：优先读环境变量，其次 `.env`、再次 `~/.codex/auth.json`，不用单独配置。
Env var first, then `.env`, then `~/.codex/auth.json` — nothing extra to set up.
**换模型 / switch models**：改 `config.yaml`（或用 `from_codex: true` 跟随 Codex 配置）。
Edit `config.yaml` (or set `from_codex: true` to follow the Codex CLI config).
