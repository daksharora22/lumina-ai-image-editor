from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class AppConfig:
    data_dir: Path
    gemini_api_key: str | None
    max_upload_mb: int = 20

    @classmethod
    def from_environment(cls) -> "AppConfig":
        api_key = os.getenv("GEMINI_API_KEY")
        try:
            import streamlit as st
            api_key = api_key or st.secrets.get("GEMINI_API_KEY")
        except Exception:
            pass
        return cls(data_dir=Path(os.getenv("LUMINA_DATA_DIR", "data")).resolve(), gemini_api_key=api_key)
