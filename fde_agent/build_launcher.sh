#!/usr/bin/env bash
# 构建 macOS 一键启动应用 FDE Agent.app
# 用法：bash build_launcher.sh [输出目录]
#
# 生成的 .app 双击即可：
#   1. 在 Terminal.app 中打开一个可见窗口（显示日志，关闭即停止服务）
#   2. 自动激活/创建 miniconda 的 fde_agent 环境
#   3. 启动 Streamlit 并自动在默认浏览器打开 http://localhost:8501
#
# 约束（见 backpoint/.cursorrules 第 9 节）：
#   - 严格使用 miniconda 管理环境，禁止 pip / venv
#   - 禁止把环境路径写死，必须运行时探测

set -euo pipefail

APP_NAME="FDE Agent"
BUNDLE_ID="com.fde.agent"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_HOME="$(cd "$SCRIPT_DIR" && pwd)"   # fde_agent 目录绝对路径
OUTPUT_DIR="${1:-$SCRIPT_DIR}"

APP_BUNDLE="$OUTPUT_DIR/$APP_NAME.app"
CONTENTS_DIR="$APP_BUNDLE/Contents"
MACOS_DIR="$CONTENTS_DIR/MacOS"
RESOURCES_DIR="$CONTENTS_DIR/Resources"

# ---------- 1. 探测 conda（不写死路径，跨机器可移植） ----------
detect_conda() {
  # 优先：环境变量
  if command -v conda >/dev/null 2>&1; then
    command -v conda
    return 0
  fi
  # 其次：常见安装位置
  local candidates=(
    "$HOME/miniconda3/bin/conda"
    "$HOME/anaconda3/bin/conda"
    "$HOME/miniforge3/bin/conda"
    "$HOME/mambaforge/bin/conda"
    "/opt/miniconda3/bin/conda"
    "/opt/anaconda3/bin/conda"
    "/usr/local/miniconda3/bin/conda"
  )
  for c in "${candidates[@]}"; do
    if [ -x "$c" ]; then
      echo "$c"
      return 0
    fi
  done
  return 1
}

if ! CONDA_BIN="$(detect_conda)"; then
  echo "[error] 未找到 conda，请先安装 miniconda：https://docs.conda.io/projects/miniconda"
  exit 1
fi
CONDA_BASE="$(cd "$(dirname "$CONDA_BIN")/.." && pwd)"
echo "[build] 探测到 conda: $CONDA_BIN (base=$CONDA_BASE)"

# ---------- 2. 清理旧产物并重建目录结构 ----------
rm -rf "$APP_BUNDLE"
mkdir -p "$MACOS_DIR" "$RESOURCES_DIR"

# ---------- 3. 写入 Info.plist ----------
cat > "$CONTENTS_DIR/Info.plist" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>CFBundleName</key>
  <string>${APP_NAME}</string>
  <key>CFBundleDisplayName</key>
  <string>${APP_NAME}</string>
  <key>CFBundleIdentifier</key>
  <string>${BUNDLE_ID}</string>
  <key>CFBundleVersion</key>
  <string>1.0.0</string>
  <key>CFBundleShortVersionString</key>
  <string>1.0.0</string>
  <key>CFBundlePackageType</key>
  <string>APPL</string>
  <key>CFBundleSignature</key>
  <string>????</string>
  <key>CFBundleExecutable</key>
  <string>${APP_NAME}</string>
  <key>LSMinimumSystemVersion</key>
  <string>10.13</string>
  <key>NSHighResolutionCapable</key>
  <true/>
  <key>LSUIElement</key>
  <false/>
</dict>
</plist>
PLIST

# ---------- 4. 写入启动器（MacOS/FDE Agent） ----------
LAUNCHER="$MACOS_DIR/$APP_NAME"
cat > "$LAUNCHER" <<LAUNCHER_EOF
#!/usr/bin/env bash
# 由 build_launcher.sh 自动生成，请勿手动编辑。
# FDE Agent 一键启动器（miniconda + Streamlit）

set -e

APP_NAME="${APP_NAME}"
APP_HOME="${APP_HOME}"
CONDA_BASE="${CONDA_BASE}"
CONDA_BIN="${CONDA_BASE}/bin/conda"
ENV_NAME="fde_agent"
PORT=8501
URL="http://localhost:\${PORT}"

# 真正的启动逻辑（在 Terminal 窗口内执行）
run_inner() {
  echo "============================================================"
  echo "  \${APP_NAME} 启动中..."
  echo "  项目目录: \${APP_HOME}"
  echo "  conda  : \${CONDA_BIN}"
  echo "============================================================"
  echo

  # 1. 初始化 conda shell 函数
  source "\${CONDA_BASE}/etc/profile.d/conda.sh" 2>/dev/null || true

  # 2. 环境存在性校验：缺失则按 environment.yml 创建（禁止 pip）
  if ! conda env list | awk '{print \$1}' | grep -qx "\${ENV_NAME}"; then
    echo "[setup] conda 环境 '\${ENV_NAME}' 不存在，按 environment.yml 创建..."
    "\${CONDA_BIN}" env create -f "\${APP_HOME}/environment.yml"
  fi
  conda activate "\${ENV_NAME}"
  echo "[setup] 已激活环境: \$(which python)"

  # 3. 关键依赖兜底校验（禁止 pip，统一 conda-forge）
  "\$(which python)" -c "import streamlit" 2>/dev/null || {
    echo "[setup] streamlit 缺失，使用 conda-forge 安装..."
    "\${CONDA_BIN}" install -n "\${ENV_NAME}" -c conda-forge --override-channels streamlit -y
  }

  # 4. 后台等待端口就绪后打开浏览器（保证浏览器在服务起来后再开）
  (
    for i in \$(seq 1 60); do
      if curl -s "http://localhost:\${PORT}" >/dev/null 2>&1; then
        open "\${URL}"
        exit 0
      fi
      sleep 0.5
    done
    echo "[warn] 服务 30 秒内未就绪，未自动打开浏览器，请手动访问 \${URL}"
  ) &

  # 5. 前台运行 Streamlit（关闭窗口 = 发送 SIGHUP = 服务停止）
  echo
  echo "[run] 启动 Streamlit: \${URL}"
  echo "[run] 关闭此终端窗口即可停止服务。"
  echo
  cd "\${APP_HOME}"
  exec streamlit run app.py \\
    --server.port="\${PORT}" \\
    --server.headless=true \\
    --browser.gatherUsageStats=false
}

# 用 osascript 在 Terminal.app 打开新窗口执行（保留可见终端，关闭即停止）
osascript <<OSA
tell application "Terminal"
  activate
  do script "bash -c '\$(declare -f run_inner); run_inner'"
  set custom title of front window to "${APP_NAME}"
end tell
OSA
LAUNCHER_EOF

chmod +x "$LAUNCHER"

# ---------- 5. 复制一个简单的图标占位（可选，不存在则跳过） ----------
# 如需自定义图标，把 applet.icns 放到 fde_agent/ 下即可
if [ -f "$SCRIPT_DIR/applet.icns" ]; then
  cp "$SCRIPT_DIR/applet.icns" "$RESOURCES_DIR/applet.icns"
  /usr/libexec/PlistBuddy -c "Add :CFBundleIconFile string applet" \
    "$CONTENTS_DIR/Info.plist" 2>/dev/null || true
fi

# ---------- 6. Gatekeeper 友好处理 ----------
# 给 .app 内所有可执行文件加上可执行权限
find "$APP_BUNDLE" -type f -name "*.sh" -exec chmod +x {} \; 2>/dev/null || true
chmod +x "$LAUNCHER"

echo
echo "[done] 已生成: $APP_BUNDLE"
echo
echo "使用方式："
echo "  1) 双击 $APP_NAME.app 即可启动（首次可能需在 Finder 右键 -> 打开）"
echo "  2) 可拖入 /Applications 或 Dock / Launchpad 长期使用"
echo "  3) 启动后 Terminal 窗口显示日志，关闭窗口即停止服务"
