#!/bin/bash
# Run PaperPal with caffeinate to prevent sleep while it's active.
# Usage: ./run.sh
cd "$(dirname "$0")"
caffeinate -i python -m paperpal.main
