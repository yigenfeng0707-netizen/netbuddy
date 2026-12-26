#!/usr/bin/env bash
# NetBuddy 一键同步并部署到魔搭创空间（与 .github/workflows/deploy-to-modelscope.yml 等价）
# 用法：MODELSCOPE_API_KEY=ms-xxx bash deploy/sync-to-modelscope.sh
set -euo pipefail

: "${MODELSCOPE_API_KEY:?请设置环境变量 MODELSCOPE_API_KEY}"
STUDIO="${STUDIO:-gsym236998/netbuddy}"
ENDPOINT="${MODELSCOPE_ENDPOINT:-https://modelscope.cn}"

cd "$(dirname "$0")/.."

git config user.name "${GIT_USER_NAME:-NetBuddy Deployer}"
git config user.email "${GIT_USER_EMAIL:-netbuddy@localhost}"

if ! git remote get-url modelscope >/dev/null 2>&1; then
  git remote add modelscope "https://oauth2:${MODELSCOPE_API_KEY}@www.modelscope.cn/studios/${STUDIO}.git"
else
  git remote set-url modelscope "https://oauth2:${MODELSCOPE_API_KEY}@www.modelscope.cn/studios/${STUDIO}.git"
fi

git fetch modelscope master || true
if git rev-parse --verify modelscope/master >/dev/null 2>&1; then
  git merge --allow-unrelated-histories -X ours modelscope/master -m "Merge ModelScope Studio" || true
fi
git push modelscope HEAD:master

echo "代码已同步到魔搭 Studio：https://www.modelscope.cn/studios/${STUDIO}"
curl -fsS -X POST "${ENDPOINT}/openapi/v1/studios/${STUDIO}/deploy" \
  -H "Authorization: Bearer ${MODELSCOPE_API_KEY}"
echo ""
echo "部署已触发，查看日志：${ENDPOINT}/openapi/v1/studios/${STUDIO}/logs/run"
