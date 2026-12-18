"""Gemini API (Google AI Studio) 클라이언트. REST로 직접 호출한다."""
import json
import random
import time

import requests

from .base import LLMClient, LLMError, QuotaExhausted

API = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


class RateLimiter:
    """분당 요청 수 제한 (단순 간격 방식)."""

    def __init__(self, rpm: float):
        self.interval = 60.0 / rpm if rpm > 0 else 0
        self.last = 0.0

    def wait(self):
        gap = time.monotonic() - self.last
        if gap < self.interval:
            time.sleep(self.interval - gap)
        self.last = time.monotonic()


class GeminiClient(LLMClient):
    def __init__(self, api_key: str, model: str, rpm: float = 10, temperature: float = 0.3,
                 max_retries: int = 5, timeout: int = 180):
        if not api_key:
            raise ValueError("GEMINI_API_KEY가 비어 있습니다 (.env 또는 환경변수 확인)")
        self.api_key = api_key
        self.model = model
        self.temperature = temperature
        self.max_retries = max_retries
        self.timeout = timeout
        self.limiter = RateLimiter(rpm)
        self.requests_made = 0

    def generate_json(self, system: str, user: str, schema: dict) -> dict:
        body = {
            "systemInstruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {
                "temperature": self.temperature,
                "responseMimeType": "application/json",
                "responseSchema": schema,
            },
        }
        url = API.format(model=self.model)
        last_err = None
        for attempt in range(self.max_retries):
            self.limiter.wait()
            self.requests_made += 1
            try:
                r = requests.post(url, headers={"x-goog-api-key": self.api_key},
                                  json=body, timeout=self.timeout)
            except requests.RequestException as e:
                last_err = LLMError(f"network: {e}")
                self._backoff(attempt)
                continue

            if r.status_code == 200:
                data = r.json()
                try:
                    text = data["candidates"][0]["content"]["parts"][0]["text"]
                    return json.loads(text)
                except (KeyError, IndexError, json.JSONDecodeError) as e:
                    reason = (data.get("candidates") or [{}])[0].get("finishReason")
                    last_err = LLMError(f"bad response ({reason}): {e}")
                    self._backoff(attempt)
                    continue

            msg = r.text[:500]
            if r.status_code == 429:
                # 일일 한도(PerDay)면 더 시도하지 않는다. 분당 한도는 기다렸다 재시도.
                if "PerDay" in msg or "per day" in msg.lower():
                    raise QuotaExhausted(msg)
                last_err = LLMError(f"429: {msg}")
                self._backoff(attempt, base=20)
                continue
            if r.status_code >= 500:
                last_err = LLMError(f"{r.status_code}: {msg}")
                self._backoff(attempt)
                continue
            # 4xx (요청 자체 문제)는 재시도해도 소용없다
            raise LLMError(f"{r.status_code}: {msg}")
        raise last_err or LLMError("unknown")

    @staticmethod
    def _backoff(attempt: int, base: float = 4):
        time.sleep(base * (2 ** attempt) + random.uniform(0, 2))
