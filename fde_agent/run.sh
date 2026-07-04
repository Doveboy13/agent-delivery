#!/usr/bin/env bash
# fde_agent 调试启动脚本（基于 miniconda，遵循 .cursorrules 第 8 节）
# 用法：bash run.sh
#
# 一键启动推荐使用 FDE Agent.app（见 build_launcher.sh）：
#   bash build_launcher.sh     # 生成 FDE Agent.app
#   双击 .app 即在 Terminal 中启动并自动打开浏览器，关闭窗口即停止。
# 本 run.sh 仅用于命令行调试（不会自动开浏览器）。

set -e

CONDA_BIN="/Users/apple/miniconda3/bin/conda"
ENV_NAME="fde_agent"
ENV_PY="/Users/apple/miniconda3/envs/${ENV_NAME}/bin/python"
ENV_STREAMLIT="/Users/apple/miniconda3/envs/${ENV_NAME}/bin/streamlit"

# 1. 校验 conda 环境，缺失则按 environment.yml 创建
if [ ! -x "$ENV_PY" ]; then
  echo "[setup] conda 环境 '${ENV_NAME}' 不存在，开始创建..."
  "$CONDA_BIN" env create -f "$(dirname "$0")/environment.yml"
else
  echo "[setup] conda 环境 '${ENV_NAME}' 已就绪: $ENV_PY"
fi

# 2. 校验关键依赖（缺失则用 conda install 补齐，禁止 pip）
"$ENV_PY" -c "import streamlit, streamlit.components.v1" 2>/dev/null || {
  echo "[setup] streamlit 缺失，使用 conda-forge 安装..."
  "$CONDA_BIN" install -n "$ENV_NAME" -c conda-forge --override-channels streamlit -y
}

# 3. 启动 streamlit 应用
echo "[run] 启动 FDE Agent: http://localhost:8501"
cd "$(dirname "$0")"
exec "$ENV_STREAMLIT" run app.py --server.port=8501 --server.headless=false
