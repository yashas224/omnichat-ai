import jwt
import streamlit as st

# st.session_state is lost on a page refresh, so the token is also kept in a browser cookie
TOKEN_COOKIE = "omnichat_token"
# Same lifetime as the backend's token, so the browser drops the cookie once the token is useless
TOKEN_SECONDS = 15 * 60


def start(user_id: str, token: str):
    st.session_state["user_id"] = user_id
    st.session_state["access_token"] = token
    # Written on the next run: login reruns right away, which could drop a script drawn now
    st.session_state["save_cookie"] = True


def restore():
    """Takes the login back from the browser cookie after a refresh."""
    # st.context.cookies only changes on a refresh, so after logout it still holds the old token
    if "access_token" in st.session_state or st.session_state.get("logged_out"):
        return
    token = st.context.cookies.get(TOKEN_COOKIE)
    if not token:
        return
    try:
        # Only to show who is signed in; the backend checks the token on every call
        user_id = jwt.decode(token, options={"verify_signature": False})["sub"]
    except (jwt.InvalidTokenError, KeyError):
        return
    st.session_state["user_id"] = user_id
    st.session_state["access_token"] = token


def sync_cookie():
    """Writes or deletes the browser cookie when login or logout asked for it."""
    if st.session_state.pop("save_cookie", False):
        # A JWT only holds letters, digits, '-', '_' and '.', so it is safe inside this string
        token = st.session_state["access_token"]
        script = f"document.cookie = '{TOKEN_COOKIE}={token}; path=/; max-age={TOKEN_SECONDS}; samesite=strict';"
    elif st.session_state.pop("delete_cookie", False):
        script = (
            f"document.cookie = '{TOKEN_COOKIE}=; path=/; max-age=0; samesite=strict';"
        )
    else:
        return
    # Streamlit can only read cookies, so the browser has to write them
    st.html(f"<script>{script}</script>", unsafe_allow_javascript=True)


def logout():
    # Everything goes, so the next person to log in here can't see this conversation
    st.session_state.clear()
    st.session_state["logged_out"] = True
    st.session_state["delete_cookie"] = True
    st.rerun()
