@echo off
setlocal
cd /d "%~dp0"
echo ============================================
echo   实验报告批改器 · 一键部署 / Deploy
echo ============================================
echo.

rem --- 1. Python ---
python --version >nul 2>&1
if errorlevel 1 (
  echo [错误 / ERROR] 没找到 Python。请先安装 Python 3.11+，安装时勾选 "Add python.exe to PATH"。
  echo                  Python 3.11+ not found. Install it first, ticking "Add python.exe to PATH".
  pause
  exit /b 1
)
python -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)" >nul 2>&1
if errorlevel 1 (
  echo [错误 / ERROR] Python 版本过低，需要 3.11 或更高 / Python 3.11+ required:
  python --version
  pause
  exit /b 1
)
for /f "tokens=2" %%v in ('python --version 2^>^&1') do set PYVER=%%v
echo [1/4] Python %PYVER%

rem --- 2. 虚拟环境 ---
if not exist .venv (
  echo [2/4] 创建虚拟环境 / creating virtual environment...
  python -m venv .venv
) else (
  echo [2/4] 虚拟环境已存在 / virtual environment exists
)

rem --- 3. 依赖 ---
echo [3/4] 安装依赖 / installing dependencies (openai pyyaml pillow)...
".venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
".venv\Scripts\python.exe" -m pip install --quiet openai pyyaml pillow
if errorlevel 1 (
  echo [错误 / ERROR] 依赖安装失败，请检查网络后重试 / dependency install failed, check network.
  pause
  exit /b 1
)

rem --- 4. 配置文件 ---
if not exist config.yaml (
  echo [4/4] 生成配置文件 / generating config.yaml ...
  if exist config.example.yaml (
    copy /y config.example.yaml config.yaml >nul
  ) else (
    (
      echo model:
      echo   provider: "openai_compat"
      echo   from_codex: true
      echo   api_key_env: AZURE_OPENAI_KEY
      echo   timeout: 300
      echo grading:
      echo   strictness: lenient
      echo   image_max_side: 1600
      echo   max_tokens: 8192
      echo   json_mode: true
    ) > config.yaml
  )
  echo       已生成，请按需编辑（模型、密钥环境变量名）/ generated, edit model ^& key env name as needed
) else (
  echo [4/4] config.yaml 已存在，跳过 / already exists, skipped
)

echo.
echo ============================================
echo   部署完成 / Deploy done
echo ============================================
echo.
echo 下一步 / Next steps:
echo   1. 密钥 / API key: 设环境变量 AZURE_OPENAI_KEY，或放入 ~/.codex/auth.json
echo      setx AZURE_OPENAI_KEY "sk-..."   ^(新开终端生效 / new terminal needed^)
echo   2. 批改 / Grade:
echo      .venv\Scripts\python.exe -m grader.run_batch --rubric answers-Lab1.tex --config config.yaml
echo   3. 复核台 / Review site:
echo      .venv\Scripts\python.exe -m grader.serve --out grading_out --port 7100
echo.
pause
