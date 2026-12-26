#!/usr/bin/env bash
# Runs once after the dev container is created.
set -euo pipefail

cd "$(dirname "$0")/.."

# Named volumes (and their parents) may be created owned by root.
for dir in "$HOME/.cache" "$HOME/.cache/uv" .venv frontend/node_modules; do
  if [[ -d "$dir" && ! -w "$dir" ]]; then
    sudo chown -R "$(id -u):$(id -g)" "$dir"
  fi
done

git config --global --add safe.directory "$(pwd)" || true

if gh auth status >/dev/null 2>&1; then
  gh auth setup-git || true
fi

echo "==> gettext (translations) and fonts (screenshots)"
sudo apt-get update -qq
sudo apt-get install -y -qq gettext fontconfig fonts-inter fonts-noto-cjk >/dev/null
sudo tee /etc/fonts/local.conf >/dev/null <<'FONTS'
<?xml version="1.0"?>
<!DOCTYPE fontconfig SYSTEM "fonts.dtd">
<fontconfig>
  <match target="pattern">
    <test name="family"><string>sans</string></test>
    <edit name="family" mode="prepend" binding="strong"><string>Inter</string><string>Noto Sans CJK JP</string></edit>
  </match>
  <match target="pattern">
    <test name="family"><string>sans-serif</string></test>
    <edit name="family" mode="prepend" binding="strong"><string>Inter</string><string>Noto Sans CJK JP</string></edit>
  </match>
  <match target="pattern">
    <test name="family"><string>system-ui</string></test>
    <edit name="family" mode="prepend" binding="strong"><string>Inter</string><string>Noto Sans CJK JP</string></edit>
  </match>
</fontconfig>
FONTS
fc-cache -f

echo "==> Python environment"
uv sync --frozen

echo "==> Frontend build tools"
npm --prefix frontend ci --no-fund --no-audit

echo "==> Browsers for the end-to-end tests"
uv run playwright install --with-deps --only-shell chromium firefox webkit

# The host's Claude settings run commands through rtk. If the feature failed, install a pass-through shim so
# the hooks keep working.
if ! command -v rtk >/dev/null 2>&1; then
  echo "==> rtk not found: installing a pass-through shim"
  sudo tee /usr/local/bin/rtk >/dev/null <<'SHIM'
#!/usr/bin/env bash
[[ "${1:-}" == "proxy" ]] && shift
if [[ "${1:-}" == "gain" || "${1:-}" == "discover" ]]; then
  echo "rtk shim: rtk itself is not installed here" >&2
  exit 0
fi
exec "$@"
SHIM
  sudo chmod +x /usr/local/bin/rtk
fi

echo "==> Tool versions"
uv --version
uv run python --version
uv run python -m django --version
node --version
