#!/usr/bin/env bash
set -euo pipefail
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APP_ID="org.cachyos.speedpulse"
USER_BIN="${HOME}/.local/bin"
USER_APPS="${HOME}/.local/share/applications"
USER_ICONS="${HOME}/.local/share/icons/hicolor"
mkdir -p "${USER_BIN}" "${USER_APPS}"

cat > "${USER_BIN}/speedpulse-linux" << EOF
#!/usr/bin/env bash
export PYTHONPATH="${ROOT_DIR}:\${PYTHONPATH:-}"
exec /usr/bin/python3 -m speedpulse "\$@"
EOF
chmod +x "${USER_BIN}/speedpulse-linux"

for sz in 32 48 64 128 256 512; do
  mkdir -p "${USER_ICONS}/${sz}x${sz}/apps"
  cp "${ROOT_DIR}/assets/icons/${APP_ID}-${sz}.png" "${USER_ICONS}/${sz}x${sz}/apps/${APP_ID}.png"
done

sed "s|^Exec=.*|Exec=${USER_BIN}/speedpulse-linux|" \
  "${ROOT_DIR}/packaging/${APP_ID}.desktop" > "${USER_APPS}/${APP_ID}.desktop"

command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -f -t "${USER_ICONS}" >/dev/null 2>&1 || true
echo "✓ SpeedPulse instalada en tu usuario de CachyOS (${USER_BIN}/speedpulse-linux)."
