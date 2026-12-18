"""초록에 적힌 링크에서 코드 저장소·프로젝트 페이지를 뽑는다 (LLM 없이, 규칙으로)."""
import re

URL_RE = re.compile(r"https?://[^\s<>\"'()\[\]{}]+")
CODE_HOSTS = ("github.com", "gitlab.com", "huggingface.co", "anonymous.4open.science", "bitbucket.org",
              "codeberg.org", "pypi.org", "zenodo.org", "kaggle.com")


def _clean(u: str) -> str:
    u = u.rstrip(".,;:!?")
    # 줄바꿈으로 끊긴 초록에서 붙어 나온 꼬리 정리
    return u


def extract_links(abstract: str) -> dict:
    """{"code_url": str, "page_url": str} (없으면 빈 문자열)."""
    code = page = ""
    for raw in URL_RE.findall(abstract or ""):
        u = _clean(raw)
        host = re.sub(r"^https?://(www\.)?", "", u).split("/")[0].lower()
        if any(host == h or host.endswith("." + h) for h in CODE_HOSTS) and not host.endswith("github.io"):
            code = code or u
        else:
            page = page or u
    return {"code_url": code, "page_url": page}
