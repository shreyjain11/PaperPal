# PaperPal

A local macOS app that sends personalized ML/AI paper recommendations to your iMessage, learns your preferences with reinforcement learning, and gives you a full AI assistant — all running locally with zero API costs.

## What It Does

1. **Daily paper digest** — Fetches new papers from Semantic Scholar across your research topics, ranks them with a LinUCB contextual bandit, and texts you the top picks every morning.
2. **Conversational AI** — Chat with PaperPal about anything via iMessage. It uses Ollama (local LLM) to explain papers, define concepts, translate text, and more.
3. **Full task system** — Reminders, notes with semantic search, habit tracking, flashcards with spaced repetition, arXiv search, weather, news, calculator, Python runner — all via iMessage.

## Prerequisites

- **macOS** (Ventura or later)
- **Python 3.11+** (via Homebrew, conda, or system)
- **Ollama** — [install from ollama.com](https://ollama.com)
- **Full Disk Access** for Terminal — System Settings → Privacy & Security → Full Disk Access → toggle Terminal ON

## Setup

```bash
# 1. Clone the repo
git clone https://github.com/YOUR_USERNAME/PaperPal.git
cd PaperPal

# 2. Install dependencies + pull the LLM model
chmod +x setup.sh && ./setup.sh

# 3. Set your phone number
# Open paperpal/config.py and set MY_PHONE_NUMBER to your iMessage number
# Also set DEFAULT_CITY to your city for weather

# 4. Make sure Ollama is running
ollama serve

# 5. Run PaperPal
./run.sh
```

## Running as a Background Service

PaperPal can auto-start on login and restart if it crashes:

```bash
# Install the service
./install_service.sh

# Check logs
tail -f paperpal.log

# Uninstall
./uninstall_service.sh
```

## All Commands (via iMessage)

### Papers
| Command | Example | What it does |
|---|---|---|
| `fetch` / `digest` | `fetch` | Get paper recommendations now |
| `teach <n>` | `teach 3` | Explain paper #3 via local LLM |
| `like <n>` / `dislike <n>` | `like 1` | Rate a paper (trains the RL model) |
| `arxiv <query>` | `arxiv protein folding` | Search arXiv, top 5 results |
| `topics` | `topics` | List your research topics |
| `add topic: <name>` | `add topic: drug discovery` | Track a new topic |

### Learn
| Command | Example | What it does |
|---|---|---|
| `define <concept>` | `define attention mechanism` | Explain any concept |
| `flash add: Q: ... A: ...` | `flash add: Q: What is RLHF? A: ...` | Add a flashcard |
| `quiz` | `quiz` | Review a flashcard (spaced repetition) |
| `summarize <url>` | `summarize https://arxiv.org/abs/...` | Summarize any article |
| `read <url>` | `read https://example.com` | Extract and read a webpage |

### Tools
| Command | Example | What it does |
|---|---|---|
| `remind <time> <msg>` | `remind 2h check training run` | Set a reminder |
| `calc <expr>` | `calc 2**10 + 15*3` | Calculator |
| `run <code>` | `run print([x**2 for x in range(10)])` | Run Python snippets |
| `translate <text>` | `translate hola como estas` | Translate via LLM |
| `weather [city]` | `weather` / `weather NYC` | Current weather |
| `news [topic]` | `news` / `news ai` | Latest headlines from RSS |
| `time` | `time` | Current date and time |

### Track
| Command | Example | What it does |
|---|---|---|
| `habit add <name>` | `habit add exercise` | Start tracking a habit |
| `habit done <name>` | `habit done exercise` | Log today's completion |
| `habit stats <name>` | `habit stats exercise` | See streaks and stats |
| `pomo start [mins]` | `pomo start 25` | Start a focus timer |
| `briefing` | `briefing` | Morning briefing (weather + reminders + habits) |
| `note <text>` | `note look into LoRA` | Save a note |
| `notes search <q>` | `notes search fine-tuning` | Semantic search your notes |

### Mode
| Command | What it does |
|---|---|
| `stop` | Pause conversation mode (commands still work) |
| `start` | Resume conversation mode |
| Any other text | Chat freely with the AI |

## How the RL Works

PaperPal uses **LinUCB**, a contextual bandit algorithm. Each paper is a 389-dimensional feature vector (384-dim sentence embedding + 5 metadata features). When you like/dislike papers, the bandit updates its weight vector to learn your preferences. It balances *exploitation* (papers like ones you liked) with *exploration* (trying new directions). The model persists across restarts.

## Architecture

```
paperpal/
├── main.py                     # Daemon: scheduler + message polling + command dispatch
├── config.py                   # All settings (phone number, topics, city, etc.)
├── imessage/
│   ├── reader.py               # Reads messages from chat.db (macOS typedstream parser)
│   └── sender.py               # Sends iMessages via AppleScript
├── papers/
│   ├── fetcher.py              # Semantic Scholar API client
│   ├── embedder.py             # sentence-transformers embeddings
│   └── store.py                # FAISS index + SQLite metadata
├── rl/
│   └── bandit.py               # LinUCB contextual bandit
├── chat/
│   └── tutor.py                # Ollama-powered conversational AI
├── tasks/
│   ├── router.py               # Command prefix matching
│   ├── reminders.py            # Reminder system (SQLite-backed)
│   ├── summarizer.py           # URL summarization (BeautifulSoup + Ollama)
│   ├── arxiv_search.py         # arXiv Atom API search
│   ├── notes.py                # Notes with semantic search
│   ├── weather.py              # wttr.in (free, no API key)
│   ├── define.py               # Concept explainer via Ollama
│   ├── translate.py            # Translation via Ollama
│   ├── calculator.py           # Sandboxed math eval
│   ├── code_runner.py          # Python snippet runner (subprocess, 5s timeout)
│   ├── daily_briefing.py       # Compiled morning briefing
│   ├── pomodoro.py             # Focus timer with session tracking
│   ├── flashcards.py           # Spaced repetition (SM-2 inspired)
│   ├── web_fetch.py            # Webpage text extractor
│   ├── news.py                 # RSS feed reader (cached)
│   └── habits.py               # Habit tracker with streaks
└── utils/
    ├── time_parser.py          # Natural language time parsing
    └── sanitizer.py            # Safe eval + text truncation
```

## Tech Stack

- **Python 3.11+** — core runtime
- **Ollama** (Llama 3.2) — local LLM for chat, explanations, translation
- **sentence-transformers** (all-MiniLM-L6-v2) — paper & note embeddings
- **FAISS** — vector similarity search
- **SQLite** — paper metadata, reminders, notes, habits, flashcards
- **Semantic Scholar API** — paper discovery (free, no key)
- **AppleScript** — iMessage sending
- **macOS chat.db** — iMessage reading

No paid APIs. No cloud services. Everything runs on your Mac.

## Note on iMessage Self-Texting

PaperPal sends messages to your own phone number via AppleScript. In iMessage, this creates a "Note to Self" conversation where every message appears as both a sent (blue) and received (gray) bubble. This is a visual artifact of self-texting, not a bug — the bot processes and responds to each command exactly once. All bot messages are prefixed with `[PaperPal]` for clear identification.

## License

MIT
