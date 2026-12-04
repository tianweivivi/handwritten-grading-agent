# 手写实验报告批量批改器 · 使用说明
# Handwritten Lab Report Grader · User Guide

一人一份扫描版手写报告 PDF × `.tex` 评分点文件 → 逐点评分、失分原因、总分、双语反馈、可视化复核台。
模型无关：任何挂在 OpenAI 兼容 API 或 Anthropic API 上的视觉模型都能用。

One scanned handwritten report PDF per student × a `.tex` marking scheme → per-point scores,
deduction reasons, totals, bilingual feedback, and an interactive review site.
Model-agnostic: any vision model on an OpenAI-compatible or Anthropic API works.

---

## 1. 环境准备 / Setup

需要 Python 3.11+。**一键部署**（推荐 / recommended）：

Requires Python 3.11+. **One-shot deploy** (recommended):

```bash
# Windows：双击 deploy.bat，或
# Windows: double-click deploy.bat, or run:
deploy.bat

# macOS / Linux：
# macOS / Linux:
bash deploy.sh
```

自动完成：检查 Python 版本 → 建虚拟环境 `.venv` → 装依赖 → 生成 `config.yaml`。
It checks the Python version, creates a `.venv`, installs dependencies, and generates `config.yaml`.

> 用了一键部署后，运行命令前激活虚拟环境（或直接用 `.venv` 里的 Python）：
> After the one-shot deploy, activate the venv first (or call the venv's Python directly):
> ```bash
> .venv\Scripts\activate        # Windows
> source .venv/bin/activate     # macOS / Linux
> ```

手动安装 / Manual install：

```bash
pip install openai pillow        # 必需 / required
pip install pyyaml               # 配置是 YAML 时需要 / needed if your config is YAML
pip install anthropic            # 只有用 Claude 时才需要 / only for Claude
```

**API 密钥**按以下优先级自动查找（任一命中即可）：

**API keys** are resolved automatically, first match wins:

1. 环境变量 / Environment variable（如 `$env:AZURE_OPENAI_KEY="sk-..."`）
2. 项目目录下的 `.env` 文件（`KEY=VALUE` 一行一个）/ a `.env` file in the project folder
3. `~/.codex/auth.json`（Codex CLI 的密钥文件）/ the Codex CLI key file

---

## 2. 配置 / Configuration

复制 `config.example.yaml` 为 `config.yaml`：

```yaml
model:
  provider: "openai_compat"
  from_codex: true                # 模型名和地址从 ~/.codex/config.toml 自动读取
  api_key_env: AZURE_OPENAI_KEY
  params: {temperature: 0.2}
  timeout: 300

grading:
  strictness: lenient             # lenient=从宽(默认) | strict=从严
  image_max_side: 1600            # 页面图像长边像素；调小省 token，建议 1200–1600
  max_tokens: 8192
  json_mode: true                 # 端点不支持 JSON 模式时改 false
```

- **`from_codex: true`**：模型名和 `base_url` 跟随 Codex CLI 的配置（`~/.codex/config.toml`），在 Codex 里换模型这里自动跟着换。要固定模型就删掉这行，手动写 `base_url` + `model`（Azure 填**部署名**，不是模型名）。
  With `from_codex: true`, model and base_url follow the Codex CLI config — switching models in Codex switches them here. To pin a model, remove this line and set `base_url` + `model` manually (on Azure use the **deployment name**, not the model name).
- 换其他厂商（OpenAI / DeepSeek / Moonshot / Qwen / vLLM / Ollama）：`provider` 保持 `openai_compat`，改 `base_url`、`api_key_env`、`model` 三项即可。Claude 用 `provider: anthropic`。

---

## 3. 评分标准 `.tex` 格式 / Marking-scheme Format

解析器识别两种命令 / The parser recognizes two commands:

```latex
\subsection{Task 1.1: Pendulum period \mk{10}}   % 任务头：\mk{总分}
% 任务的标准答案写在这里（第一个 \item 之前的普通文本）
\item \pt{3 marks} Records at least 5 periods per timing. [-- 部分给分：3 次=1分，5 次=3分]
\item \pt{4 marks} Uncertainty of the mean is correctly propagated.
```

- `\subsection{... \mk{K}}`（或 `\subsection*{... \mk{K}}`）= 一个任务，K 是该任务总分；任务标题到第一个 `\item` 之间的文字作为**标准答案**。
  A task header; text between the header and the first `\item` becomes the **model answer**.
- `\item \pt{K marks} 判据文字` = 一个评分点；判据里写 `[-- ...]` 可附加部分给分说明，会原样注入提示词。
  A marking point; append partial-credit tiers as `[-- ...]` and they are injected into the grading prompt verbatim.
- 其他样式的 `.tex` 需小改 `grader/rubric_parser.py`（解析警告会打印在批改开头）。
  Other `.tex` layouts need small changes in `grader/rubric_parser.py` (parse warnings print at the start of a run).

---

## 4. 批改一批报告 / Grading a Batch

把同一实验的报告 PDF（一人一份，文件名建议 `姓名学号.pdf`）放进一个文件夹，如 `reports-Lab1/`。评分标准用 `.tex`（或预先解析好的 `.json`）。

Put one PDF per student in a folder (e.g. `reports-Lab1/`). The marking scheme is a `.tex` file (or a pre-parsed `.json`).

```bash
# 交互模式：自动列出当前目录下所有含 PDF 的文件夹，输序号选择
# Interactive: lists every folder containing PDFs, pick by number
python -m grader.run_batch --rubric <your-marking-scheme>.tex --config config.yaml

# 或直接指定 / or point at it directly
python -m grader.run_batch --pdfs reports-Lab1 --rubric <your-marking-scheme>.tex --config config.yaml
```

运行中输出（全部中英双语）：

Typical output (bilingual):

```
请选择要批改的报告文件夹 / Select a reports folder:
  1. reports-Lab1/  (36 份 PDF / PDFs)
输入序号，或直接输入文件夹路径 / Enter a number or type a folder path: 1
36 份 PDF | 文件夹: reports-Lab1/ | 模型: openai_compat/gpt-5.6-terra-1
[done] AnLi2578877: 94/100 | tokens 279071+14272 | 待复核 / flagged 4 | 87s
[review] 可视化复核台 / review site: ...\grading_out\review
启动预览 / start preview: python -m grader.serve --out grading_out --port 7100
```

- `flagged` = 模型置信度不是 high、**建议人工复核**的评分点数量（不是扣分数量）。
  `flagged` = the number of points the model is unsure about and recommends for **manual review** (not a deduction count).
- 断点续批：已有成绩的自动 `[skip]`，中断后重跑不会重复花 token。
  Resumable: students with existing results are `[skip]`ped — re-running after an interruption costs nothing.

### 产物 / Outputs（在 `grading_out/<实验文件夹>/` 下）

| 文件 / file | 内容 / content |
|---|---|
| `<学生>.json` | 结构化结果：每点得分、置信度、中英反馈与建议、原始分数、改分备注、页码映射、token 用量 |
| `<学生>.md` | 教师版报告：分项得分、逐点判定、待复核清单 |
| `<学生>_feedback.md` | 学生版反馈：优点 → 失分点与建议 → 注意事项 → 鼓励结语，**中英双语** |
| `batch_summary.csv` | 全班总分、token、flagged 一览（含实验文件夹列） |
| `review/` | 可视化复核台（见第 5 节） |
| `_work/` | 报告扫描页图像（复核台用，勿删） |

---

## 5. 重批与评分口径 / Re-grading & Strictness

**只重批某个人**：删掉他的 JSON 再正常跑（其他人自动跳过）：
**Re-grade one student**: delete their JSON and re-run (everyone else is skipped):

```powershell
del grading_out\reports-Lab1\HaozeChen2577750.json
python -m grader.run_batch --rubric <your-marking-scheme>.tex --config config.yaml
```

**重批全部**：加 `--overwrite`（会重新消耗 token，且分数可能与上次略有出入）。
**Re-grade everyone**: add `--overwrite` (costs tokens again; scores may differ slightly).

**从宽 / 从严**：`config.yaml` 里 `grading.strictness`。
- `lenient`（默认）：判据未被明确否证倾向给分；部分给分按最高档；错误不连带扣分（ECF）。
- `strict`：按判据字面执行；部分给分按最低满足档。
改口径只影响之后批的报告。
**Lenient / strict** via `grading.strictness`. `lenient` (default) gives benefit of the doubt, top partial-credit tier, and ECF; `strict` enforces criteria literally at the lowest satisfied tier. Changes only affect later runs.

---

## 6. 可视化复核台 / Review Site

启动（支持改分保存；旧的 `python -m http.server` 只能看不能保存）：
Start (required for saving edits; the plain `python -m http.server` is view-only):

```bash
python -m grader.serve --out grading_out --port 7100
```

浏览器打开 `http://localhost:7100/review/`（更新后按 **Ctrl+F5** 强制刷新）。

Open `http://localhost:7100/review/` in a browser (press **Ctrl+F5** after updates).

功能 / Features：

- **实验下拉框 / experiment dropdown**：多个实验共用同一个 `grading_out`，按报告文件夹分组切换；选"全部"时学生名字下标注所属实验。
  Switch between experiments that share one `grading_out`; "All" shows each student's folder tag.
- **搜索框 / search**：按姓名或学号子串模糊匹配（如 `zhang` 或 `2577`）。
  Filter students by name/ID substring (e.g. `zhang` or `2577`).
- **筛选 / filters**：只看扣分点、只看待复核（可叠加）。
  "Lost only" and "Needs review" filters (stackable).
- **点击评分点 → 右侧显示原始报告页面**，可翻页核对。
  Click a point → the original report page shows on the right, with paging.
- **改分**：点开评分点，底部输入新分数（和可选备注）→ 保存。自动更新总分、反馈文档、CSV，原始分数保留备查，改分点标记"已改分"。
  **Edit scores**: open a point, enter the new score (and an optional note) → Save. Totals, feedback docs and the CSV update automatically; the original score is kept for audit and the point is marked "edited".

---

## 7. 多个实验 / Multiple Experiments

每个实验一个报告文件夹（`reports-Lab1/`、`reports-Lab2/`……），各跑一条批改命令即可。成绩按实验分子文件夹存放，**同名学生出现在多个实验也不会互相覆盖**（常见：同一学生不同实验）。复核台下拉框切换。

One reports folder per experiment; just run the batch once per folder. Results are stored in per-experiment subfolders, so the **same student in multiple experiments never collides**. Switch in the review-site dropdown.

如果移动/重命名了报告文件夹，重新打标签：
If you move/rename a reports folder, re-tag existing results:

```bash
python -m grader.retag_out --out grading_out --dry-run   # 先预览 / preview first
python -m grader.retag_out --out grading_out --force     # 已有标签也重新定位 / re-tag all
```

---

## 8. 多台电脑合并 / Merging Results from Multiple Computers

每台电脑照常批改（各自的成绩互不重叠）。把其他电脑的 `grading_out` 拷到主力机，并排命名：

Each machine grades its own students as usual. Copy every other machine's `grading_out` to the main machine side by side:

```
grading_out\        ← 本机 / this machine
grading_out_pc2\    ← 2 号电脑拷来的 / copied from machine 2
```

然后逐份合并 / then merge each:

```bash
python -m grader.merge_out --from grading_out_pc2
python -m grader.merge_out --from grading_out_pc3 --overwrite   # 覆盖已存在的学生 / replace existing
```

已存在的学生自动跳过，重复执行安全（幂等）。改分记录随 JSON 一并合并。
Existing students are skipped; re-running is safe (idempotent). Manual edits travel with the JSON.

---

## 9. 双语结果 / Bilingual Output

新批的成绩自动中英双语（反馈文档、复核台展示）。旧版单语成绩不用重批，跑一次补齐翻译即可（纯文本调用，费用可忽略）：

New results are bilingual automatically. For legacy single-language results, backfill translations with one cheap text-only call per student (no re-grading):

```bash
python -m grader.translate_out --out grading_out --config config.yaml
```

---

## 10. 常见问题 / Troubleshooting

| 问题 / issue | 处理 / fix |
|---|---|
| `environment variable ... is not set` | 密钥没读到：设环境变量、建 `.env`，或确认 `~/.codex/auth.json` 里有（自动回退） |
| `400 Unsupported parameter: max_tokens / temperature` | 已自动重试剥离参数，偶发失败再跑一次；或从 `params` 里删掉该项 |
| 警告 `wire_api=responses` | Codex 用 Responses API，本工具走 chat.completions；报 400 就换一个支持 chat 的部署 |
| `DLL load failed ... 应用程序控制策略` | Windows 临时拦截：重试；反复出现则 `Get-ChildItem <site-packages>\pydantic -Recurse \| Unblock-File` |
| 复核台页面没变化 | **Ctrl+F5** 强制刷新；确认用的是 `grader.serve` 且端口正确 |
| 保存改分失败 | 必须用 `python -m grader.serve` 启动（普通 http.server 没有保存接口） |
| 想换视觉模型 | 改 `config.yaml` 的 `model`（或用 `from_codex` 跟着 Codex 走），必须是**多模态**模型 |

---

## 11. 命令速查 / Command Cheatsheet

```bash
python -m grader.run_batch --rubric <评分标准.tex> --config config.yaml \
    [--pdfs <报告文件夹>] [--out grading_out] [--overwrite]

python -m grader.serve --out grading_out --port 7100        # 复核台（支持改分）
python -m grader.translate_out --out grading_out --config config.yaml   # 旧成绩补英文
python -m grader.retag_out --out grading_out [--force] [--dry-run]      # 实验标签回填
python -m grader.merge_out --from <对方grading_out> [--overwrite]       # 多电脑合并
```
