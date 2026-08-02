from __future__ import annotations

import io
import logging
from pathlib import Path

import streamlit as st
from PIL import Image

from lumina.ai import GeminiService
from lumina.config import AppConfig
from lumina.prompts import EDIT_PRESETS
from lumina.storage import LibraryStore
from lumina.ui import apply_theme, empty_state, render_asset_card, render_stat

st.set_page_config(page_title="Lumina — AI image studio", page_icon="✦", layout="wide", initial_sidebar_state="expanded")
config = AppConfig.from_environment()
store = LibraryStore(config.data_dir)
ai = GeminiService(config.gemini_api_key)
apply_theme()
logger = logging.getLogger(__name__)

if "page" not in st.session_state:
    st.session_state.page = "Library"
if "selected_asset_id" not in st.session_state:
    st.session_state.selected_asset_id = None


def go_to_asset(asset_id: str) -> None:
    st.session_state.selected_asset_id = asset_id
    st.session_state.page = "Studio"


def get_uploaded_image(uploaded_file) -> Image.Image:
    payload = uploaded_file.getvalue()
    if len(payload) > config.max_upload_mb * 1024 * 1024:
        raise ValueError(f"{uploaded_file.name} exceeds the {config.max_upload_mb} MB limit.")
    image = Image.open(io.BytesIO(payload))
    image.verify()
    image = Image.open(io.BytesIO(payload))
    if image.width * image.height > 40_000_000:
        raise ValueError(f"{uploaded_file.name} is too large to process safely.")
    return image.convert("RGB")


def asset_search_document(asset: dict) -> str:
    return " | ".join(
        [
            asset["title"],
            asset["caption"],
            ", ".join(asset["tags"]),
            ", ".join(asset["dominant_colors"]),
        ]
    )


def process_uploads(files) -> None:
    progress = st.progress(0, text="Preparing your images…")
    created = 0
    caption_fallbacks = 0
    embedding_failures = 0
    for index, uploaded in enumerate(files):
        try:
            image = get_uploaded_image(uploaded)
            try:
                analysis = ai.analyze_image(image, uploaded.name)
            except Exception:
                logger.exception("Gemini captioning failed for %s", uploaded.name)
                analysis = ai.local_analysis(uploaded.name)
                caption_fallbacks += 1

            embedding = None
            if ai.is_configured:
                try:
                    embedding = ai.embed_document(analysis.search_document)
                except Exception:
                    logger.exception("Embedding generation failed for %s", uploaded.name)
                    embedding_failures += 1

            asset = store.create_asset(
                image=image,
                original_filename=uploaded.name,
                title=analysis.title,
                caption=analysis.caption,
                tags=analysis.tags,
                dominant_colors=analysis.dominant_colors,
                embedding=embedding,
            )
            created += 1
            st.session_state.selected_asset_id = asset["id"]
        except Exception:
            logger.exception("Upload failed for %s", uploaded.name)
            st.error(f"Couldn’t add {uploaded.name}. Check the file and try again.")
        progress.progress((index + 1) / len(files), text=f"Added {index + 1} of {len(files)}")

    progress.empty()
    if created:
        st.toast(f"{created} image{'s' if created != 1 else ''} added to your library", icon="✓")
    if caption_fallbacks:
        st.warning(f"{caption_fallbacks} image caption request failed, so safe filename metadata was stored instead.")
    if embedding_failures:
        st.warning(f"{embedding_failures} image embedding request failed. Use Rebuild search index to retry.")


def rebuild_search_index() -> None:
    if not ai.is_configured:
        st.error("Add your Gemini API key before rebuilding the search index.")
        return

    missing = store.list_assets_missing_embeddings()
    if not missing:
        st.toast("Every image is already indexed", icon="✓")
        return

    progress = st.progress(0, text="Building semantic search vectors…")
    indexed = 0
    failed = 0
    for position, asset in enumerate(missing, start=1):
        try:
            embedding = ai.embed_document(asset_search_document(asset))
            if not embedding:
                raise RuntimeError("No embedding was returned.")
            store.update_asset_embedding(asset["id"], embedding)
            indexed += 1
        except Exception:
            logger.exception("Search indexing failed for asset %s", asset["id"])
            failed += 1
        progress.progress(position / len(missing), text=f"Indexed {position} of {len(missing)}")
    progress.empty()

    if indexed:
        st.toast(f"{indexed} image{'s' if indexed != 1 else ''} indexed", icon="✓")
    if failed:
        st.warning(f"{failed} image{'s' if failed != 1 else ''} could not be indexed. You can retry later.")
    st.rerun()

def sidebar() -> None:
    with st.sidebar:
        st.markdown('''
            <div class="brand"><span class="brand-mark">✦</span>
            <div><strong>Lumina</strong><small>AI IMAGE STUDIO</small></div></div>
        ''', unsafe_allow_html=True)
        st.caption("WORKSPACE")
        for label, icon in (("Library", "▦"), ("Studio", "◫")):
            active = st.session_state.page == label
            if st.button(f"{icon}  {label}", key=f"nav_{label}", use_container_width=True,
                         type="primary" if active else "secondary",
                         disabled=label == "Studio" and not st.session_state.selected_asset_id):
                st.session_state.page = label
                st.rerun()
        st.markdown('<div class="sidebar-spacer"></div>', unsafe_allow_html=True)
        status = "Gemini connected" if ai.is_configured else "Add API key to enable AI"
        status_class = "online" if ai.is_configured else "offline"
        st.markdown(f'''<div class="model-card"><div class="eyebrow">AI ENGINE</div>
            <strong>Gemini 3.6 Flash</strong><span><i class="{status_class}"></i>{status}</span></div>''',
            unsafe_allow_html=True)
        st.caption("Images stay in this workspace. Your key is read from secrets and is never stored in the library.")


def upload_panel() -> None:
    with st.popover("＋  Upload images", use_container_width=False):
        st.markdown("#### Add to your library")
        st.caption("JPG, PNG or WebP · up to 20 MB each")
        files = st.file_uploader("Choose images", type=["jpg", "jpeg", "png", "webp"],
                                 accept_multiple_files=True, label_visibility="collapsed")
        if not ai.is_configured:
            st.info("Uploads work now. Add `GEMINI_API_KEY` to enable AI captions, search, and editing.")
        if st.button("Analyze & add", type="primary", use_container_width=True, disabled=not files):
            process_uploads(files)
            st.rerun()


def library_page() -> None:
    top_left, top_right = st.columns([5, 1.25], vertical_alignment="center")
    with top_left:
        st.markdown('<div class="eyebrow">YOUR CREATIVE UNIVERSE</div>', unsafe_allow_html=True)
        st.title("Image library")
        st.caption("Find a visual, explore its story, or turn an idea into your next version.")
    with top_right:
        upload_panel()

    assets = store.list_assets()
    total_versions = store.count_versions()
    index_stats = store.search_index_stats()
    for column, args in zip(st.columns(4), [
        ("Images", len(assets), "All originals"),
        ("Edits", max(0, total_versions - len(assets)), "Saved versions"),
        ("Search index", f"{index_stats['indexed']}/{index_stats['total']}", "Gemini vectors"),
        ("Storage", store.formatted_storage_size(), "Local & private"),
    ]):
        with column:
            render_stat(*args)

    if index_stats["missing"]:
        with st.expander(
            f"Search index · {index_stats['missing']} image{'s' if index_stats['missing'] != 1 else ''} need embeddings"
        ):
            st.caption(
                "Images without vectors still use keyword matching. Rebuild the index to enable semantic retrieval across the full library."
            )
            if st.button(
                "Rebuild search index",
                type="primary",
                disabled=not ai.is_configured,
                key="rebuild_search_index",
            ):
                rebuild_search_index()
            if not ai.is_configured:
                st.info("Add your Gemini API key to generate missing embeddings.")

    st.markdown('<div class="section-gap"></div>', unsafe_allow_html=True)
    search_col, filter_col = st.columns([5, 1.3], vertical_alignment="center")
    with search_col:
        query = st.text_input(
            "Search your library",
            placeholder="Try “sunset,” “mountains,” or “minimal product photos”…",
            label_visibility="collapsed",
            key="library_search",
        )
    with filter_col:
        sort = st.selectbox(
            "Sort images",
            ["Newest first", "Oldest first", "Name A–Z"],
            label_visibility="collapsed",
        )

    if query.strip():
        query_embedding = None
        if ai.is_configured:
            try:
                with st.spinner("Searching by meaning…"):
                    query_embedding = ai.embed_query(query)
            except Exception:
                logger.exception("Query embedding failed")
                st.warning("Semantic search is temporarily unavailable. Showing keyword matches instead.")
        assets = store.search_assets(query, query_embedding)
        mode = "semantic + keyword" if query_embedding else "keyword"
        st.markdown(
            f'<div class="results-label">{len(assets)} result{"s" if len(assets) != 1 else ""} for “{query}” · {mode}</div>',
            unsafe_allow_html=True,
        )
    if sort == "Oldest first":
        assets = sorted(assets, key=lambda item: item["created_at"])
    elif sort == "Name A–Z":
        assets = sorted(assets, key=lambda item: item["title"].lower())

    if not assets:
        if query:
            empty_state("No visual matches yet", "Try a broader description, a color, a setting, or an object.")
        else:
            empty_state("Your ideas need a canvas", "Upload your first image to unlock AI captions, semantic search, and one-click edits.")
            upload_panel()
        return

    columns = st.columns(3)
    for index, asset in enumerate(assets):
        with columns[index % 3]:
            if render_asset_card(asset, store.asset_image_path(asset), key=f"asset_{asset['id']}"):
                go_to_asset(asset["id"])
                st.rerun()


def run_edit(asset: dict, prompt: str, label: str) -> None:
    if not ai.is_configured:
        st.error("Add your Gemini API key before running an AI edit.")
        return

    status = st.status("Creating your new version…", expanded=True)
    try:
        source_path = store.current_image_path(asset["id"])
        status.write("Reading the composition and preserving the parts you didn’t ask to change.")
        edited_image, note = ai.edit_image(Image.open(source_path), prompt)
        status.write("Saving the edit and refreshing its searchable description.")
        analysis = ai.analyze_image(edited_image, asset["title"])

        embedding = None
        try:
            embedding = ai.embed_document(analysis.search_document)
        except Exception:
            logger.exception("Edited-version embedding generation failed")
            status.write("The image is saved; its search vector can be rebuilt later.")

        store.add_version(
            asset_id=asset["id"],
            image=edited_image,
            edit_prompt=prompt,
            operation=label,
            caption=analysis.caption,
            tags=analysis.tags,
            dominant_colors=analysis.dominant_colors,
            embedding=embedding,
            model_note=note,
        )
    except Exception:
        logger.exception("Image editing failed for asset %s", asset["id"])
        status.update(label="Edit could not be completed", state="error", expanded=False)
        st.error("Gemini could not complete this edit. Try a shorter, more specific instruction.")
        return

    status.update(label="New version ready", state="complete", expanded=False)
    st.toast("Edit saved to version history", icon="✦")
    st.rerun()

def studio_page() -> None:
    asset_id = st.session_state.selected_asset_id
    asset = store.get_asset(asset_id) if asset_id else None
    if not asset:
        st.session_state.page = "Library"
        st.rerun()
        return

    head_left, head_right = st.columns([5, 1], vertical_alignment="center")
    with head_left:
        if st.button("←  Back to library", type="tertiary"):
            st.session_state.page = "Library"
            st.rerun()
        st.markdown('<div class="eyebrow">AI EDITING STUDIO</div>', unsafe_allow_html=True)
        st.title(asset["title"])
        st.caption(f"Version {asset['current_version_number']:02d} · Updated {asset['updated_at_human']}")
    with head_right:
        with open(store.current_image_path(asset_id), "rb") as current_file:
            st.download_button("↓  Export image", data=current_file.read(),
                file_name=f"{Path(asset['original_filename']).stem}-v{asset['current_version_number']:02d}.png",
                mime="image/png", use_container_width=True)

    canvas, controls = st.columns([1.65, 1], gap="large")
    with canvas:
        st.markdown('<div class="canvas-label">CURRENT CANVAS</div>', unsafe_allow_html=True)
        st.image(str(store.current_image_path(asset_id)), use_container_width=True)
        with st.expander("Image intelligence", expanded=True):
            st.write(asset["caption"])
            tags_html = "".join(f"<span class='tag'>#{tag}</span>" for tag in asset["tags"][:8])
            st.markdown(tags_html, unsafe_allow_html=True)

    with controls:
        st.markdown("### What should change?")
        st.caption("Describe the result. Lumina keeps the rest of the image intact.")
        custom_prompt = st.text_area("Edit instruction",
            placeholder="Example: Replace the background with a quiet Japanese garden at golden hour…",
            height=120, label_visibility="collapsed")
        if st.button("✦  Generate edit", type="primary", use_container_width=True, disabled=not custom_prompt.strip()):
            run_edit(asset, custom_prompt.strip(), "Custom edit")
        st.markdown("#### Quick actions")
        preset_items = list(EDIT_PRESETS.items())
        for row_start in range(0, len(preset_items), 2):
            cols = st.columns(2)
            for col, (label, preset) in zip(cols, preset_items[row_start:row_start + 2]):
                with col:
                    if st.button(f"{preset['icon']}  {label}", key=f"preset_{label}",
                                 use_container_width=True, help=preset["description"]):
                        run_edit(asset, preset["prompt"], label)
        if not ai.is_configured:
            st.warning("AI edits are paused until `GEMINI_API_KEY` is added.")

    st.markdown('<div class="section-gap"></div>', unsafe_allow_html=True)
    st.markdown("### Version history")
    versions = store.list_versions(asset_id)
    version_cols = st.columns(min(4, max(1, len(versions))))
    for index, version in enumerate(versions):
        with version_cols[index % len(version_cols)]:
            with st.container(border=True):
                st.image(str(store.resolve_path(version["file_path"])), use_container_width=True)
                st.markdown(f"**v{version['version_number']:02d} · {version['operation']}**")
                st.caption(version["created_at_human"])
                if version["id"] == asset["current_version_id"]:
                    st.markdown('<span class="current-pill">CURRENT</span>', unsafe_allow_html=True)
                elif st.button("Restore this version", key=f"restore_{version['id']}", use_container_width=True):
                    store.restore_version(asset_id, version["id"])
                    st.toast(f"Version {version['version_number']:02d} restored")
                    st.rerun()


sidebar()
if st.session_state.page == "Studio":
    studio_page()
else:
    library_page()




