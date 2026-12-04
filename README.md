# 手写物理实验报告批量批改器（grader）

> 📖 **使用说明（中英双语）见 [USAGE.md](USAGE.md)** —— 安装、配置、批改、复核台改分、多实验/多电脑合并、常见问题。
> ⚡ **只想起步快，看 [QUICKSTART.md](QUICKSTART.md)** —— 四步上手，一页讲完。

扫描版手写实验报告（一人一个 PDF）× .tex 评分点文件 → 逐点评分、失分原因、总分与反馈报告。
**模型无关**：任意视觉模型，只要挂在 OpenAI 兼容 API 或 Anthropic API 上即可。

## 流程

```
answers.tex ──解析──▶ 评分表 JSON（85 评分点，含标准答案/部分给分/评分总则）
学生 PDF ──▶ 逐页图像 ──▶ ①页码定位（哪几页属于哪个任务）
                          ②逐任务评分（相关页面 + 评分点 → JSON 判定）
                          ③汇总：每人 JSON + Markdown 反馈 + 批量 CSV
```

## 安装

```bash
pip install -r grader/requirements.txt
```

## 配置（换模型只改这里）

复制 `config.example.yaml` 为 `config.yaml`：

```yaml
model:
  provider: openai_compat        # openai_compat | anthropic | mock
  base_url: https://api.moonshot.cn/v1    # OpenAI / DeepSeek / DashScope / vLLM / Ollama …均可
  api_key_env: MOONSHOT_API_KEY           # 密钥放环境变量，不进配置文件
  model: kimi-latest                      # 必须支持图像输入
  params: {temperature: 0.2}
grading:
  image_max_side: 1600    # 页面图像长边 px，降低可省 token（建议 1200–1600 之间做准确率消融）
  max_tokens: 8192
  json_mode: true         # 端点不支持 json_object 时改 false（靠提示词约束 + 容错解析）
```

```bash
export MOONSHOT_API_KEY=sk-...        # Windows: setx MOONSHOT_API_KEY sk-...
```

## 运行

```bash
# 交互模式：自动列出当前目录下所有含 PDF 的文件夹，输入序号选择
python -m grader.run_batch --rubric answers.tex --config config.yaml

# 或直接指定文件夹（rubric 可以是 .tex 或预先解析好的 .json）
python -m grader.run_batch --pdfs reports/ --rubric answers.tex --config config.yaml --out grading_out

# 重批某人：删掉其 json 或用 --overwrite
```

**多个实验共用同一个输出文件夹**：不同实验的报告放不同文件夹（如 `reports/`、`reports-Lab1/`），
分别跑上面的命令即可——每份成绩会打上来源文件夹标签（JSON 里的 `source_dir`），
页图按 `_work/<文件夹名>/<学生>/` 分开存放，互不覆盖。已批过的学生照旧自动跳过。

产物（`grading_out/`）：

- `<学生>.md` —— 总分、分项得分、逐点给分 + 中文反馈、待人工复核清单（教师用）
- `<学生>_feedback.md` —— 学生版反馈：先表扬优点 → 逐个失分点+修改建议 → 不扣分但需注意的点 → 鼓励结语
- `<学生>.json` —— 结构化结果（每点得分/置信度/反馈/建议/页码映射/token 用量）
- `batch_summary.csv` —— 全班总分与 token 用量一览（含来源文件夹列）
- `review/` —— 可视化复核台（见下）

## 可视化复核台

批处理结束后自动生成 `grading_out/review/`。启动预览：

```bash
python -m http.server 7100 --directory grading_out
```

浏览器打开 `http://localhost:7100/review/`：顶部下拉框选择实验文件夹（或"全部实验"）→
左侧选学生（"全部"视图下名字下方标注所属文件夹）→ 中间逐评分点（✅/⚠️/❌ 徽标、
"只看扣分点"/"只看待复核"筛选）→ **点击任意扣分点，右侧即显示原始报告对应页面**，
可翻页核对。

## 从宽评分

`grading.strictness: lenient`（默认）的核心口径：判据未被明确否证时倾向给分；
部分给分按实际达到的最高档；数值与学生自己数据一致、方法正确即给分（ECF）；
换形式呈现（算例在表格里）算满足。改 `strict: true` 切换从严口径。
两种口径全文见 `grader/prompts/grade_task.txt` 的 `$leniency` 注入位。

断点续批：已生成 `<学生>.json` 的会自动跳过。

## 自定义提示词

`grader/prompts/page_map.txt`（页码定位）与 `grade_task.txt`（逐点评分）是独立模板，
`$变量` 占位，改提示词不需要动代码。评分标准原文、标准答案、评分总则由程序自动注入。

## 接入其他模型

- **OpenAI 兼容端点**（OpenAI / DeepSeek / Moonshot / Qwen / vLLM / Ollama / LM Studio…）：
  `provider: openai_compat`，改 `base_url`、`api_key_env`、`model` 三项即可。
- **Anthropic**：`provider: anthropic`，`model: claude-sonnet-4-...`，环境变量 `ANTHROPIC_API_KEY`。
- **新增厂商**：在 `grader/providers.py` 实现 `chat(messages, json_mode, max_tokens) -> ChatResponse` 三个方法的类，
  并在 `build_client()` 注册；流水线其余部分零改动。

## 质量控制设计

- 每个判定带 `high/medium/low` 置信度，非 high 全部进入"待人工复核清单"；
- 模型未返回的评分点标记为 `score: null`，不会被静默漏批（批处理脚本校验点数为 85/满分 100）；
- 单任务调用失败不中断整批，该任务标记待人工处理；
- 成本：`image_max_side` 是主要杠杆；CSV 记录每生 token 用量，便于核算。

## 已知边界

- 页码定位失败时回退为"全部页面"（保证不丢分，代价是 token 上升）；
- 目前按整页送图，未做页内区域裁剪（预留优化点）；
- .tex 解析器针对"`\pt{}` 得分点 + `\mk{}` 任务头"的样式编写，其他样式的评分点文件需小改
  `grader/rubric_parser.py`（结构 warnings 会打印在批处理开头）。
