import hashlib
import io
import os
import subprocess
import sys

import pytest

from app.components import snapshot
from src.config import PROJECT_ROOT
from src.competition import build


def test_snapshot_integrity(tmp_path, monkeypatch):
    payload = b"example snapshot"
    url = "https://example.invalid/private"
    target = tmp_path / "example.duckdb"

    def response(*args, **kwargs):
        stream = io.BytesIO(payload)
        stream.geturl = lambda: url
        return stream

    monkeypatch.setattr(snapshot, "urlopen", response)
    with pytest.raises(ValueError):
        snapshot.install(target, url, "0" * 64)
    assert not target.exists()
    snapshot.install(target, url, hashlib.sha256(payload).hexdigest())
    assert target.read_bytes() == payload


def test_judge_session(tmp_path):
    # Separate process prevents the demo configuration leaking into auth tests.
    script = """
from streamlit.testing.v1 import AppTest
from pathlib import Path
import sys
from app.components import data_loader
data_loader.DATABASE_PATH = Path(sys.argv[1])
from app.components.data_loader import load_output_csv, PUBLIC
from app.pages.p7_ask_the_data import SUGGESTED_QUESTIONS
from src.ask_data import answer_question
from src.config import PROJECT_ROOT
assert PUBLIC
at = AppTest.from_file(PROJECT_ROOT / 'app/main.py', default_timeout=60).run()
assert not at.exception and at.radio and not at.error
assert len(at.radio[0].options) == 6
for option in at.radio[0].options:
    at.radio[0].set_value(option).run()
    assert not at.exception and not at.error, option
for question in SUGGESTED_QUESTIONS:
    assert answer_question(question, table_reader=load_output_csv)['answer']
try:
    answer_question('SQL: SELECT 1', table_reader=load_output_csv)
except ValueError:
    pass
else:
    raise AssertionError('Public SQL must be disabled')
"""
    env = dict(os.environ, ZIPPTO_PUBLIC_DEMO="1", ZIPPTO_ENV="production",
               ZIPPTO_AUTH_DISABLED="false", PYTHONUTF8="1")
    target = tmp_path / "competition.duckdb"
    build(target)
    subprocess.run([sys.executable, "-c", script, str(target)], env=env, cwd=PROJECT_ROOT, check=True)
