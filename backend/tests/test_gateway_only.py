"""T-HN-002 閘道唯一出口：除了 backend/app/llm/，程式碼裡不能直接 import 模型 SDK。"""
import re
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ALLOWED_DIR = "backend/app/llm/"
PY_PATTERN = re.compile(r"^\s*(import|from)\s+(anthropic|boto3|botocore|openai|google\.generativeai|langchain\w*)\b", re.M)
JS_PATTERN = re.compile(r"""(from\s+|require\()\s*['"](@anthropic-ai/|@aws-sdk/client-bedrock|openai)""")


def tracked_code_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"],
                         cwd=REPO, capture_output=True, text=True, check=True).stdout
    return [p for p in out.splitlines() if p.endswith((".py", ".ts", ".tsx", ".js", ".mjs"))]


def test_T_HN_002_only_gateway_imports_model_sdks():
    offenders = []
    for rel in tracked_code_files():
        if rel.startswith(ALLOWED_DIR) or rel.startswith("backend/tests/"):
            continue
        text = (REPO / rel).read_text(encoding="utf-8", errors="ignore")
        pattern = PY_PATTERN if rel.endswith(".py") else JS_PATTERN
        if pattern.search(text):
            offenders.append(rel)
    assert not offenders, f"這些檔案繞過 LLM 閘道直接 import 模型 SDK：{offenders}"


def test_T_HN_002_gateway_does_not_import_sdk_in_mock_mode():
    """mock 模式不需要載入任何模型 SDK（離線 demo 保險）。"""
    code = ("import os, sys; os.environ['LLM_PROVIDER']='mock'; "
            "from app.llm.gateway import get_gateway; get_gateway(); "
            "print(','.join(m for m in ('anthropic','boto3') if m in sys.modules))")
    out = subprocess.run([sys.executable, "-c", code], cwd=REPO / "backend", capture_output=True, text=True, check=True)
    assert out.stdout.strip() == ""
