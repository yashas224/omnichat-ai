import requests
import streamlit as st

from omnichat_ai.frontend import api, chat_ui, session

st.title("OmniChat AI")
login_tab, signup_tab = st.tabs(["Log in", "Sign up"])

with login_tab, st.form("login_form"):
    user_id = st.text_input(
        "User ID", key="login_user_id", autocomplete="username"
    ).strip()
    password = st.text_input(
        "Password",
        type="password",
        key="login_password",
        autocomplete="current-password",
    )
    if st.form_submit_button("Log in", type="primary", width="stretch"):
        if not user_id or not password:
            st.error("Enter your user ID and password.")
        else:
            token, error = api.login(user_id, password)
            if error:
                st.error(error)
            else:
                session.start(user_id, token)
                chat_sessions, error = api.get_sessions(
                    chat_ui.chat_flow(), token
                )
                # On failure the chat page tries again and shows the error there
                if not error:
                    st.session_state["chat_sessions"] = chat_sessions
                # Same here: on failure the chat page fetches the metrics itself
                try:
                    st.session_state["metrics"] = api.get_metrics(token)
                except requests.RequestException:
                    pass
                # app.py now registers the chat page instead of this one
                st.rerun()

with signup_tab, st.form("signup_form"):
    new_user_id = st.text_input(
        "User ID", key="signup_user_id", help=api.USER_ID_RULES, autocomplete="username"
    ).strip()
    new_password = st.text_input(
        "Password",
        type="password",
        key="signup_password",
        help=api.PASSWORD_RULES,
        autocomplete="new-password",
    )
    confirmed_password = st.text_input(
        "Confirm password",
        type="password",
        key="signup_confirm_password",
        autocomplete="new-password",
    )
    if st.form_submit_button("Sign up", type="primary", width="stretch"):
        if not new_user_id or not new_password:
            st.error("Enter a user ID and password.")
        elif new_password != confirmed_password:
            st.error("The passwords don't match.")
        elif error := api.signup(new_user_id, new_password):
            st.error(error)
        else:
            st.success("Account created. You can now log in.")
