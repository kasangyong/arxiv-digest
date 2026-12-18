"""LLM 호출 인터페이스. 다른 모델로 바꿀 때는 이 인터페이스만 구현한다."""
from abc import ABC, abstractmethod


class LLMError(Exception):
    """재시도해도 되는 일반 오류."""


class QuotaExhausted(LLMError):
    """일일 한도 소진. 이번 실행은 여기서 멈춘다."""


class LLMClient(ABC):
    model: str

    @abstractmethod
    def generate_json(self, system: str, user: str, schema: dict) -> dict:
        """system/user 프롬프트를 보내고 schema에 맞는 JSON을 받는다."""
