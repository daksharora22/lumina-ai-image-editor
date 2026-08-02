from pathlib import Path
import streamlit as st


def apply_theme() -> None:
    css_path = Path(__file__).with_name("theme.css")
    st.markdown(f"<style>{css_path.read_text(encoding='utf-8')}</style>", unsafe_allow_html=True)


def render_stat(label: str, value, note: str) -> None:
    st.markdown(f'''<div class="stat-card"><span>{label}</span><strong>{value}</strong><small>{note}</small></div>''', unsafe_allow_html=True)


def empty_state(title: str, description: str) -> None:
    st.markdown(f'''<div class="empty-state"><div class="empty-orbit"><span>✦</span></div><h3>{title}</h3><p>{description}</p></div>''', unsafe_allow_html=True)


def render_asset_card(asset: dict, image_path: Path, key: str) -> bool:
    with st.container(border=True):
        st.image(str(image_path), use_container_width=True)
        st.markdown(f"#### {asset['title']}")
        st.caption(asset["caption"][:145] + ("…" if len(asset["caption"]) > 145 else ""))
        left, right = st.columns([1, 1], vertical_alignment="center")
        with left:
            st.markdown(f'<span class="version-pill">v{asset["current_version_number"]:02d}</span>', unsafe_allow_html=True)
        with right:
            return st.button("Open studio  →", key=key, use_container_width=True)
    return False
