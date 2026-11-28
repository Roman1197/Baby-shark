#!/usr/bin/env bash
#
# One-command production deploy for the Baby Shark API + worker.
#
# Ships the **committed** code on origin/<branch> to the Oracle VM (the same VM that runs yalla-v)
# and rebuilds the backend and worker. The server is a plain file tree, so the committed tree is
# streamed over SSH with `git archive | tar x`. No GitHub credentials are needed on the server, and
# uncommitted local edits are never deployed. The server .env is never overwritten.
#
# Usage:
#   git push                        # 1. publish your changes to GitHub first
#   ./deploy-babyshark.sh           # 2. deploy the current branch's origin state
#   ./deploy-babyshark.sh main      #    …or deploy a specific branch
#
# Requirements: the SSH key at ~/.ssh/yallav_oracle (override with BABYSHARK_KEY=/path/to/key).
# First-time setup (VM, .env, tunnel route) is in docs/DEPLOY.md.
#
set -euo pipefail

BRANCH="${1:-$(git rev-parse --abbrev-ref HEAD)}"
SERVER="${BABYSHARK_SERVER:-ubuntu@151.145.83.254}"
DIR="/home/ubuntu/baby-shark"
COMPOSE="docker compose -p babyshark -f docker-compose.prod.yml"
KEYSRC="${BABYSHARK_KEY:-$HOME/.ssh/yallav_oracle}"
API_URL="${BABYSHARK_API_URL:-https://babyshark-api.yalla-v.com}"

[ -f "$KEYSRC" ] || { echo "✗ SSH key not found at $KEYSRC (set BABYSHARK_KEY=/path/to/key)"; exit 1; }

# Windows/OpenSSH rejects loose key permissions, so use a locked-down temp copy.
KEY="$(mktemp)"; cp "$KEYSRC" "$KEY"; chmod 600 "$KEY"
trap 'rm -f "$KEY"' EXIT
SSH="ssh -i $KEY -o StrictHostKeyChecking=accept-new -o ConnectTimeout=20"

echo "▶ Deploying origin/$BRANCH → $SERVER ($DIR)"

echo "  • fetching origin/$BRANCH"
git fetch --quiet origin "$BRANCH"
REV="$(git rev-parse --short "origin/$BRANCH")"

echo "  • checking the server .env exists"
$SSH "$SERVER" "test -f $DIR/.env" || { echo "✗ $DIR/.env is missing on the server. Create it first (docs/DEPLOY.md §3)."; exit 1; }

echo "  • backing up server .env"
$SSH "$SERVER" "cp $DIR/.env $DIR/.env.bak.\$(date +%Y%m%d_%H%M%S)"

echo "  • shipping committed tree ($REV)"
# -m: use extraction time for mtimes (avoids "timestamp in the future" warnings when the local
# clock is ahead of the server's).
git archive --format=tar "origin/$BRANCH" | $SSH "$SERVER" "tar -xm -C $DIR"

echo "  • rebuild + recreate (backend, worker)"
$SSH "$SERVER" "cd $DIR && $COMPOSE up -d --build backend worker"

echo "  • seeding content and the admin account (idempotent)"
$SSH "$SERVER" "cd $DIR && $COMPOSE run --rm backend python seed.py --no-demo"

echo "  • health check"
sleep 8
CODE="$(curl -s -o /dev/null -w '%{http_code}' "$API_URL/health" || echo 000)"
echo "    $API_URL/health → $CODE"

if [ "$CODE" = "200" ]; then
  echo "✅ Deployed origin/$BRANCH ($REV) to $API_URL"
else
  echo "⚠️  Health check returned $CODE. Inspect with:"
  echo "    $SSH $SERVER 'docker logs --tail 60 babyshark_backend'"
  exit 1
fi
