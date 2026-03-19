#!/bin/bash
PLIST_DST="$HOME/Library/LaunchAgents/com.paperpal.daemon.plist"

if [ -f "$PLIST_DST" ]; then
    launchctl unload "$PLIST_DST" 2>/dev/null || true
    rm "$PLIST_DST"
    echo "PaperPal background service removed."
else
    echo "No PaperPal service found at $PLIST_DST"
fi
