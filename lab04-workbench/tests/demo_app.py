"""Демонстраційний режим без ключа API: підмінні моделі, тимчасове сховище і журнал.

Запуск: uv run streamlit run tests/demo_app.py
"""

import os
import sys
import tempfile
from pathlib import Path

import streamlit as st

ROOT = str(Path(__file__).resolve().parents[1])
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from streamlit_app import main  # noqa: E402
from tests.helpers import build_fake_service  # noqa: E402

if "service" not in st.session_state:  # кожна сесія, тобто кожен учасник, починає з чистого сховища
    st.session_state["service"] = build_fake_service(
        Path(tempfile.mkdtemp(prefix="workbench-demo-")), delay=1.0
    )

# Шляхи нотаток збігаються зі справжнім сховищем, тому посилання відкриває його в Obsidian.
# Збереження і пошук при цьому працюють лише з тимчасовою копією.
st.session_state["service"].vault_name = os.getenv("OBSIDIAN_VAULT_NAME", "kb-vault")

main(demo=True)
