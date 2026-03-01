#!/bin/bash
#
# Claude Code 云服务器一键配置脚本
# 功能：配置 bypass permissions + remote control + 多 session 管理
#
# 用法：
#   1. SSH 到你的服务器：ssh root@146.190.201.119
#   2. 将此脚本粘贴执行，或上传后运行：bash setup-claude-server.sh
#

set -e

echo "============================================"
echo "  Claude Code 云服务器自动配置"
echo "============================================"
echo ""

# -------------------------------------------
# 1. 配置 bypass permissions（全局默认）
# -------------------------------------------
echo "[1/4] 配置 bypass permissions ..."

CLAUDE_SETTINGS_DIR="$HOME/.claude"
CLAUDE_SETTINGS_FILE="$CLAUDE_SETTINGS_DIR/settings.json"

mkdir -p "$CLAUDE_SETTINGS_DIR"

# 如果已有 settings.json，备份
if [ -f "$CLAUDE_SETTINGS_FILE" ]; then
    cp "$CLAUDE_SETTINGS_FILE" "${CLAUDE_SETTINGS_FILE}.bak.$(date +%s)"
    echo "  已备份原配置到 ${CLAUDE_SETTINGS_FILE}.bak.*"

    # 尝试用 jq 合并（如果有 jq）
    if command -v jq &> /dev/null; then
        jq '.permissions.defaultMode = "bypassPermissions"' "$CLAUDE_SETTINGS_FILE" > "${CLAUDE_SETTINGS_FILE}.tmp" \
            && mv "${CLAUDE_SETTINGS_FILE}.tmp" "$CLAUDE_SETTINGS_FILE"
    else
        # 没有 jq，直接覆盖（保留提示）
        echo "  未检测到 jq，将直接写入新配置"
        cat > "$CLAUDE_SETTINGS_FILE" << 'SETTINGS_EOF'
{
  "permissions": {
    "defaultMode": "bypassPermissions"
  }
}
SETTINGS_EOF
    fi
else
    cat > "$CLAUDE_SETTINGS_FILE" << 'SETTINGS_EOF'
{
  "permissions": {
    "defaultMode": "bypassPermissions"
  }
}
SETTINGS_EOF
fi

echo "  已写入: $CLAUDE_SETTINGS_FILE"
echo "  默认权限模式: bypassPermissions"
echo ""

# -------------------------------------------
# 2. 确保 tmux 已安装
# -------------------------------------------
echo "[2/4] 检查 tmux ..."

if ! command -v tmux &> /dev/null; then
    echo "  tmux 未安装，正在安装 ..."
    if command -v apt-get &> /dev/null; then
        apt-get update -qq && apt-get install -y -qq tmux
    elif command -v yum &> /dev/null; then
        yum install -y tmux
    elif command -v dnf &> /dev/null; then
        dnf install -y tmux
    elif command -v apk &> /dev/null; then
        apk add tmux
    else
        echo "  !! 无法自动安装 tmux，请手动安装"
    fi
fi
echo "  tmux 版本: $(tmux -V 2>/dev/null || echo '未安装')"
echo ""

# -------------------------------------------
# 3. 创建 claude-session 启动脚本
# -------------------------------------------
echo "[3/4] 创建 session 管理脚本 ..."

# --- 启动单个 session 的脚本 ---
cat > /usr/local/bin/claude-start << 'START_EOF'
#!/bin/bash
#
# 启动一个 Claude Code session（带 bypass permissions + remote control）
#
# 用法：
#   claude-start <session-name> <project-path> [额外参数...]
#
# 示例：
#   claude-start myapp /root/projects/my-app
#   claude-start backend /root/projects/backend --model sonnet
#

SESSION_NAME="${1:?用法: claude-start <session-name> <project-path>}"
PROJECT_DIR="${2:?用法: claude-start <session-name> <project-path>}"
shift 2
EXTRA_ARGS="$@"

if [ ! -d "$PROJECT_DIR" ]; then
    echo "错误: 目录不存在: $PROJECT_DIR"
    exit 1
fi

# 检查 session 是否已存在
if tmux has-session -t "$SESSION_NAME" 2>/dev/null; then
    echo "Session '$SESSION_NAME' 已在运行"
    echo "  查看: tmux attach -t $SESSION_NAME"
    echo "  停止: tmux kill-session -t $SESSION_NAME"
    exit 1
fi

echo "启动 Claude Code session: $SESSION_NAME"
echo "  项目目录: $PROJECT_DIR"
echo "  Remote Control: 已开启"
echo "  Bypass Permissions: 已开启"
echo ""

tmux new-session -d -s "$SESSION_NAME" -c "$PROJECT_DIR" \
    "claude --dangerously-skip-permissions --remote $EXTRA_ARGS; echo '--- Claude Code 已退出，按 Enter 关闭 ---'; read"

echo "Session 已启动！"
echo ""
echo "  查看 session:     tmux attach -t $SESSION_NAME"
echo "  断开(保持运行):   在 tmux 中按 Ctrl+B, 然后按 D"
echo "  停止 session:     tmux kill-session -t $SESSION_NAME"
echo ""
echo "Remote Control URL 获取方式："
echo "  tmux attach -t $SESSION_NAME"
echo "  启动后 Claude Code 会打印一个 URL，用手机浏览器打开即可远程控制"
START_EOF
chmod +x /usr/local/bin/claude-start

# --- 查看所有 session 的脚本 ---
cat > /usr/local/bin/claude-list << 'LIST_EOF'
#!/bin/bash
#
# 列出所有运行中的 Claude Code session
#

echo "运行中的 Claude Code Sessions:"
echo "================================"

if ! tmux ls 2>/dev/null; then
    echo "(无运行中的 session)"
    exit 0
fi

echo ""
echo "操作："
echo "  进入 session:  tmux attach -t <session-name>"
echo "  停止 session:  tmux kill-session -t <session-name>"
echo "  停止所有:      tmux kill-server"
LIST_EOF
chmod +x /usr/local/bin/claude-list

# --- 停止 session 的脚本 ---
cat > /usr/local/bin/claude-stop << 'STOP_EOF'
#!/bin/bash
#
# 停止一个或所有 Claude Code session
#
# 用法：
#   claude-stop <session-name>   停止指定 session
#   claude-stop --all            停止所有 session
#

if [ "$1" = "--all" ]; then
    echo "停止所有 tmux session ..."
    tmux kill-server 2>/dev/null && echo "已全部停止" || echo "没有运行中的 session"
elif [ -n "$1" ]; then
    tmux kill-session -t "$1" 2>/dev/null && echo "已停止: $1" || echo "Session 不存在: $1"
else
    echo "用法:"
    echo "  claude-stop <session-name>   停止指定 session"
    echo "  claude-stop --all            停止所有 session"
fi
STOP_EOF
chmod +x /usr/local/bin/claude-stop

echo "  已创建命令:"
echo "    claude-start  - 启动新 session"
echo "    claude-list   - 查看所有 session"
echo "    claude-stop   - 停止 session"
echo ""

# -------------------------------------------
# 4. 验证配置
# -------------------------------------------
echo "[4/4] 验证配置 ..."
echo ""
echo "  Claude Code 配置:"
cat "$CLAUDE_SETTINGS_FILE"
echo ""

if command -v claude &> /dev/null; then
    echo "  Claude Code: 已安装 ($(claude --version 2>/dev/null || echo '版本未知'))"
else
    echo "  !! Claude Code 未安装，请先安装："
    echo "     npm install -g @anthropic-ai/claude-code"
fi

echo ""
echo "============================================"
echo "  配置完成！"
echo "============================================"
echo ""
echo "快速开始："
echo ""
echo "  # 启动一个 session（自动开启 remote control + bypass permissions）"
echo "  claude-start project-a /path/to/project-a"
echo ""
echo "  # 启动第二个 session"
echo "  claude-start project-b /path/to/project-b"
echo ""
echo "  # 查看所有 session"
echo "  claude-list"
echo ""
echo "  # 进入某个 session 查看 remote control URL"
echo "  tmux attach -t project-a"
echo ""
echo "  # 用手机打开 URL 即可远程控制 Claude Code"
echo ""
echo "  # 断开但保持运行：在 tmux 中按 Ctrl+B, D"
echo ""
