"""Conversational AI + paper Q&A powered by a local Ollama LLM."""

import logging

import ollama as _ollama_client

from paperpal.config import OLLAMA_MODEL

logger = logging.getLogger(__name__)

_EXPLAIN_SYSTEM = (
    "You are a research paper tutor. Explain this paper clearly and concisely "
    "in 2-3 short paragraphs suitable for iMessage. Focus on: what problem it "
    "solves, the key method, and why it matters. Keep it accessible but accurate."
)

_CHAT_SYSTEM = (
    "You are PaperPal, a friendly AI research assistant that lives in iMessage. "
    "You help the user discover and understand ML/AI and computational biology papers. "
    "Keep responses concise and conversational (this is iMessage, not email). "
    "If the user asks about a paper you've discussed, reference it naturally. "
    "You can also chat casually — you're a knowledgeable friend, not a rigid bot."
)


def _is_ollama_available() -> bool:
    try:
        _ollama_client.list()
        return True
    except Exception:
        return False


class PaperTutor:
    """Conversational AI that can explain papers, answer questions, and chat."""

    def __init__(self) -> None:
        self._history: list[dict] = []
        self._current_paper: dict | None = None
        self._chat_history: list[dict] = []

    def explain_paper(self, paper: dict) -> str:
        """Generate a concise iMessage-friendly explanation of *paper*."""
        if not _is_ollama_available():
            return "Local LLM not running. Start Ollama first."

        self._current_paper = paper
        self._history = []

        user_msg = f"Title: {paper.get('title', '')}\n\nAbstract: {paper.get('abstract', '')}"
        try:
            resp = _ollama_client.chat(
                model=OLLAMA_MODEL,
                messages=[
                    {"role": "system", "content": _EXPLAIN_SYSTEM},
                    {"role": "user", "content": user_msg},
                ],
                options={"num_predict": 400},
            )
            answer = resp["message"]["content"]
            self._history = [
                {"role": "user", "content": user_msg},
                {"role": "assistant", "content": answer},
            ]
            self._chat_history.append({"role": "assistant", "content": f"[Explained paper: {paper.get('title', '')}]"})
            return answer
        except Exception as exc:
            logger.error("Ollama error: %s", exc)
            return "Failed to generate explanation — is Ollama running?"

    def answer_question(self, paper: dict, question: str) -> str:
        """Answer a follow-up *question* about *paper*, keeping conversation context."""
        if not _is_ollama_available():
            return "Local LLM not running. Start Ollama first."

        if paper.get("paperId") != (self._current_paper or {}).get("paperId"):
            self._current_paper = paper
            self._history = []

        system_prompt = (
            f"You are a research paper tutor. The user is asking about this paper:\n\n"
            f"Title: {paper.get('title', '')}\n"
            f"Abstract: {paper.get('abstract', '')}\n\n"
            "Answer concisely (suitable for iMessage). Be accurate and helpful."
        )
        self._history.append({"role": "user", "content": question})

        try:
            resp = _ollama_client.chat(
                model=OLLAMA_MODEL,
                messages=[{"role": "system", "content": system_prompt}] + self._history,
                options={"num_predict": 400},
            )
            answer = resp["message"]["content"]
            self._history.append({"role": "assistant", "content": answer})
            return answer
        except Exception as exc:
            logger.error("Ollama error: %s", exc)
            return "Failed to get answer — is Ollama running?"

    def chat(self, message: str, paper_context: str = "") -> str:
        """Free-form conversational response."""
        if not _is_ollama_available():
            return "Local LLM not running. Start Ollama first."

        system = _CHAT_SYSTEM
        if paper_context:
            system += f"\n\nRecent paper context:\n{paper_context}"

        self._chat_history.append({"role": "user", "content": message})

        # Keep only the last 20 messages to avoid context overflow
        recent = self._chat_history[-20:]

        try:
            resp = _ollama_client.chat(
                model=OLLAMA_MODEL,
                messages=[{"role": "system", "content": system}] + recent,
                options={"num_predict": 300},
            )
            answer = resp["message"]["content"]
            self._chat_history.append({"role": "assistant", "content": answer})
            return answer
        except Exception as exc:
            logger.error("Ollama error: %s", exc)
            return "Failed to respond — is Ollama running?"
