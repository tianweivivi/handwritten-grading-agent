#!/usr/bin/env bash
# 实验报告批改器 · 一键部署 (macOS / Linux) / one-shot deploy
# 用法 / usage:  bash deploy.sh   （先 cd 到项目目录 / run inside the project folder）
set -e
cd "$(dirname "$0")"

echo "============================================"
echo "  实验报告批改器 · 一键部署 / Deploy"
echo "============================================"
echo

# --- 1. Python ---
if ! command -v python3 >/dev/null 2>&1; then
  echo "[错误 / ERROR] 没找到 python3。请先安装 Python 3.11+，例如 brew install python@3.12"
  echo "               Python 3.11+ not found. Install it first, e.g. brew install python@3.12"
  exit 1
fi
if ! python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)'; then
  echo "[错误 / ERROR] Python 版本过低，需要 3.11 或更高 / Python 3.11+ required:"
  python3 --version
  exit 1
fi
echo "[1/4] $(python3 --version)"

# --- 2. 虚拟环境 ---
if [ ! -d .venv ]; then
  echo "[2/4] 创建虚拟环境 / creating virtual environment..."
  python3 -m venv .venv
else
  echo "[2/4] 虚拟环境已存在 / virtual environment exists"
fi
if [ -x .venv/bin/python ]; then
  PY=.venv/bin/python            # macOS / Linux
else
  PY=.venv/Scripts/python.exe    # Windows 上跑 bash 的兼容 / Git-Bash on Windows
fi

# --- 3. 依赖 ---
echo "[3/4] 安装依赖 / installing dependencies (openai pyyaml pillow)..."
"$PY" -m pip install --quiet --upgrade pip
"$PY" -m pip install --quiet openai pyyaml pillow

# --- 4. 配置文件 ---
if [ ! -f config.yaml ]; then
  echo "[4/4] 生成配置文件 / generating config.yaml ..."
  if [ -f config.example.yaml ]; then
    cp config.example.yaml config.yaml
  else
    cat > config.yaml <<'YAML'
model:
  provider: "openai_compat"
  from_codex: true
  api_key_env: AZURE_OPENAI_KEY
  timeout: 300
grading:
  strictness: lenient
  image_max_side: 1600
  max_tokens: 8192
  json_mode: true
YAML
  fi
  echo "      已生成，请按需编辑（模型、密钥环境变量名）/ generated, edit model & key env name as needed"
else
  echo "[4/4] config.yaml 已存在，跳过 / already exists, skipped"
fi

cat <<'EOF'

============================================
  部署完成 / Deploy done
============================================

下一步 / Next steps:
  1. 密钥 / API key: export AZURE_OPENAI_KEY="sk-..."（可写入 ~/.zshrc 永久生效），
     或放入 ~/.codex/auth.json 自动读取
     or keep the key in ~/.codex/auth.json
  2. 批改 / Grade:
     .venv/bin/python -m grader.run_batch --rubric answers-Lab1.tex --config config.yaml
  3. 复核台 / Review site:
     .venv/bin/python -m grader.serve --out grading_out --port 7100

详细说明 / Full guide: USAGE.md · 快速上手 / Quick start: QUICKSTART.md
EOF
