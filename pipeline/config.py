"""설정. 환경변수로 덮어쓸 수 있다."""
import os
from pathlib import Path

try:
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:  # Actions에서는 env로 직접 주입
    pass

ROOT = Path(__file__).resolve().parent.parent

# 원본 데이터 (읽기 전용)
SOURCE_REPO = os.getenv("SOURCE_REPO", "kasangyong/dataset")
SOURCE_BRANCH = os.getenv("SOURCE_BRANCH", "master")
SOURCE_PATH = os.getenv("SOURCE_PATH", "data/curated/arxiv_papers")
GITHUB_TOKEN = os.getenv("GITHUB_TOKEN", "")

# LLM
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
MODEL = os.getenv("ENRICH_MODEL", "gemini-3.5-flash-lite")
HEADLINE_MODEL = os.getenv("HEADLINE_MODEL", "gemini-3.8-flash")
HEADLINE_MAX_REQUESTS = int(os.getenv("HEADLINE_MAX_REQUESTS", "18"))
DIGEST_MODEL = os.getenv("DIGEST_MODEL", HEADLINE_MODEL)
BATCH_SIZE = int(os.getenv("BATCH_SIZE", "20"))
# 무료 한도는 AI Studio의 프로젝트 화면에서 확인 후 조정한다.
RPM = float(os.getenv("RPM", "10"))
MAX_REQUESTS_PER_RUN = int(os.getenv("MAX_REQUESTS", "450"))
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.3"))

PROMPT_VERSION = "v1"
PROMPT_FILE = ROOT / "prompts" / f"enrich_{PROMPT_VERSION}.md"

# 경로
DATA_DIR = ROOT / "data"
RAW_CACHE = Path(os.getenv("RAW_CACHE", str(ROOT / ".cache" / "raw")))
ENRICHED_DIR = DATA_DIR / "enriched"
DIGEST_DIR = DATA_DIR / "digests"
FAILED_FILE = DATA_DIR / "failed.jsonl"
STATE_FILE = DATA_DIR / "state.json"
GOLDEN_FILE = ROOT / "eval" / "golden.jsonl"
GOLDEN_INPUT_FILE = ROOT / "eval" / "golden_input.jsonl"

# 골든 샘플 중 프롬프트 few-shot 예시로 쓰는 논문 (평가에서는 제외)
FEWSHOT_IDS = ["2610.25954v1", "2610.00373v1", "2610.20503v2"]
# 프롬프트 안 헤드라인 좋은 예/나쁜 예로 쓴 논문 (역시 평가에서 제외)
HEADLINE_EXAMPLE_IDS = ["2609.19900v1", "2610.14531v1", "2611.39005v1"]
EVAL_EXCLUDE = set(FEWSHOT_IDS) | set(HEADLINE_EXAMPLE_IDS)
