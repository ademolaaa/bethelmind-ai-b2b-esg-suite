#!/usr/bin/env python3
"""
1-Click Automated Deployer & Smoke Tester for Bethelmind AI B2B Suite (HF Space)
"""

import os
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv
from huggingface_hub import CommitOperationAdd, HfApi

BASE_DIR = Path(__file__).resolve().parent.parent
HF_SPACE_DIR = Path(__file__).resolve().parent
REPO_ID = "tosinoye/bethelmind-ai-b2b-suite"
SPACE_URL = "https://tosinoye-bethelmind-ai-b2b-suite.static.hf.space"


def main() -> None:
    load_dotenv(BASE_DIR / ".env")
    token = os.getenv("HF_TOKEN", "").strip()
    if not token:
        print("ERROR: HF_TOKEN missing in .env")
        sys.exit(1)

    api = HfApi(token=token)

    ops = [
        CommitOperationAdd(path_in_repo="index.html", path_or_fileobj=str(HF_SPACE_DIR / "index.html")),
        CommitOperationAdd(path_in_repo="app.py", path_or_fileobj=str(HF_SPACE_DIR / "app.py")),
        CommitOperationAdd(path_in_repo="requirements.txt", path_or_fileobj=str(HF_SPACE_DIR / "requirements.txt")),
        CommitOperationAdd(path_in_repo="README.md", path_or_fileobj=str(HF_SPACE_DIR / "README.md")),
    ]
    commit = api.create_commit(
        repo_id=REPO_ID,
        repo_type="space",
        operations=ops,
        commit_message="Automated deploy of Bethelmind AI B2B Suite",
    )
    print(f"Committed to Space: {commit.commit_url}")

    pro_keys = os.getenv("BETHELMIND_PRO_KEYS", "").strip()
    if pro_keys:
        api.add_space_secret(repo_id=REPO_ID, key="BETHELMIND_PRO_KEYS", value=pro_keys)
        print("Synced BETHELMIND_PRO_KEYS secret.")

    rt = api.get_space_runtime(REPO_ID)
    print(f"Space Runtime Stage: {rt.stage}")

    try:
        resp = requests.get(SPACE_URL, timeout=15)
        print(f"Live HTTP Check ({SPACE_URL}): {resp.status_code}")
    except Exception as exc:
        print(f"Live HTTP Check failed: {exc}")


if __name__ == "__main__":
    main()
