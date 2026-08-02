from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from PIL import Image
from .prompts import CAPTION_PROMPT, build_edit_prompt


@dataclass
class ImageAnalysis:
    title: str
    caption: str
    tags: list[str]
    dominant_colors: list[str]

    @property
    def search_document(self) -> str:
        return " | ".join([self.title, self.caption, ", ".join(self.tags), ", ".join(self.dominant_colors)])


class GeminiService:
    understanding_model = "gemini-3.6-flash"
    editing_model = "gemini-3.1-flash-image"
    embedding_model = "gemini-embedding-2"

    def __init__(self, api_key: str | None):
        self.api_key = api_key
        self._client = None

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    @property
    def client(self):
        if not self.api_key:
            raise RuntimeError("Gemini is not configured. Add GEMINI_API_KEY to your environment or Streamlit secrets.")
        if self._client is None:
            from google import genai
            self._client = genai.Client(api_key=self.api_key)
        return self._client

    def analyze_image(self, image: Image.Image, filename: str) -> ImageAnalysis:
        if not self.is_configured:
            return self.local_analysis(filename)
        from google.genai import types
        response = self.client.models.generate_content(
            model=self.understanding_model,
            contents=[CAPTION_PROMPT.format(filename=filename), image],
            config=types.GenerateContentConfig(response_mime_type="application/json"),
        )
        data = self._parse_json(response.text)
        return ImageAnalysis(
            str(data.get("title") or Path(filename).stem)[:80],
            str(data.get("caption") or "AI-analyzed image.")[:1000],
            self._clean_list(data.get("tags"), 12), self._clean_list(data.get("dominant_colors"), 5),
        )

    @staticmethod
    def local_analysis(filename: str) -> ImageAnalysis:
        """Create deterministic metadata when Gemini is unavailable."""
        stem = Path(filename).stem.replace("_", " ").replace("-", " ").strip().title() or "Untitled image"
        tags = [word.lower() for word in re.findall(r"[A-Za-z0-9]+", stem)[:8]] or ["uploaded"]
        return ImageAnalysis(
            title=stem[:48],
            caption=f"An uploaded image named {stem}. Add a Gemini API key to generate a detailed visual description.",
            tags=tags,
            dominant_colors=[],
        )
    def edit_image(self, image: Image.Image, instruction: str) -> tuple[Image.Image, str]:
        from google.genai import types
        response = self.client.models.generate_content(
            model=self.editing_model,
            contents=[build_edit_prompt(instruction), image],
            config=types.GenerateContentConfig(response_modalities=["TEXT", "IMAGE"]),
        )
        note = ""
        for candidate in response.candidates or []:
            for part in candidate.content.parts or []:
                if getattr(part, "text", None):
                    note = part.text.strip()
                inline = getattr(part, "inline_data", None)
                if inline and inline.data:
                    import io
                    return Image.open(io.BytesIO(inline.data)).convert("RGB"), note
        raise RuntimeError("Gemini did not return an edited image. Try a more specific instruction.")

    def embed_document(self, text: str) -> list[float] | None:
        return self._embed(text, "RETRIEVAL_DOCUMENT")

    def embed_query(self, text: str) -> list[float] | None:
        return self._embed(text, "RETRIEVAL_QUERY")

    def _embed(self, text: str, task_type: str) -> list[float] | None:
        if not self.is_configured or not text.strip():
            return None
        from google.genai import types
        result = self.client.models.embed_content(
            model=self.embedding_model, contents=text[:8000],
            config=types.EmbedContentConfig(task_type=task_type, output_dimensionality=768),
        )
        if not result.embeddings:
            return None
        values = result.embeddings[0].values
        return list(values) if values else None

    @staticmethod
    def _clean_list(value, limit: int) -> list[str]:
        if not isinstance(value, list):
            return []
        cleaned = []
        for item in value:
            text = str(item).strip().lower()
            if text and text not in cleaned:
                cleaned.append(text[:60])
        return cleaned[:limit]

    @staticmethod
    def _parse_json(text: str) -> dict:
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            match = re.search(r"\{.*\}", text, re.DOTALL)
            if not match:
                raise RuntimeError("Gemini returned an unreadable image description.")
            return json.loads(match.group(0))



