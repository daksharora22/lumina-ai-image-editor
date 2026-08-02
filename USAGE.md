# Lumina usage guide

## 1. Install and configure

Install Python 3.11 or newer, create a virtual environment, and install `requirements.txt`. Add one Gemini API key through `GEMINI_API_KEY` or `.streamlit/secrets.toml`; never commit that secrets file.

Start the app with:

```powershell
streamlit run app.py
```

## 2. Upload images

Open **Library**, choose **Upload images**, select JPG/PNG/WebP files, and click **Analyze & add**. Each image is validated, normalized, captioned, indexed, and saved as Version 1. If Gemini captioning is unavailable, Lumina stores safe filename-based metadata so the upload is not lost.

## 3. Search naturally

Type a description such as:

- `sunset over a beach`
- `mountains with snow`
- `minimal product photo in blue`
- `person standing on the left`

With a configured API key, Lumina blends semantic similarity and keyword evidence. Without a key—or during a temporary API problem—it automatically uses caption/tag keyword matching.

The **Search index** card shows indexed images versus total images. If coverage is incomplete, open the index panel and click **Rebuild search index**. The same operation is available from the terminal:

```powershell
python week3_reindex.py
```

## 4. Edit an image

Open any library card, enter a specific edit instruction, and choose **Generate edit**. Presets cover background removal, object cleanup, color changes, lighting, professional enhancement, and social-media styling. Gemini returns new pixels; Lumina never overwrites the original.

## 5. Use version history

Every successful edit appears as a timestamped thumbnail. Select **Restore this version** to make an older version current. Restoring also restores its caption, tags, colors, size, and search vector. Export the current canvas with **Export image**.

## 6. Troubleshooting

- **AI is paused:** confirm `GEMINI_API_KEY` is present and restart Streamlit.
- **Some images are not indexed:** use **Rebuild search index**; keyword search remains available meanwhile.
- **An edit failed:** simplify the instruction, confirm quota/network access, and try again.
- **Upload rejected:** use a valid JPG/PNG/WebP under 20 MB and 40 megapixels.
- **Cloud data disappeared:** Streamlit Community Cloud storage is ephemeral; use object storage plus Postgres/pgvector for production persistence.

## 7. Deploy

Push the code to GitHub, create a Streamlit Community Cloud app, select `app.py`, and add `GEMINI_API_KEY` in the deployment secrets. Do not upload `.env`, `.streamlit/secrets.toml`, or the local `data/` directory.
