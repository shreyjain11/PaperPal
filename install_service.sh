#!/bin/bash
set -e
PLIST_SRC="$(cd "$(dirname "$0")" && pwd)/com.paperpal.daemon.plist"
PLIST_DST="$HOME/Library/LaunchAgents/com.paperpal.daemon.plist"

mkdir -p "$HOME/Library/LaunchAgents"
cp "$PLIST_SRC" "$PLIST_DST"
launchctl load "$PLIST_DST"

echo "PaperPal is now a background service."
echo "  - Auto-starts on login"
echo "  - Restarts if it crashes"
echo "  - Logs: ~/Downloads/PaperPal/paperpal.log"
echo ""
echo "To stop:   launchctl unload $PLIST_DST"
echo "To remove: ./uninstall_service.sh"
