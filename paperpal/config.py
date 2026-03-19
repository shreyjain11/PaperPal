from pathlib import Path

TOPICS: list[str] = [
    "protein language models",
    "reinforcement learning",
    "machine learning explainability",
    "computational biology deep learning",
    "large language models",
    "AI agents",
    "genomics transformers",
]

MY_PHONE_NUMBER: str = "+14695370777"

IMESSAGE_CHAT_DB: Path = Path.home() / "Library" / "Messages" / "chat.db"

PAPERS_PER_DAY: int = 5
RECOMMENDATION_TIME: str = "09:00"  # 24-hour format

OLLAMA_MODEL: str = "llama3.2"
EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
EMBEDDING_DIM: int = 384

BANDIT_ALPHA: float = 0.25

DATA_DIR: Path = Path(__file__).resolve().parent / "data"

# ── task system settings ───────────────────────────────────────────────

DEFAULT_CITY: str = "Frisco, TX"
BRIEFING_TIME: str = "08:00"
POMODORO_DEFAULT_MINUTES: int = 25
POMODORO_BREAK_MINUTES: int = 5
MAX_MESSAGE_LENGTH: int = 500
RSS_CACHE_MINUTES: int = 30

NEWS_FEEDS: dict[str, str] = {
    "tech": "https://www.technologyreview.com/feed/",
    "hn": "https://hnrss.org/frontpage",
    "ai": "http://feeds.arstechnica.com/arstechnica/technology-lab",
    "bio": "http://feeds.nature.com/nbt/rss/current",
}
