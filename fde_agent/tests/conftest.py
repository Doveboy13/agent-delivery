from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))


@pytest.fixture
def temp_json_dir(tmp_path: Path) -> Path:
    root = tmp_path / "json"
    root.mkdir()
    return root


@pytest.fixture
def isolated_feedback_log(tmp_path: Path) -> Path:
    log_path = tmp_path / "feedback_log.json"
    log_path.write_text(json.dumps([], ensure_ascii=False), encoding="utf-8")
    return log_path


@pytest.fixture(autouse=True)
def cleanup_streamlit_session_state():
    yield
    try:
        import streamlit as st

        for key in ("roles", "current_role", "_role_switcher"):
            if key in st.session_state:
                del st.session_state[key]
    except Exception:
        pass
