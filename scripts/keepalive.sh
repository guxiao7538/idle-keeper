#!/usr/bin/env bash
# 方案 A 保活脚本模板
# 用法：把 <...> 占位符替换成实际值，chmod +x，加入 crontab
set -euo pipefail

SITE="https://www.idleinfinity.cn"
COOKIE_FILE="${HOME}/idle-keeper/cookies.txt"
LOG_FILE="${HOME}/idle-keeper/keepalive.log"
UA="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

log() { echo "[$(date '+%Y-%m-%d %H:%M:%S')] $*" >> "$LOG_FILE"; }

if [[ ! -f "$COOKIE_FILE" ]]; then
  log "ERROR: Cookie 文件不存在: $COOKIE_FILE"
  exit 1
fi

# 访问首页，带上 Cookie 和 UA
HTTP_CODE=$(curl -s -o /tmp/idle-home.html -w '%{http_code}' \
  -A "$UA" \
  -b "$COOKIE_FILE" \
  --max-time 30 \
  "$SITE/Home/Index")

if [[ "$HTTP_CODE" != "200" ]]; then
  log "ERROR: HTTP $HTTP_CODE（Cookie 可能过期）"
  exit 1
fi

# 检查页面里是否包含用户名，确认登录态有效
# 把 <YOUR_USERNAME> 替换成你的账号名
if grep -q '<YOUR_USERNAME>' /tmp/idle-home.html; then
  ACTIVE=$(grep -o '活跃时间：[0-9-]* [0-9:]*' /tmp/idle-home.html | head -1 || echo '未找到')
  log "OK: $ACTIVE"
else
  log "WARN: 页面返回 200 但没找到用户名，可能已掉登录"
fi

rm -f /tmp/idle-home.html
