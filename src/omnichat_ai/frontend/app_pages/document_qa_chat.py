import streamlit as st

from omnichat_ai.frontend import chat_ui
from omnichat_ai.frontend.api import delete_file, get_files, retry_file, upload_file

# The backend's ingestion only reads PDFs
FILE_TYPES = ["pdf"]

# Label, color and icon for each of the backend's AttachmentStatus values
PROCESSING_BADGE = ("Processing", "blue", ":material/sync:")
STATUS_BADGES = {
    "pending": PROCESSING_BADGE,
    "processing": PROCESSING_BADGE,
    "ready": ("Ready", "green", ":material/check:"),
    "failed": ("Failed", "red", ":material/error:"),
}


def render_status(status: str):
    label, color, icon = STATUS_BADGES[status]
    st.badge(label, color=color, icon=icon)


def reset_file_actions():
    for key in ("pending_file_delete", "file_action_error"):
        st.session_state.pop(key, None)


def retry(token: str, file: dict):
    error = retry_file(token, file["file_id"])
    if error:
        name = chat_ui.plain_label(file["file_name"])
        st.session_state["file_action_error"] = f"Could not retry {name}: {error}"


def request_file_delete(file_id: str):
    st.session_state["pending_file_delete"] = file_id


def cancel_file_delete():
    st.session_state.pop("pending_file_delete", None)


def delete(token: str, file: dict):
    cancel_file_delete()
    error = delete_file(token, file["file_id"])
    if error:
        name = chat_ui.plain_label(file["file_name"])
        st.session_state["file_action_error"] = f"Could not delete {name}: {error}"


def render_file(token: str, file: dict):
    file_id = file["file_id"]
    status = file["status"]
    with st.container(horizontal=True, vertical_alignment="center", gap="small"):
        # Plain text, so characters like '_' in the name aren't treated as Markdown
        st.text(file["file_name"], width="stretch")
        render_status(status)
        # Confirmed in the row: a dialog needs a full rerun to close, which would interrupt an answer
        if st.session_state.get("pending_file_delete") == file_id:
            st.button(
                "Delete",
                key=f"confirm_delete_file_{file_id}",
                type="primary",
                on_click=delete,
                args=(token, file),
            )
            st.button(
                "Cancel",
                key=f"cancel_delete_file_{file_id}",
                on_click=cancel_file_delete,
            )
            return
        if status == "failed":
            st.button(
                "Retry",
                icon=":material/replay:",
                key=f"retry_file_{file_id}",
                on_click=retry,
                args=(token, file),
            )
        st.button(
            "",
            icon=":material/delete:",
            key=f"delete_file_{file_id}",
            help="Delete this file",
            type="tertiary",
            on_click=request_file_delete,
            args=(file_id,),
        )


def render_file_list(token: str):
    # Tracks whether it is open, so the files are only fetched when the user asks for them
    files_popover = st.popover(
        "Get all files",
        icon=":material/folder_open:",
        key="files_popover",
        on_change="rerun",
    )
    if not files_popover.open:
        reset_file_actions()
        return
    with files_popover:
        # The click reruns this fragment, which fetches the files again below
        st.button(
            "Refresh",
            icon=":material/refresh:",
            key="refresh_files",
            on_click=reset_file_actions,
        )
        if action_error := st.session_state.pop("file_action_error", None):
            st.error(action_error)
        files, error = get_files(token)
        if error:
            st.error(f"Could not load your files: {error}")
        elif not files:
            st.caption("No files uploaded yet.")
        else:
            for file in files:
                render_file(token, file)


def render_upload(token: str):
    with (
        st.popover("Upload files", icon=":material/upload_file:"),
        st.form("upload_files_form", clear_on_submit=True, border=False),
    ):
        uploads = st.file_uploader(
            "PDF files", type=FILE_TYPES, accept_multiple_files=True
        )
        # The picker has its own "Upload" button, which only selects files
        if not st.form_submit_button(
            "Save selected files", type="primary", width="stretch"
        ):
            return
        if not uploads:
            st.error("Choose at least one file.")
        for upload in uploads:
            name = chat_ui.plain_label(upload.name)
            with st.spinner(f"Uploading {name}..."):
                uploaded, error = upload_file(
                    token, upload.name, upload.getvalue(), upload.type
                )
            if error:
                st.error(f"Could not upload {name}: {error}")
            else:
                st.success(f"Uploaded {name}")
                render_status(uploaded["status"])


# A fragment, so using the file options doesn't rerun the chat
@st.fragment
def render_file_options(token: str):
    with st.container(horizontal=True):
        render_file_list(token)
        render_upload(token)


context = chat_ui.render_sidebar()
chat_ui.render_title(context)
render_file_options(context.token)
chat_ui.render_chat(context)
