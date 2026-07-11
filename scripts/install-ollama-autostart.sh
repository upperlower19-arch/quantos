#!/usr/bin/env bash
# Install Ollama auto-start on Mac login
set -euo pipefail

PLIST="$HOME/Library/LaunchAgents/com.quantos.ollama.plist"

if command -v brew >/dev/null 2>&1 && brew services list 2>/dev/null | grep -q ollama; then
  brew services start ollama
  echo "Ollama started via brew services"
  exit 0
fi

cat > "$PLIST" <<'EOF'
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
    <key>Label</key>
    <string>com.quantos.ollama</string>
    <key>ProgramArguments</key>
    <array>
        <string>/opt/homebrew/bin/ollama</string>
        <string>serve</string>
    </array>
    <key>RunAtLoad</key>
    <true/>
    <key>KeepAlive</key>
    <true/>
    <key>StandardOutPath</key>
    <string>/tmp/ollama-launchd.log</string>
    <key>StandardErrorPath</key>
    <string>/tmp/ollama-launchd.err</string>
</dict>
</plist>
EOF

launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
echo "Installed Ollama LaunchAgent: $PLIST"
