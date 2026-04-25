"""
Groq API Key Rotation — CityGrid Traffic Incident Response.

Manages multiple Groq API keys with automatic rotation on rate-limit
or quota errors. Keys are loaded from the GROQ_API_KEYS env var
(comma-separated) and cycled round-robin on failure.
"""

import os
import time
import threading
from typing import Dict, List
from concurrent.futures import ThreadPoolExecutor

from openai import OpenAI
import openai


# ── Model Registry ───────────────────────────────────────────────
MODELS = {
    "scenario_architect": "llama-3.3-70b-versatile",
    "response_coordinator": "llama-3.1-8b-instant",
    "oversight_judge": "llama-3.3-70b-versatile",
}

GROQ_BASE_URL = "https://api.groq.com/openai/v1"


class GroqKeyRotator:
    """Thread-safe API key rotator for Groq endpoints.

    Loads keys from GROQ_API_KEYS env var (comma-separated).
    Rotates automatically on 429 rate-limit errors.
    Supports parallel calls by assigning different keys to concurrent requests.
    """

    def __init__(self, base_url: str = GROQ_BASE_URL):
        self._base_url = base_url
        self._keys = self._load_keys()
        if not self._keys:
            raise ValueError(
                "No Groq API keys found. "
                "Set GROQ_API_KEYS in .env (comma-separated)."
            )
        self._current_index = 0
        self._lock = threading.Lock()
        self._cooldowns: Dict[int, float] = {}
        self._clients: Dict[int, OpenAI] = {}
        # Track which keys are currently in-use for parallel calls
        self._in_use: set = set()

    def _load_keys(self) -> List[str]:
        """Load API keys from GROQ_API_KEYS env var (comma-separated)."""
        raw = os.getenv("GROQ_API_KEYS", "")
        keys = [k.strip() for k in raw.split(",") if k.strip()]
        if not keys:
            # Fallback to single GROQ_API_KEY
            single = os.getenv("GROQ_API_KEY", "")
            if single:
                keys = [single]
        return keys

    def _build_client(self, key_index: int) -> OpenAI:
        """Create an OpenAI-compatible client for Groq."""
        return OpenAI(
            base_url=self._base_url,
            api_key=self._keys[key_index],
        )

    def get_client(self) -> OpenAI:
        """Return a client using the next available key (prefers non-in-use keys)."""
        with self._lock:
            now = time.time()
            # First pass: find a key that's not on cooldown AND not in-use
            for _ in range(len(self._keys)):
                idx = self._current_index % len(self._keys)
                cooldown_until = self._cooldowns.get(idx, 0)
                if now >= cooldown_until and idx not in self._in_use:
                    self._in_use.add(idx)
                    self._current_index = idx + 1
                    if idx not in self._clients:
                        self._clients[idx] = self._build_client(idx)
                    return self._clients[idx]
                self._current_index += 1

            # Second pass: allow in-use keys (sequential fallback)
            self._current_index = 0
            for _ in range(len(self._keys)):
                idx = self._current_index % len(self._keys)
                cooldown_until = self._cooldowns.get(idx, 0)
                if now >= cooldown_until:
                    if idx not in self._clients:
                        self._clients[idx] = self._build_client(idx)
                    self._current_index = idx + 1
                    return self._clients[idx]
                self._current_index += 1

            # All keys on cooldown — wait for the shortest one
            shortest_idx = min(self._cooldowns, key=self._cooldowns.get)
            wait_time = self._cooldowns[shortest_idx] - now
            if wait_time > 0:
                print(f"  ⏳ All keys on cooldown. Waiting {wait_time:.1f}s...")
                time.sleep(wait_time)
            if shortest_idx not in self._clients:
                self._clients[shortest_idx] = self._build_client(shortest_idx)
            return self._clients[shortest_idx]

    def release_client(self, client: OpenAI) -> None:
        """Mark a client's key as no longer in-use."""
        with self._lock:
            for idx, c in self._clients.items():
                if c is client:
                    self._in_use.discard(idx)
                    return

    def get_current_key_masked(self) -> str:
        """Return masked version of current key for logging."""
        with self._lock:
            idx = self._current_index % len(self._keys)
            key = self._keys[idx]
            return f"{key[:8]}...{key[-4:]}"

    def mark_exhausted(self, cooldown_seconds: float = 60.0) -> None:
        """Mark current key as rate-limited and rotate to next."""
        with self._lock:
            idx = (self._current_index - 1) % len(self._keys)
            self._cooldowns[idx] = time.time() + cooldown_seconds
            self._in_use.discard(idx)
            new_idx = self._current_index % len(self._keys)
            print(
                f"  🔄 Key {idx + 1}/{len(self._keys)} rate-limited. "
                f"Rotating to key {new_idx + 1}/{len(self._keys)}."
            )

    @property
    def num_keys(self) -> int:
        return len(self._keys)

    def is_rate_limit_error(self, error: Exception) -> bool:
        """Check if an exception is a rate-limit or quota error."""
        if isinstance(error, openai.RateLimitError):
            return True
        if isinstance(error, openai.APIStatusError) and error.status_code == 429:
            return True
        return False
