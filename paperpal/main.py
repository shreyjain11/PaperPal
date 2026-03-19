"""PaperPal — main scheduler daemon with full task system."""

import logging
import os
import signal
import time

import numpy as np
import schedule

from paperpal.chat.tutor import PaperTutor
from paperpal.config import (
    BRIEFING_TIME,
    MY_PHONE_NUMBER,
    PAPERS_PER_DAY,
    RECOMMENDATION_TIME,
    TOPICS,
)
from paperpal.imessage.reader import check_chat_db_access, get_new_messages
from paperpal.imessage import sender
from paperpal.papers.embedder import embed_batch, embed_paper
from paperpal.papers.fetcher import fetch_new_papers
from paperpal.papers.store import PaperStore
from paperpal.rl.bandit import REWARD_MAP, LinUCBBandit, paper_features
from paperpal.tasks import router
from paperpal.tasks.reminders import ReminderManager
from paperpal.tasks.notes import NoteManager
from paperpal.tasks.habits import HabitManager
from paperpal.tasks.pomodoro import PomodoroManager
from paperpal.tasks.flashcards import FlashcardManager
from paperpal.tasks.daily_briefing import BriefingManager
from paperpal.tasks import (
    summarizer,
    arxiv_search,
    weather,
    define,
    translate,
    calculator,
    code_runner,
    web_fetch,
    news,
)

os.environ["TOKENIZERS_PARALLELISM"] = "false"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("paperpal")

# ── global state ───────────────────────────────────────────────────────

store: PaperStore
bandit: LinUCBBandit
tutor: PaperTutor
reminders: ReminderManager
note_mgr: NoteManager
habit_mgr: HabitManager
pomo_mgr: PomodoroManager
flash_mgr: FlashcardManager
briefing_mgr: BriefingManager

last_sent_papers: list[dict] = []
last_message_ts: float = time.time()
_running: bool = True
_conversation_active: bool = True

_DEBOUNCE_SECONDS: float = 3.0
_processed_rowids: set[int] = set()
_last_digest_time: float = 0.0
_DIGEST_COOLDOWN: float = 300.0  # 5 minutes


def _shutdown(signum: int, _frame: object) -> None:
    global _running
    logger.info("Received signal %d — shutting down …", signum)
    _running = False


# ── send helpers ───────────────────────────────────────────────────────

def _send(message: str) -> bool:
    return sender.send_imessage(MY_PHONE_NUMBER, message)


def _send_long(message: str) -> bool:
    return sender.send_long_message(MY_PHONE_NUMBER, message)


# ── daily digest ───────────────────────────────────────────────────────

def daily_recommendations() -> None:
    global last_sent_papers, _last_digest_time

    now = time.time()
    if now - _last_digest_time < _DIGEST_COOLDOWN:
        remaining = int(_DIGEST_COOLDOWN - (now - _last_digest_time))
        _send(f"Digest ran recently. Try again in {remaining // 60}m {remaining % 60}s.")
        return
    _last_digest_time = now

    logger.info("Running daily recommendation cycle")
    papers = fetch_new_papers(TOPICS)
    if not papers:
        _send("No new papers found today — I'll check again tomorrow.")
        return

    embeddings = embed_batch(papers)
    store.add_papers(papers, embeddings)
    store.save()

    selected_idx = bandit.select_arms(papers, embeddings, PAPERS_PER_DAY)
    last_sent_papers = [papers[i] for i in selected_idx]

    lines = ["Your daily picks:\n"]
    for rank, i in enumerate(selected_idx, 1):
        p = papers[i]
        abstract_short = (p.get("abstract", "") or "")[:100]
        lines.append(f"{rank}. {p['title']}\n   {abstract_short}…\n   {p.get('url', '')}\n")
    lines.append("Reply: like 1 / dislike 2 / teach 3")
    _send_long("\n".join(lines))

    for p in last_sent_papers:
        store.log_interaction(p["paperId"], "recommended")
    logger.info("Sent %d recommendations", len(last_sent_papers))


# ── paper helpers ──────────────────────────────────────────────────────

def _resolve_paper(n: int) -> dict | None:
    if 1 <= n <= len(last_sent_papers):
        return last_sent_papers[n - 1]
    return None


def _handle_feedback(paper: dict, action: str) -> None:
    emb = embed_paper(paper)
    x = paper_features(paper, emb)
    bandit.update(x, REWARD_MAP.get(action, 0.0))
    bandit.save_state()
    store.log_interaction(paper["paperId"], action)


def _paper_context() -> str:
    if not last_sent_papers:
        return ""
    return "Recently recommended papers:\n" + "\n".join(
        f"{i+1}. {p['title']}" for i, p in enumerate(last_sent_papers)
    )


# ── command dispatch ───────────────────────────────────────────────────

def process_message(text: str) -> None:
    global _conversation_active
    text = text.strip()
    cmd, args = router.dispatch(text)

    if cmd == "stop":
        _conversation_active = False
        _send("Paused. I'll still send daily picks and reminders. Say 'start' to resume.")
        return
    if cmd == "start":
        _conversation_active = True
        _send("I'm back! Ask me anything or say 'help'.")
        return

    if cmd == "like":
        n = int(args) if args.strip().isdigit() else 0
        p = _resolve_paper(n)
        if p:
            _handle_feedback(p, "like")
            _send(f"Noted, you liked \"{p['title'][:50]}\"")
        else:
            _send("That number doesn't match any paper I sent.")
        return

    if cmd == "dislike":
        n = int(args) if args.strip().isdigit() else 0
        p = _resolve_paper(n)
        if p:
            _handle_feedback(p, "dislike")
            _send("Got it — less of that kind.")
        else:
            _send("That number doesn't match any paper I sent.")
        return

    if cmd == "teach":
        n = int(args) if args.strip().isdigit() else 0
        p = _resolve_paper(n)
        if p:
            _handle_feedback(p, "teach")
            _send("Let me read that paper…")
            _send_long(tutor.explain_paper(p))
        else:
            _send("That number doesn't match any paper I sent.")
        return

    if cmd == "topics":
        _send("Your topics:\n" + "\n".join(f"  - {t}" for t in TOPICS))
        return
    if cmd == "add_topic":
        TOPICS.append(args)
        _send(f"Added \"{args}\" to your topics!")
        return

    if cmd == "digest":
        daily_recommendations()
        return

    if cmd == "time":
        from datetime import datetime as _dt
        _send(f"It's {_dt.now().strftime('%I:%M %p on %A, %B %d')}.")
        return

    if cmd == "remind":
        _send(reminders.handle(args))
        return
    if cmd == "summarize":
        _send_long(summarizer.handle(args))
        return
    if cmd == "arxiv":
        _send_long(arxiv_search.handle(args))
        return
    if cmd == "note":
        _send(note_mgr.handle_note(args))
        return
    if cmd == "notes":
        _send(note_mgr.handle_notes(args))
        return
    if cmd == "weather":
        _send(weather.handle(args))
        return
    if cmd in ("define", "explain"):
        _send_long(define.handle(args))
        return
    if cmd == "translate":
        _send(translate.handle(args))
        return
    if cmd == "calc":
        _send(calculator.handle(args))
        return
    if cmd == "run":
        _send(code_runner.handle(args))
        return
    if cmd == "briefing":
        _send_long(briefing_mgr.handle(args))
        return
    if cmd == "pomo":
        _send(pomo_mgr.handle(args))
        return
    if cmd == "flash":
        _send(flash_mgr.handle(args))
        return
    if cmd == "web_fetch":
        _send_long(web_fetch.handle(args))
        return
    if cmd == "news":
        _send_long(news.handle(args))
        return
    if cmd == "habit":
        _send(habit_mgr.handle(args))
        return

    if cmd == "help":
        _send_long(
            "PAPERS\n"
            "  fetch / digest — get papers now\n"
            "  teach 3 — explain paper #3\n"
            "  like 1 / dislike 2 — rate a paper\n"
            "  arxiv <query> — search arXiv\n"
            "  topics — list topics\n"
            "  add topic: X — track new topic\n\n"
            "LEARN\n"
            "  define <concept> — explain anything\n"
            "  flash add: Q: ... A: ... — add flashcard\n"
            "  quiz — review a flashcard\n"
            "  summarize <url> — summarize article\n"
            "  read <url> — read a webpage\n\n"
            "TOOLS\n"
            "  remind <time> <msg> — set reminder\n"
            "  calc <expr> — calculator\n"
            "  run <code> — run Python\n"
            "  translate <text> — translate\n"
            "  weather [city] — weather\n"
            "  news [topic] — headlines\n"
            "  time — current time\n\n"
            "TRACK\n"
            "  habit add/done/stats <name>\n"
            "  pomo start [mins] — focus timer\n"
            "  briefing — morning briefing\n"
            "  note <text> — save a note\n"
            "  notes search <q> — search notes\n\n"
            "stop / start — pause/resume chat\n"
            "Or just text me anything!"
        )
        return

    if cmd == "chat" and _conversation_active:
        logger.info("Chatting: %s", text[:60])
        _send_long(tutor.chat(text, paper_context=_paper_context()))


# ── message polling ────────────────────────────────────────────────────

def poll_messages() -> None:
    global last_message_ts

    if time.time() - sender.last_send_time < _DEBOUNCE_SECONDS:
        return

    messages = get_new_messages(last_message_ts)
    for msg in messages:
        rowid, text, ts = msg["rowid"], msg["text"], msg["timestamp"]
        last_message_ts = max(last_message_ts, ts)

        if rowid in _processed_rowids:
            continue
        _processed_rowids.add(rowid)
        if len(_processed_rowids) > 1000:
            _processed_rowids.clear()

        if "[PaperPal]" in text:
            continue

        logger.info("Received (rowid=%d): %s", rowid, text[:80])
        process_message(text)


def _check_timers() -> None:
    for msg in reminders.check_due():
        _send(msg)


# ── entry point ────────────────────────────────────────────────────────

def main() -> None:
    global store, bandit, tutor, last_message_ts
    global reminders, note_mgr, habit_mgr, pomo_mgr, flash_mgr, briefing_mgr

    logger.info("Starting PaperPal daemon …")
    signal.signal(signal.SIGINT, _shutdown)
    signal.signal(signal.SIGTERM, _shutdown)

    ok, detail = check_chat_db_access()
    logger.info("chat.db access: %s", "OK" if ok else detail)

    store = PaperStore()
    bandit = LinUCBBandit()
    tutor = PaperTutor()
    reminders = ReminderManager()
    note_mgr = NoteManager()
    habit_mgr = HabitManager()
    pomo_mgr = PomodoroManager(on_fire=_send)
    flash_mgr = FlashcardManager()
    briefing_mgr = BriefingManager()
    last_message_ts = time.time()

    schedule.every().day.at(RECOMMENDATION_TIME).do(daily_recommendations)
    bt = briefing_mgr.get_briefing_time() or BRIEFING_TIME
    schedule.every().day.at(bt).do(lambda: _send_long(briefing_mgr.compile_briefing()))
    logger.info("Scheduled: papers at %s, briefing at %s", RECOMMENDATION_TIME, bt)

    _send(
        "PaperPal is online! Say 'help' for all commands, "
        "'fetch' for papers, or just chat with me."
    )

    while _running:
        schedule.run_pending()
        _check_timers()
        poll_messages()
        time.sleep(5)

    for m in (reminders, note_mgr, habit_mgr, pomo_mgr, flash_mgr, briefing_mgr):
        m.close()
    store.close()
    bandit.save_state()
    logger.info("PaperPal stopped.")


if __name__ == "__main__":
    main()
