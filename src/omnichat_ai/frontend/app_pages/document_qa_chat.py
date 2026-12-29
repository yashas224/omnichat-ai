import streamlit as st

from omnichat_ai.frontend import chat_ui
from omnichat_ai.frontend.api import get_files, upload_file

# The backend's ingestion only reads PDFs
FILE_TYPES = ["pdf"]


def render_file_list(token: str):
    # Tracks whether it is open, so the files are only fetched when the user asks for them
    files_popover = st.popover(
        "Get all files",
        icon=":material/folder_open:",
        key="files_popover",
        on_change="rerun",
    )
    if not files_popover.open:
        return
    with files_popover:
        files, error = get_files(token)
        if error:
            st.error(f"Could not load your files: {error}")
        elif not files:
            st.caption("No files uploaded yet.")
        else:
            for file in files:
                # Plain text, so characters like '_' in the name aren't treated as Markdown
                st.text(file["file_name"])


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
                _, error = upload_file(
                    token, upload.name, upload.getvalue(), upload.type
                )
            if error:
                st.error(f"Could not upload {name}: {error}")
            else:
                st.success(f"Uploaded {name}")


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
