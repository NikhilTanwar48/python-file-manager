from datetime import datetime
from pathlib import Path
import sys
import streamlit as st

BASE_DIR = Path(__file__).resolve().parent / "managed_files"
BASE_DIR.mkdir(parents=True, exist_ok=True)


def safe_path(filename: str) -> Path | None:
    """Resolve a single file inside BASE_DIR and block path traversal."""
    cleaned = filename.strip()
    if not cleaned or "/" in cleaned or "\\" in cleaned or cleaned in {".", ".."}:
        return None
    candidate = (BASE_DIR / cleaned).resolve()
    if candidate.parent != BASE_DIR.resolve():
        return None
    return candidate


def list_files() -> list[Path]:
    return sorted(
        [p for p in BASE_DIR.iterdir() if p.is_file()],
        key=lambda p: p.name.lower(),
    )


def format_size(num_bytes: int) -> str:
    if num_bytes < 1024:
        return f"{num_bytes} B"
    if num_bytes < 1024 * 1024:
        return f"{num_bytes / 1024:.1f} KB"
    return f"{num_bytes / (1024 * 1024):.2f} MB"


def file_icon(path: Path) -> str:
    return {
        ".md": "📝",
        ".py": "🐍",
        ".json": "{}",
        ".txt": "📄",
        ".csv": "📊",
    }.get(path.suffix.lower(), "📃")


def log_event(level: str, msg: str) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    st.session_state.ops_count += 1
    st.session_state.audit_lines.append((ts, level, msg))
    st.session_state.audit_lines = st.session_state.audit_lines[-25:]


st.set_page_config(
    page_title="FileVault Studio — Python CRUD File Manager",
    page_icon="🗂️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

if "selected_file" not in st.session_state:
    st.session_state.selected_file = None
if "action_mode" not in st.session_state:
    st.session_state.action_mode = "Preview / Read"
if "ops_count" not in st.session_state:
    st.session_state.ops_count = 0
if "audit_lines" not in st.session_state:
    st.session_state.audit_lines = [
        (
            datetime.now().strftime("%H:%M:%S"),
            "SYSTEM",
            f"Sandboxed environment ready at ./{BASE_DIR.name}/",
        )
    ]

st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap');

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        code, pre, textarea, input[type="text"] {
            font-family: 'JetBrains Mono', monospace !important;
        }

        .stApp {
            background: #0B101B;
            color: #E2E8F0;
        }

        .block-container {
            padding-top: 1.2rem !important;
            padding-bottom: 2rem !important;
            max-width: 1320px !important;
        }

        .top-bar {
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 0.75rem;
            background: #111827;
            border: 1px solid #1E293B;
            border-radius: 14px;
            padding: 0.9rem 1.2rem;
            margin-bottom: 1rem;
        }

        .brand-wrap {
            display: flex;
            align-items: center;
            gap: 0.75rem;
        }

        .brand-badge {
            width: 38px;
            height: 38px;
            border-radius: 10px;
            background: rgba(59, 130, 246, 0.16);
            border: 1px solid rgba(96, 165, 250, 0.35);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.15rem;
        }

        .brand-title {
            font-size: 1.1rem;
            font-weight: 700;
            color: #F8FAFC;
            line-height: 1.2;
        }

        .brand-sub {
            font-size: 0.78rem;
            color: #94A3B8;
        }

        .sandbox-pill {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.76rem;
            color: #34D399;
            background: rgba(16, 185, 129, 0.1);
            border: 1px solid rgba(52, 211, 153, 0.28);
            padding: 0.28rem 0.7rem;
            border-radius: 999px;
        }

        .meta-pill {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.74rem;
            color: #CBD5E1;
            background: #1E293B;
            border: 1px solid #334155;
            padding: 0.26rem 0.65rem;
            border-radius: 999px;
        }

        .kpi-card {
            background: #111827;
            border: 1px solid #1E293B;
            border-radius: 14px;
            padding: 1rem 1.1rem;
        }

        .kpi-label {
            font-size: 0.78rem;
            color: #94A3B8;
            margin-bottom: 0.3rem;
        }

        .kpi-value {
            font-size: 1.45rem;
            font-weight: 700;
            color: #F8FAFC;
            line-height: 1.15;
        }

        .kpi-sub {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.72rem;
            color: #64748B;
            margin-top: 0.25rem;
        }

        .panel {
            background: #111827;
            border: 1px solid #1E293B;
            border-radius: 14px;
            padding: 1rem 1.15rem;
            margin-bottom: 1rem;
        }

        .file-header-line {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.8rem;
            color: #94A3B8;
            margin-bottom: 0.75rem;
        }

        .audit-box {
            background: #090D16;
            border: 1px solid #1E293B;
            border-radius: 12px;
            padding: 0.85rem 1rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.78rem;
            line-height: 1.55;
            max-height: 180px;
            overflow-y: auto;
        }

        .audit-row {
            margin: 0;
            white-space: pre-wrap;
        }

        .tag-create { color: #34D399; font-weight: 600; }
        .tag-read { color: #60A5FA; font-weight: 600; }
        .tag-update { color: #FBBF24; font-weight: 600; }
        .tag-delete { color: #F87171; font-weight: 600; }
        .tag-system { color: #94A3B8; font-weight: 600; }

        button[data-testid="stBaseButton-primary"] {
            background: linear-gradient(135deg, #4F46E5 0%, #2563EB 100%) !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
        }

        button[data-testid="stBaseButton-secondary"] {
            background: #0F172A !important;
            color: #CBD5E1 !important;
            border: 1px solid #1E293B !important;
            border-radius: 8px !important;
            text-align: left !important;
            justify-content: flex-start !important;
        }

        button[data-testid="stBaseButton-secondary"]:hover {
            border-color: #3B82F6 !important;
            color: #F8FAFC !important;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

files = list_files()
filenames = [f.name for f in files]
if st.session_state.selected_file not in filenames:
    st.session_state.selected_file = filenames[0] if filenames else None

py_ver = f"{sys.version_info.major}.{sys.version_info.minor}"

# Top Header Bar
st.markdown(
    f"""
    <div class="top-bar">
        <div class="brand-wrap">
            <div class="brand-badge">📁</div>
            <div>
                <div class="brand-title">FileVault Studio</div>
                <div class="brand-sub">Python pathlib &amp; OS CRUD Workspace</div>
            </div>
            <span class="sandbox-pill">● Safe Sandbox: ./{BASE_DIR.name}/</span>
        </div>
        <div style="display:flex;flex-wrap:wrap;gap:0.45rem;align-items:center;">
            <span class="meta-pill">Python {py_ver}</span>
            <span class="meta-pill">Streamlit</span>
            <span class="meta-pill">localhost:8501</span>
        </div>
    </div>
    """,
    unsafe_allow_html=True,
)

# 4 Metric Cards
total_bytes = sum(f.stat().st_size for f in files)
quota_pct = min((total_bytes / (10 * 1024 * 1024)) * 100, 100.0) if files else 0.0
last_mod_str = (
    datetime.fromtimestamp(max(f.stat().st_mtime for f in files)).strftime("%b %d, %H:%M")
    if files
    else "No files yet"
)
last_file_str = (
    max(files, key=lambda p: p.stat().st_mtime).name if files else "—"
)

k1, k2, k3, k4 = st.columns(4, gap="medium")
with k1:
    st.markdown(
        f"""<div class="kpi-card">
            <div class="kpi-label">Managed Files</div>
            <div class="kpi-value">{len(files)} files</div>
            <div class="kpi-sub">./{BASE_DIR.name}/</div>
        </div>""",
        unsafe_allow_html=True,
    )
with k2:
    st.markdown(
        f"""<div class="kpi-card">
            <div class="kpi-label">Total Storage</div>
            <div class="kpi-value">{format_size(total_bytes)}</div>
            <div class="kpi-sub">{quota_pct:.2f}% of 10 MB view</div>
        </div>""",
        unsafe_allow_html=True,
    )
with k3:
    st.markdown(
        f"""<div class="kpi-card">
            <div class="kpi-label">CRUD Operations</div>
            <div class="kpi-value">{st.session_state.ops_count} Actions</div>
            <div class="kpi-sub">this session</div>
        </div>""",
        unsafe_allow_html=True,
    )
with k4:
    st.markdown(
        f"""<div class="kpi-card">
            <div class="kpi-label">Last Modified</div>
            <div class="kpi-value">{last_mod_str}</div>
            <div class="kpi-sub">{last_file_str}</div>
        </div>""",
        unsafe_allow_html=True,
    )

st.write("")

# Main Split: Left Explorer (1) + Right Editor & Audit Terminal (2.35)
left_col, right_col = st.columns([1.05, 2.35], gap="large")

with left_col:
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    if st.button("+ Create New File", type="primary", use_container_width=True):
        st.session_state.action_mode = "Create"
        st.rerun()

    st.write("")
    search_q = st.text_input("Filter files", placeholder="Filter files by name...", label_visibility="collapsed")
    visible = (
        [f for f in files if search_q.strip().lower() in f.name.lower()]
        if search_q.strip()
        else files
    )

    if visible:
        for f in visible:
            is_sel = f.name == st.session_state.selected_file and st.session_state.action_mode != "Create"
            btn_label = f"{file_icon(f)}  {f.name}    {format_size(f.stat().st_size)}"
            if st.button(
                btn_label,
                key=f"nav_{f.name}",
                use_container_width=True,
                type="primary" if is_sel else "secondary",
            ):
                st.session_state.selected_file = f.name
                st.session_state.action_mode = "Preview / Read"
                log_event("READ", f"Selected '{f.name}' ({format_size(f.stat().st_size)})")
                st.rerun()
    else:
        st.caption("No files found.")

    st.markdown("---")
    st.caption("+ Add New File")
    with st.form("sidebar_quick_create", clear_on_submit=True):
        q_name = st.text_input("quick_name", placeholder="file_name.txt", label_visibility="collapsed")
        if st.form_submit_button("Create File", type="primary", use_container_width=True):
            t = safe_path(q_name)
            if not t:
                st.error("Invalid filename.")
            elif t.exists():
                st.warning("Already exists.")
            else:
                t.write_text("", encoding="utf-8")
                st.session_state.selected_file = t.name
                st.session_state.action_mode = "Preview / Read"
                log_event("CREATE", f"File '{t.name}' created (0 B)")
                st.rerun()
    st.markdown("</div>", unsafe_allow_html=True)

with right_col:
    st.markdown('<div class="panel">', unsafe_allow_html=True)

    target = safe_path(st.session_state.selected_file) if st.session_state.selected_file else None
    if target and target.exists():
        f_stat = target.stat()
        f_type = target.suffix.lstrip(".").upper() or "FILE"
        f_mod = datetime.fromtimestamp(f_stat.st_mtime).strftime("%b %d, %H:%M")
        st.markdown(
            f'<div class="file-header-line">📄 <b>{target.name}</b> · {f_type} · {format_size(f_stat.st_size)} · Last modified: {f_mod}</div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="file-header-line">📄 <b>No file selected</b> · Create a file to begin</div>',
            unsafe_allow_html=True,
        )

    modes = ["Preview / Read", "Overwrite", "Append", "Rename", "Delete", "CLI Terminal Code"]
    mode_cols = st.columns(len(modes))
    for idx, m in enumerate(modes):
        with mode_cols[idx]:
            if st.button(
                m,
                key=f"mode_{m}",
                use_container_width=True,
                type="primary" if st.session_state.action_mode == m else "secondary",
            ):
                st.session_state.action_mode = m
                st.rerun()

    st.markdown("---")
    current_mode = st.session_state.action_mode

    if current_mode == "Create":
        with st.form("full_create_form", clear_on_submit=True):
            new_fname = st.text_input("File name", placeholder="project_notes.md")
            new_body = st.text_area("Content", height=200, placeholder="Write file content...")
            if st.form_submit_button("Create File", type="primary"):
                t = safe_path(new_fname)
                if not t:
                    st.error("Enter a valid single file name (no `/` or `..`).")
                elif t.exists():
                    st.warning(f"'{t.name}' already exists.")
                else:
                    t.write_text(new_body, encoding="utf-8")
                    st.session_state.selected_file = t.name
                    st.session_state.action_mode = "Preview / Read"
                    log_event("CREATE", f"File '{t.name}' written ({format_size(t.stat().st_size)})")
                    st.rerun()

    elif current_mode == "CLI Terminal Code":
        cli_file = Path(__file__).resolve().parent / "main.py"
        if cli_file.exists():
            st.code(cli_file.read_text(encoding="utf-8"), language="python", line_numbers=True)
        else:
            st.info("Place `main.py` next to `app.py` to view the original CLI code.")

    elif not target or not target.exists():
        st.info("Select an existing file on the left or click **+ Create New File**.")

    else:
        try:
            content = target.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            content = ""
            st.warning("Binary or non-UTF-8 file.")

        if current_mode == "Preview / Read":
            lang_map = {".md": "markdown", ".json": "json", ".py": "python", ".csv": "csv"}
            st.code(content if content else "(empty file)", language=lang_map.get(target.suffix.lower()), line_numbers=True)

            b_dl, b_ow, b_rf, b_del = st.columns(4)
            with b_dl:
                st.download_button(
                    "⬇️ Download File",
                    data=content.encode("utf-8"),
                    file_name=target.name,
                    mime="text/plain",
                    use_container_width=True,
                )
            with b_ow:
                if st.button("✏️ Edit / Overwrite", use_container_width=True):
                    st.session_state.action_mode = "Overwrite"
                    st.rerun()
            with b_rf:
                if st.button("🔄 Refresh", use_container_width=True):
                    log_event("READ", f"Refreshed preview of '{target.name}'")
                    st.rerun()
            with b_del:
                if st.button("🗑️ Delete File", use_container_width=True):
                    st.session_state.action_mode = "Delete"
                    st.rerun()

        elif current_mode == "Overwrite":
            with st.form("overwrite_form"):
                updated_text = st.text_area("Replace file content", value=content, height=220)
                if st.form_submit_button("Save Changes", type="primary"):
                    target.write_text(updated_text, encoding="utf-8")
                    log_event("UPDATE", f"Overwrote '{target.name}' ({format_size(target.stat().st_size)})")
                    st.session_state.action_mode = "Preview / Read"
                    st.rerun()

        elif current_mode == "Append":
            with st.form("append_form", clear_on_submit=True):
                add_nl = st.checkbox("Start on a new line", value=True)
                extra = st.text_area("Text to append", height=160)
                if st.form_submit_button("Append Content", type="primary"):
                    with target.open("a", encoding="utf-8") as fs:
                        fs.write(f"\n{extra}" if add_nl else extra)
                    log_event("UPDATE", f"Appended text to '{target.name}'")
                    st.session_state.action_mode = "Preview / Read"
                    st.rerun()

        elif current_mode == "Rename":
            with st.form("rename_form"):
                new_name = st.text_input("New filename", value=target.name)
                if st.form_submit_button("Rename File", type="primary"):
                    dest = safe_path(new_name)
                    if not dest:
                        st.error("Enter a valid filename without path separators.")
                    elif dest.exists():
                        st.warning(f"'{dest.name}' already exists.")
                    else:
                        old_n = target.name
                        target.rename(dest)
                        st.session_state.selected_file = dest.name
                        st.session_state.action_mode = "Preview / Read"
                        log_event("UPDATE", f"Renamed '{old_n}' -> '{dest.name}'")
                        st.rerun()

        elif current_mode == "Delete":
            st.warning(f"Permanently delete `{target.name}` from `./{BASE_DIR.name}/`?")
            c_del, c_can = st.columns([1, 1])
            with c_del:
                if st.button("Confirm Delete", type="primary", use_container_width=True):
                    removed = target.name
                    target.unlink()
                    st.session_state.selected_file = None
                    st.session_state.action_mode = "Preview / Read"
                    log_event("DELETE", f"Removed '{removed}'")
                    st.rerun()
            with c_can:
                if st.button("Cancel", use_container_width=True):
                    st.session_state.action_mode = "Preview / Read"
                    st.rerun()

    st.markdown("</div>", unsafe_allow_html=True)

    # Bottom Live Audit Terminal
    st.markdown('<div class="panel">', unsafe_allow_html=True)
    st.markdown("**>_ LIVE AUDIT TERMINAL (STDOUT)**")
    rows_html = []
    for ts, lvl, text in st.session_state.audit_lines:
        cls = {
            "CREATE": "tag-create",
            "READ": "tag-read",
            "UPDATE": "tag-update",
            "DELETE": "tag-delete",
        }.get(lvl, "tag-system")
        rows_html.append(f'<p class="audit-row">[{ts}] <span class="{cls}">{lvl}:</span> {text}</p>')
    st.markdown(f'<div class="audit-box">{"".join(rows_html)}</div>', unsafe_allow_html=True)
    st.markdown("</div>", unsafe_allow_html=True)