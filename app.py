from datetime import datetime
from pathlib import Path
import html
import shlex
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


def log_event(level: str, msg: str, count_op: bool = True) -> None:
    ts = datetime.now().strftime("%H:%M:%S")
    if count_op:
        st.session_state.ops_count += 1
    st.session_state.audit_lines.append((ts, level, msg))
    st.session_state.audit_lines = st.session_state.audit_lines[-30:]


def execute_shell_command(raw_cmd: str) -> None:
    """Parse and run manual CRUD commands typed into the audit terminal."""
    cmd_line = raw_cmd.strip()
    if not cmd_line:
        return

    log_event("CMD", f"❯ {cmd_line}", count_op=False)
    try:
        tokens = shlex.split(cmd_line)
    except ValueError as err:
        log_event("ERROR", f"Syntax error: {err}", count_op=False)
        return

    op = tokens[0].lower()

    if op == "help":
        log_event(
            "SYSTEM",
            "Commands: ls | create <file> [text] | read <file> | write <file> <text> | append <file> <text> | rename <old> <new> | delete <file> | clear",
            count_op=False,
        )
    elif op == "clear":
        st.session_state.audit_lines = [
            (datetime.now().strftime("%H:%M:%S"), "SYSTEM", "Terminal cleared.")
        ]
    elif op == "ls":
        current = list_files()
        if not current:
            log_event("READ", "Directory ./managed_files/ is empty.", count_op=False)
        else:
            summary = ", ".join(f"{f.name} ({format_size(f.stat().st_size)})" for f in current)
            log_event("READ", f"Files [{len(current)}]: {summary}")
    elif op == "create":
        if len(tokens) < 2:
            log_event("ERROR", "Usage: create <filename> [optional content]", count_op=False)
            return
        target = safe_path(tokens[1])
        body = " ".join(tokens[2:]) if len(tokens) > 2 else ""
        if not target:
            log_event("ERROR", "Invalid filename (no '/' or '..' allowed).", count_op=False)
        elif target.exists():
            log_event("ERROR", f"'{target.name}' already exists.", count_op=False)
        else:
            target.write_text(body, encoding="utf-8")
            st.session_state.selected_file = target.name
            st.session_state.action_mode = "Preview"
            log_event("CREATE", f"Created '{target.name}' ({format_size(target.stat().st_size)})")
    elif op == "read":
        if len(tokens) < 2:
            log_event("ERROR", "Usage: read <filename>", count_op=False)
            return
        target = safe_path(tokens[1])
        if not target or not target.exists():
            log_event("ERROR", f"File '{tokens[1]}' not found.", count_op=False)
        else:
            st.session_state.selected_file = target.name
            st.session_state.action_mode = "Preview"
            log_event("READ", f"Opened '{target.name}' ({format_size(target.stat().st_size)})")
    elif op == "write":
        if len(tokens) < 3:
            log_event("ERROR", "Usage: write <filename> <new content>", count_op=False)
            return
        target = safe_path(tokens[1])
        if not target or not target.exists():
            log_event("ERROR", f"File '{tokens[1]}' not found.", count_op=False)
        else:
            target.write_text(" ".join(tokens[2:]), encoding="utf-8")
            st.session_state.selected_file = target.name
            st.session_state.action_mode = "Preview"
            log_event("UPDATE", f"Overwrote '{target.name}' ({format_size(target.stat().st_size)})")
    elif op == "append":
        if len(tokens) < 3:
            log_event("ERROR", "Usage: append <filename> <text>", count_op=False)
            return
        target = safe_path(tokens[1])
        if not target or not target.exists():
            log_event("ERROR", f"File '{tokens[1]}' not found.", count_op=False)
        else:
            existing = target.read_text(encoding="utf-8")
            prefix = "\n" if existing and not existing.endswith("\n") else ""
            with target.open("a", encoding="utf-8") as fs:
                fs.write(f"{prefix}{' '.join(tokens[2:])}")
            st.session_state.selected_file = target.name
            st.session_state.action_mode = "Preview"
            log_event("UPDATE", f"Appended to '{target.name}'")
    elif op == "rename":
        if len(tokens) != 3:
            log_event("ERROR", "Usage: rename <old_filename> <new_filename>", count_op=False)
            return
        src = safe_path(tokens[1])
        dst = safe_path(tokens[2])
        if not src or not src.exists():
            log_event("ERROR", f"Source '{tokens[1]}' not found.", count_op=False)
        elif not dst:
            log_event("ERROR", "Invalid destination filename.", count_op=False)
        elif dst.exists():
            log_event("ERROR", f"Destination '{dst.name}' already exists.", count_op=False)
        else:
            old_n = src.name
            src.rename(dst)
            st.session_state.selected_file = dst.name
            st.session_state.action_mode = "Preview"
            log_event("UPDATE", f"Renamed '{old_n}' -> '{dst.name}'")
    elif op == "delete":
        if len(tokens) < 2:
            log_event("ERROR", "Usage: delete <filename>", count_op=False)
            return
        target = safe_path(tokens[1])
        if not target or not target.exists():
            log_event("ERROR", f"File '{tokens[1]}' not found.", count_op=False)
        else:
            removed = target.name
            target.unlink()
            if st.session_state.selected_file == removed:
                st.session_state.selected_file = None
            st.session_state.action_mode = "Preview"
            log_event("DELETE", f"Removed '{removed}'")
    else:
        log_event("ERROR", f"Unknown command '{op}'. Type 'help' for available commands.", count_op=False)


st.set_page_config(
    page_title="FileVault Studio — Python CRUD File Manager",
    page_icon="🗂️",
    layout="wide",
    initial_sidebar_state="collapsed",
)

if "selected_file" not in st.session_state:
    st.session_state.selected_file = None
if "action_mode" not in st.session_state:
    st.session_state.action_mode = "Preview"
if "ops_count" not in st.session_state:
    st.session_state.ops_count = 0
if "audit_lines" not in st.session_state:
    st.session_state.audit_lines = [
        (
            datetime.now().strftime("%H:%M:%S"),
            "SYSTEM",
            f"Sandboxed environment ready at ./{BASE_DIR.name}/ — type 'help' below for CLI commands.",
        )
    ]

st.markdown(
    """
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&family=JetBrains+Mono:wght@400;600&display=swap');

        #MainMenu, header[data-testid="stHeader"], footer {
            visibility: hidden;
            height: 0;
        }

        html, body, [class*="css"] {
            font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
        }
        code, pre, textarea, input[type="text"] {
            font-family: 'JetBrains Mono', monospace !important;
        }

        .stApp {
            background: #070A11;
            color: #E2E8F0;
        }

        .block-container {
            padding-top: 1.1rem !important;
            padding-bottom: 1.8rem !important;
            max-width: 1360px !important;
        }

        .top-bar {
            display: flex;
            flex-wrap: wrap;
            align-items: center;
            justify-content: space-between;
            gap: 0.9rem;
            background: #0D121D;
            border: 1px solid #1A2234;
            border-radius: 14px;
            padding: 0.85rem 1.2rem;
            margin-bottom: 0.95rem;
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
            background: linear-gradient(135deg, rgba(79, 70, 229, 0.28), rgba(59, 130, 246, 0.22));
            border: 1px solid rgba(96, 165, 250, 0.38);
            display: flex;
            align-items: center;
            justify-content: center;
            font-size: 1.15rem;
        }
        .brand-title {
            font-size: 1.08rem;
            font-weight: 700;
            color: #F8FAFC;
            line-height: 1.2;
        }
        .brand-sub {
            font-size: 0.76rem;
            color: #94A3B8;
        }
        .sandbox-pill {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.74rem;
            color: #34D399;
            background: rgba(16, 185, 129, 0.09);
            border: 1px solid rgba(52, 211, 153, 0.26);
            padding: 0.26rem 0.7rem;
            border-radius: 999px;
        }

        .kpi-card {
            background: #0D121D;
            border: 1px solid #1A2234;
            border-radius: 13px;
            padding: 0.9rem 1.1rem;
            transition: border-color 0.15s ease, transform 0.15s ease;
        }
        .kpi-card:hover {
            border-color: #2B3954;
            transform: translateY(-1px);
        }
        .kpi-label {
            font-size: 0.76rem;
            color: #94A3B8;
            margin-bottom: 0.28rem;
        }
        .kpi-value {
            font-size: 1.38rem;
            font-weight: 700;
            color: #F8FAFC;
            line-height: 1.15;
        }
        .kpi-sub {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.71rem;
            color: #64748B;
            margin-top: 0.25rem;
        }

        div[data-testid="stVerticalBlockBorderWrapper"] {
            background: #0D121D;
            border: 1px solid #1A2234 !important;
            border-radius: 14px !important;
            padding: 1rem 1.1rem !important;
        }

        div[data-testid="column"]:nth-of-type(2) > div > div > div[data-testid="stVerticalBlockBorderWrapper"]:first-of-type {
            background: #131A29 !important;
            border: 1px solid rgba(255, 255, 255, 0.08) !important;
            box-shadow: 0 12px 32px rgba(0, 0, 0, 0.45);
        }

        .section-heading {
            font-size: 0.92rem;
            font-weight: 600;
            color: #F8FAFC;
            margin-bottom: 0.65rem;
            letter-spacing: -0.01em;
        }
        .terminal-heading {
            font-size: 0.92rem;
            font-weight: 600;
            color: #F8FAFC;
            margin-bottom: 0;
            padding-top: 0.28rem;
            letter-spacing: -0.01em;
        }
        .file-header-line {
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.8rem;
            color: #94A3B8;
            padding-top: 0.28rem;
        }
        .panel-divider {
            border: 0;
            border-top: 1px solid #1E293B;
            margin: 0.75rem 0 0.95rem 0;
        }

        .empty-state {
            text-align: center;
            padding: 2.2rem 1rem;
            background: rgba(7, 10, 17, 0.45);
            border: 1px dashed #232F46;
            border-radius: 12px;
            margin: 0.5rem 0;
        }
        .empty-state-icon {
            font-size: 1.6rem;
            margin-bottom: 0.4rem;
        }
        .empty-state-title {
            font-size: 0.9rem;
            font-weight: 600;
            color: #E2E8F0;
        }
        .empty-state-sub {
            font-size: 0.78rem;
            color: #64748B;
            margin-top: 0.2rem;
        }

        button[data-testid="stBaseButton-primary"] {
            background: linear-gradient(135deg, #4F46E5 0%, #2563EB 100%) !important;
            color: #FFFFFF !important;
            border: none !important;
            border-radius: 8px !important;
            font-weight: 600 !important;
            box-shadow: 0 2px 10px rgba(59, 130, 246, 0.28) !important;
            transition: all 0.15s ease !important;
        }
        button[data-testid="stBaseButton-secondary"] {
            background: rgba(15, 23, 42, 0.65) !important;
            color: #CBD5E1 !important;
            border: 1px solid #1E293B !important;
            border-radius: 8px !important;
            transition: all 0.15s ease !important;
        }
        button[data-testid="stBaseButton-secondary"]:hover {
            border-color: #3B82F6 !important;
            background: rgba(30, 41, 59, 0.75) !important;
            color: #F8FAFC !important;
        }

        div[data-testid="column"]:nth-of-type(1) button[data-testid="stBaseButton-secondary"],
        div[data-testid="column"]:nth-of-type(1) button[data-testid="stBaseButton-primary"] {
            justify-content: flex-start !important;
            text-align: left !important;
        }
        div[data-testid="column"]:nth-of-type(1) button[data-testid="stBaseButton-primary"]:not(:first-of-type) {
            background: rgba(59, 130, 246, 0.16) !important;
            border: 1px solid rgba(96, 165, 250, 0.35) !important;
            border-left: 3px solid #3B82F6 !important;
            color: #F8FAFC !important;
            box-shadow: none !important;
        }

        .audit-box {
            background: #070A11;
            border: 1px solid #1A2234;
            border-radius: 10px;
            padding: 0.75rem 0.95rem;
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.77rem;
            line-height: 1.6;
            max-height: 175px;
            overflow-y: auto;
            margin-top: 0.55rem;
            margin-bottom: 0.55rem;
        }
        .audit-row {
            margin: 0;
            white-space: pre-wrap;
        }
        .tag-create { color: #34D399; font-weight: 600; }
        .tag-read { color: #60A5FA; font-weight: 600; }
        .tag-update { color: #FBBF24; font-weight: 600; }
        .tag-delete { color: #F87171; font-weight: 600; }
        .tag-cmd { color: #22D3EE; font-weight: 600; }
        .tag-error { color: #FB7185; font-weight: 600; }
        .tag-system { color: #94A3B8; font-weight: 600; }

        ::-webkit-scrollbar {
            width: 6px;
            height: 6px;
        }
        ::-webkit-scrollbar-track {
            background: transparent;
        }
        ::-webkit-scrollbar-thumb {
            background: #1E293B;
            border-radius: 999px;
        }
        ::-webkit-scrollbar-thumb:hover {
            background: #334155;
        }
    </style>
    """,
    unsafe_allow_html=True,
)

files = list_files()
filenames = [f.name for f in files]
if st.session_state.selected_file not in filenames:
    st.session_state.selected_file = filenames[0] if filenames else None

st.markdown(
    f"""
    <div class="top-bar">
        <div class="brand-wrap">
            <div class="brand-badge">📁</div>
            <div>
                <div class="brand-title">FileVault Studio</div>
                <div class="brand-sub">Python pathlib &amp; OS CRUD Workspace</div>
            </div>
        </div>
        <div class="sandbox-pill">● Safe Sandbox: ./{html.escape(BASE_DIR.name)}/</div>
    </div>
    """,
    unsafe_allow_html=True,
)

total_bytes = sum(f.stat().st_size for f in files)
quota_pct = min((total_bytes / (10 * 1024 * 1024)) * 100, 100.0) if files else 0.0
last_mod_str = (
    datetime.fromtimestamp(max(f.stat().st_mtime for f in files)).strftime("%b %d, %H:%M")
    if files
    else "No files yet"
)
last_file_str = html.escape(max(files, key=lambda p: p.stat().st_mtime).name) if files else "—"

k1, k2, k3, k4 = st.columns(4, gap="medium")
with k1:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">Managed Files</div>
            <div class="kpi-value">{len(files)} files</div>
            <div class="kpi-sub">./{html.escape(BASE_DIR.name)}/</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k2:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">Total Storage</div>
            <div class="kpi-value">{format_size(total_bytes)}</div>
            <div class="kpi-sub">{quota_pct:.2f}% of 10 MB limit</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k3:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">CRUD Operations</div>
            <div class="kpi-value">{st.session_state.ops_count} Actions</div>
            <div class="kpi-sub">this session</div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with k4:
    st.markdown(
        f"""
        <div class="kpi-card">
            <div class="kpi-label">Last Modified</div>
            <div class="kpi-value">{last_mod_str}</div>
            <div class="kpi-sub">{last_file_str}</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

st.write("")

left_col, right_col = st.columns([1.05, 2.35], gap="large")

with left_col:
    with st.container(border=True):
        st.markdown('<div class="section-heading">File Explorer</div>', unsafe_allow_html=True)
        if st.button("+ Create New File", type="primary", use_container_width=True):
            st.session_state.action_mode = "Create"
            st.rerun()

        search_q = st.text_input(
            "Filter files",
            placeholder="🔍 Filter files...",
            label_visibility="collapsed",
        )
        visible = (
            [f for f in files if search_q.strip().lower() in f.name.lower()]
            if search_q.strip()
            else files
        )

        if visible:
            for f in visible:
                is_sel = f.name == st.session_state.selected_file and st.session_state.action_mode != "Create"
                btn_label = f"{file_icon(f)}  {f.name}  ·  {format_size(f.stat().st_size)}"
                if st.button(
                    btn_label,
                    key=f"nav_{f.name}",
                    use_container_width=True,
                    type="primary" if is_sel else "secondary",
                ):
                    st.session_state.selected_file = f.name
                    st.session_state.action_mode = "Preview"
                    log_event("READ", f"Selected '{f.name}' ({format_size(f.stat().st_size)})")
                    st.rerun()
        else:
            st.markdown(
                """
                <div class="empty-state">
                    <div class="empty-state-icon">📂</div>
                    <div class="empty-state-title">No matching files</div>
                    <div class="empty-state-sub">Create a file above or run <code>create demo.txt</code></div>
                </div>
                """,
                unsafe_allow_html=True,
            )

with right_col:
    with st.container(border=True):
        target = safe_path(st.session_state.selected_file) if st.session_state.selected_file else None
        hdr_left, hdr_icons = st.columns([3.2, 1.0])

        with hdr_left:
            if target and target.exists():
                f_stat = target.stat()
                f_type = target.suffix.lstrip(".").upper() or "FILE"
                f_mod = datetime.fromtimestamp(f_stat.st_mtime).strftime("%b %d, %H:%M")
                try:
                    raw_content = target.read_text(encoding="utf-8")
                    lines_count = len(raw_content.splitlines()) if raw_content else 0
                except UnicodeDecodeError:
                    raw_content = ""
                    lines_count = 0
                st.markdown(
                    f'<div class="file-header-line">{file_icon(target)} {html.escape(target.name)} · {f_type} · {format_size(f_stat.st_size)} · {lines_count} lines · Modified {f_mod}</div>',
                    unsafe_allow_html=True,
                )
            else:
                raw_content = ""
                st.markdown(
                    '<div class="file-header-line">📄 No file selected · Create a file or use the shell below</div>',
                    unsafe_allow_html=True,
                )

        with hdr_icons:
            if target and target.exists():
                ic1, ic2, ic3 = st.columns(3, gap="small")
                with ic1:
                    st.download_button(
                        "⬇️",
                        data=raw_content.encode("utf-8"),
                        file_name=target.name,
                        mime="text/plain",
                        help="Download file",
                        use_container_width=True,
                    )
                with ic2:
                    if st.button("🔄", key="hdr_refresh", help="Refresh file", use_container_width=True):
                        log_event("READ", f"Refreshed '{target.name}'")
                        st.rerun()
                with ic3:
                    if st.button("🗑️", key="hdr_delete", help="Delete file", use_container_width=True):
                        st.session_state.action_mode = "Delete"
                        st.rerun()

        modes = ["Preview", "Overwrite", "Append", "Rename", "CLI Code"]
        mode_cols = st.columns(len(modes), gap="small")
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

        st.markdown('<hr class="panel-divider" />', unsafe_allow_html=True)

        current_mode = st.session_state.action_mode
        if current_mode == "Create":
            with st.form("full_create_form", clear_on_submit=True):
                new_fname = st.text_input("File name", placeholder="project_notes.md")
                new_body = st.text_area("Content", height=210, placeholder="Write file content...")
                c_sub, _ = st.columns([1, 2])
                with c_sub:
                    submitted = st.form_submit_button("Create File", type="primary", use_container_width=True)
                if submitted:
                    t = safe_path(new_fname)
                    if not t:
                        st.error("Enter a valid single file name (no / or ..).")
                    elif t.exists():
                        st.warning(f"'{t.name}' already exists.")
                    else:
                        t.write_text(new_body, encoding="utf-8")
                        st.session_state.selected_file = t.name
                        st.session_state.action_mode = "Preview"
                        log_event("CREATE", f"File '{t.name}' created ({format_size(t.stat().st_size)})")
                        st.rerun()
        elif current_mode == "CLI Code":
            cli_file = Path(__file__).resolve().parent / "main.py"
            if cli_file.exists():
                st.code(cli_file.read_text(encoding="utf-8"), language="python", line_numbers=True)
            else:
                st.info("Place main.py next to app.py to view the original CLI script.")
        elif not target or not target.exists():
            st.markdown(
                """
                <div class="empty-state">
                    <div class="empty-state-icon">✨</div>
                    <div class="empty-state-title">Workspace Ready</div>
                    <div class="empty-state-sub">Click <strong>+ Create New File</strong> on the left or run <code>create welcome.md Hello!</code> in the terminal below.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            if current_mode == "Preview":
                lang_map = {".md": "markdown", ".json": "json", ".py": "python", ".csv": "csv"}
                st.code(
                    raw_content if raw_content else "(empty file)",
                    language=lang_map.get(target.suffix.lower()),
                    line_numbers=True,
                )
            elif current_mode == "Overwrite":
                with st.form("overwrite_form"):
                    updated_text = st.text_area("Replace file content", value=raw_content, height=230)
                    if st.form_submit_button("Save Changes", type="primary"):
                        target.write_text(updated_text, encoding="utf-8")
                        log_event("UPDATE", f"Overwrote '{target.name}' ({format_size(target.stat().st_size)})")
                        st.session_state.action_mode = "Preview"
                        st.rerun()
            elif current_mode == "Append":
                with st.form("append_form", clear_on_submit=True):
                    add_nl = st.checkbox("Start on a new line", value=True)
                    extra = st.text_area("Text to append", height=160)
                    if st.form_submit_button("Append Content", type="primary"):
                        existing = target.read_text(encoding="utf-8")
                        prefix = "\n" if add_nl and existing and not existing.endswith("\n") else ""
                        with target.open("a", encoding="utf-8") as fs:
                            fs.write(f"{prefix}{extra}")
                        log_event("UPDATE", f"Appended text to '{target.name}'")
                        st.session_state.action_mode = "Preview"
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
                            st.session_state.action_mode = "Preview"
                            log_event("UPDATE", f"Renamed '{old_n}' -> '{dest.name}'")
                            st.rerun()
            elif current_mode == "Delete":
                st.warning(f"Permanently delete {target.name} from ./{BASE_DIR.name}/?")
                c_del, c_can, _ = st.columns([1, 1, 2])
                with c_del:
                    if st.button("Confirm Delete", type="primary", use_container_width=True):
                        removed = target.name
                        target.unlink()
                        st.session_state.selected_file = None
                        st.session_state.action_mode = "Preview"
                        log_event("DELETE", f"Removed '{removed}'")
                        st.rerun()
                with c_can:
                    if st.button("Cancel", use_container_width=True):
                        st.session_state.action_mode = "Preview"
                        st.rerun()

    st.write("")

    with st.container(border=True):
        t_lbl, t_chip1, t_chip2, t_chip3, t_clr = st.columns([2.2, 0.75, 0.65, 1.35, 0.75], gap="small")
        with t_lbl:
            st.markdown('<div class="terminal-heading">&gt;_ LIVE AUDIT TERMINAL</div>', unsafe_allow_html=True)
        with t_chip1:
            if st.button("help", key="chip_help", use_container_width=True):
                execute_shell_command("help")
                st.rerun()
        with t_chip2:
            if st.button("ls", key="chip_ls", use_container_width=True):
                execute_shell_command("ls")
                st.rerun()
        with t_chip3:
            if st.button("create demo.txt", key="chip_demo", use_container_width=True):
                execute_shell_command('create demo.txt "Hello from FileVault Shell!"')
                st.rerun()
        with t_clr:
            if st.button("Clear", key="chip_clear", use_container_width=True):
                execute_shell_command("clear")
                st.rerun()

        rows_html = []
        for ts, lvl, text in st.session_state.audit_lines:
            cls = {
                "CREATE": "tag-create",
                "READ": "tag-read",
                "UPDATE": "tag-update",
                "DELETE": "tag-delete",
                "CMD": "tag-cmd",
                "ERROR": "tag-error",
            }.get(lvl, "tag-system")
            rows_html.append(
                f'<p class="audit-row">[{html.escape(ts)}] <span class="{cls}">{html.escape(lvl)}</span>: {html.escape(text)}</p>'
            )
        st.markdown(f'<div class="audit-box">{"".join(rows_html)}</div>', unsafe_allow_html=True)

        with st.form("shell_cli_form", clear_on_submit=True):
            p_col, b_col = st.columns([6.5, 1.0], gap="small")
            with p_col:
                manual_cmd = st.text_input(
                    "shell_command",
                    placeholder="❯ Type a command (e.g., create notes.txt Hello, read notes.txt, rename notes.txt todo.txt, delete todo.txt)...",
                    label_visibility="collapsed",
                )
            with b_col:
                run_clicked = st.form_submit_button("Run", type="primary", use_container_width=True)
            if run_clicked and manual_cmd.strip():
                execute_shell_command(manual_cmd)
                st.rerun()
