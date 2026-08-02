# Lumina — AI-powered image editing platform

Lumina is a portfolio-ready Streamlit MVP for organizing, understanding, searching, and editing images with natural-language instructions. It uses one Google Gemini API key and stores originals, metadata, embeddings, and edit history locally.

## What it does

- Uploads JPG, PNG, and WebP images into a visual library
- Generates editorial titles, rich captions, tags, and colors with Gemini 3.6 Flash
- Searches captions and tags semantically with Gemini Embedding 2
- Edits an image from a custom instruction or six useful presets
- Saves every result as a non-destructive version that can be viewed or restored
- Exports the current version as PNG
- Remains usable for local uploads and keyword search when no API key is configured

## AI model architecture

| Job | Google model | Reason |
|---|---|---|
| Image understanding and captions | `gemini-3.6-flash` | Latest stable Flash model; multimodal input and structured text output |
| Image editing | `gemini-3.1-flash-image` | Current Gemini Flash model that supports image output and image-to-image editing |
| Semantic search | `gemini-embedding-2` | Current multimodal embedding model; 768-dimensional vectors are stored in SQLite |

Gemini 3.6 Flash accepts images but returns text only, so it cannot perform the final pixel edit. Lumina uses Gemini 3.1 Flash Image for that stage while keeping all intelligence in the Gemini family.

## Architecture

```text
Streamlit UI
├── Library: upload, semantic search, grid, metadata
└── Studio: prompt presets, custom edits, export, version restore
        │
        ├── GeminiService
        │   ├── Gemini 3.6 Flash → captions and tags
        │   ├── Gemini 3.1 Flash Image → edited pixels
        │   └── Gemini Embedding 2 → search vectors
        │
        └── LibraryStore
            ├── SQLite → metadata, vectors, version graph
            └── data/images/<asset-id>/v###.png → immutable files
```

## Run locally

1. Install Python 3.11 or newer.
2. Create a virtual environment and install dependencies:

   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```

3. Create `.streamlit/secrets.toml`:

   ```toml
   GEMINI_API_KEY = "your-key"
   ```

4. Start the app:

   ```powershell
   streamlit run app.py
   ```

## Deploy on Streamlit Community Cloud

1. Push this repository to GitHub.
2. In Streamlit Community Cloud, choose **Create app**, select the repository, and set the main file to `app.py`.
3. Add `GEMINI_API_KEY = "your-key"` under **Advanced settings → Secrets**.
4. Deploy.

Community Cloud has an ephemeral local filesystem. For a longer-lived production deployment, replace `LibraryStore` with Cloud SQL plus object storage. Its interface is separated so this does not require rewriting the UI or Gemini integration.

## Prompt engineering

Caption prompts require a strict JSON contract and prohibit unsupported identity claims. Edit prompts frame the uploaded image as the canonical composition, enumerate preservation constraints, and request realistic lighting, edges, shadows, reflections, and textures. Presets provide narrowly scoped, repeatable instructions; custom prompts are wrapped in the same preservation template.

## Security and limitations

- The API key is read from an environment variable or Streamlit secrets and is never written to SQLite.
- Files are decoded and verified with Pillow, limited to 20 MB, and constrained by pixel count.
- Generated images may include Google SynthID.
- Model outputs can vary; users should review edits before publishing.
- This MVP is single-workspace. Add authentication and per-user storage before public multi-tenant use.

## Suggested investor demo

Upload three visually different images, search using a conceptual phrase, open a match in Studio, run a preset, create a custom edit, compare the history, restore the original, and export the final version.

## Week 3 search and index management

Search vectors are stored in the local SQLite database as JSON arrays, so no separate vector database is required for the MVP. The Library dashboard reports index coverage. Use **Rebuild search index** in the app or run `python week3_reindex.py` after adding a Gemini key to backfill missing vectors. Query and document embeddings use their correct retrieval task types; results blend semantic similarity with keyword evidence and degrade safely to keyword-only search.

See [USAGE.md](USAGE.md), [WEEK3_README.md](WEEK3_README.md), and [docs/ARCHITECTURE_WEEK3.md](docs/ARCHITECTURE_WEEK3.md).

## Test

```powershell
pip install -r requirements.txt -r requirements-dev.txt
pytest -q
```

The included GitHub Actions workflow runs the test suite on pushes and pull requests.
