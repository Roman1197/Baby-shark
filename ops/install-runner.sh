#!/usr/bin/env bash
#
# Installs the GitHub Actions runner for Baby Shark on this server, in its own folder, as a service.
# It never touches other runners (e.g. ~/actions-runner for sakura).
#
#   1. GitHub → Roman1197/Baby-shark → Settings → Actions → Runners → New self-hosted runner
#      → copy the token from the "Configure" block (valid ~1 hour).
#   2. On the server:
#        bash install-runner.sh YOUR_TOKEN
#
# Re-running it is safe: an already configured runner is left as it is.
set -euo pipefail

TOKEN="${1:?usage: bash install-runner.sh TOKEN   (the token from the GitHub "New self-hosted runner" page)}"
TOKEN="${TOKEN%Copied}"  # GitHub's copy button sometimes leaves its "Copied" label stuck to the token
REPO_URL="https://github.com/Roman1197/Baby-shark"
DIR="${RUNNER_DIR:-$HOME/actions-runner-babyshark}"
NAME="${RUNNER_NAME:-babyshark-vm}"
LABELS="${RUNNER_LABELS:-babyshark-prod}"

case "$(uname -m)" in
  aarch64|arm64) ARCH=arm64 ;;
  x86_64|amd64) ARCH=x64 ;;
  *) echo "Unsupported CPU: $(uname -m)"; exit 1 ;;
esac

if [ -f "$DIR/.runner" ]; then
  echo "A runner is already configured in $DIR:"; grep -o '"agentName": *"[^"]*"' "$DIR/.runner" || true
  echo "Nothing to do. (To redo it: cd $DIR && sudo ./svc.sh stop && sudo ./svc.sh uninstall && ./config.sh remove --token TOKEN)"
  exit 0
fi

echo "▶ Runner for $REPO_URL → $DIR (linux-$ARCH, label $LABELS)"
mkdir -p "$DIR" && cd "$DIR"

echo "• finding the latest runner release"
VERSION="$(curl -fsSL https://api.github.com/repos/actions/runner/releases/latest | sed -n 's/.*"tag_name": *"v\([^"]*\)".*/\1/p' | head -1)"
[ -n "$VERSION" ] || { echo "Could not read the latest version from GitHub"; exit 1; }
FILE="actions-runner-linux-$ARCH-$VERSION.tar.gz"

echo "• downloading $FILE"
curl -fsSL -o "$FILE" "https://github.com/actions/runner/releases/download/v$VERSION/$FILE"
# The release notes list the SHA-256 of each package; check it when it can be found.
SUM="$(curl -fsSL "https://api.github.com/repos/actions/runner/releases/tags/v$VERSION" \
  | grep -o "linux-$ARCH-$VERSION.tar.gz<!-- BEGIN SHA linux-$ARCH -->[0-9a-f]\{64\}" | grep -o '[0-9a-f]\{64\}$' || true)"
if [ -n "$SUM" ]; then
  echo "$SUM  $FILE" | sha256sum -c - || { echo "Checksum mismatch, stopping"; exit 1; }
else
  echo "  (checksum not found in the release notes; continuing)"
fi
tar xzf "$FILE" && rm -f "$FILE"

echo "• installing system libraries the runner needs (may ask for your password)"
# On older Ubuntu it prints "Unable to locate package" for newer library names: harmless.
sudo ./bin/installdependencies.sh > /dev/null 2>&1 || echo "  (some optional library names don't exist on this Ubuntu; continuing)"

echo "• registering with GitHub"
./config.sh --url "$REPO_URL" --token "$TOKEN" --name "$NAME" --labels "$LABELS" --unattended --replace

echo "• starting it as a service (survives reboots)"
sudo ./svc.sh install "$USER"
sudo ./svc.sh start
sudo ./svc.sh status | grep -E "Active:" || true

echo "• checking Docker access"
if docker ps > /dev/null 2>&1; then
  echo "  docker ok"
else
  echo "  $USER can't run docker. Fix: sudo usermod -aG docker $USER, log out and in, then:"
  echo "  cd $DIR && sudo ./svc.sh stop && sudo ./svc.sh start"
fi

echo
echo "✅ Done. GitHub → Settings → Actions → Runners should show $NAME as Idle (labels: self-hosted, Linux, ${ARCH^^}, $LABELS)."
