"""Send iMessages via AppleScript subprocess, with send-time tracking."""

import logging
import subprocess
import time

logger = logging.getLogger(__name__)

BOT_TAG: str = "[PaperPal] "
_CHUNK_SIZE: int = 500
_INTER_MSG_DELAY: float = 1.0

# Timestamp of the most recent outgoing send (used for debounce)
last_send_time: float = 0.0


def _escape_for_applescript(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def _raw_send(phone_number: str, message: str) -> bool:
    global last_send_time
    escaped = _escape_for_applescript(message)
    script = (
        'tell application "Messages"\n'
        "    set targetService to 1st account whose service type = iMessage\n"
        f'    set targetBuddy to participant "{phone_number}" of targetService\n'
        f'    send "{escaped}" to targetBuddy\n'
        "end tell"
    )
    try:
        subprocess.run(
            ["osascript", "-e", script],
            capture_output=True,
            text=True,
            timeout=15,
            check=True,
        )
        last_send_time = time.time()
        logger.info("Sent iMessage to %s (%d chars)", phone_number, len(message))
        return True
    except (subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        logger.error("Failed to send iMessage: %s", exc)
        return False


def send_imessage(phone_number: str, message: str) -> bool:
    """Send a single iMessage prefixed with the bot tag."""
    return _raw_send(phone_number, f"{BOT_TAG}{message}")


def send_long_message(phone_number: str, message: str) -> bool:
    """Split *message* into ≤500-char chunks, each prefixed with the bot tag."""
    tagged = f"{BOT_TAG}{message}"

    if len(tagged) <= _CHUNK_SIZE:
        return _raw_send(phone_number, tagged)

    chunks: list[str] = []
    buf = tagged
    while buf:
        if len(buf) <= _CHUNK_SIZE:
            chunks.append(buf)
            break
        split_at = buf.rfind("\n", 0, _CHUNK_SIZE)
        if split_at == -1:
            split_at = buf.rfind(" ", 0, _CHUNK_SIZE)
        if split_at == -1:
            split_at = _CHUNK_SIZE
        chunks.append(buf[:split_at])
        buf = buf[split_at:].lstrip()

    success = True
    for i, chunk in enumerate(chunks):
        if i > 0:
            time.sleep(_INTER_MSG_DELAY)
            if not chunk.startswith(BOT_TAG):
                chunk = BOT_TAG + chunk
        if not _raw_send(phone_number, chunk):
            success = False
    return success
