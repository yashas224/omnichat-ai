import json
import os

import requests

BACKEND_URL = os.getenv("OMNICHAT_BACKEND_URL", "http://localhost:8000")
REQUEST_TIMEOUT_SECONDS = 120
METRICS_TIMEOUT_SECONDS = 5
AUTH_TIMEOUT_SECONDS = 10

# These mirror SignUpRequest in backend/dto.py, which is what enforces them
USER_ID_RULES = (
    "5-32 characters. Start with a letter and end with a letter or digit. "
    "You can use '.', '_' and '-' in between, but not two in a row."
)
PASSWORD_RULES = (
    "8-72 characters, with a lowercase letter, an uppercase letter, a digit and a special character. "
    "It can't start or end with a space."
)
FIELDS = {
    "user_id": ("User ID", USER_ID_RULES),
    "password": ("Password", PASSWORD_RULES),
}


def validation_message(error: dict) -> str:
    label, rules = FIELDS.get(error["loc"][-1], ("Request", error["msg"]))
    # Our own validators explain themselves; pydantic's length and pattern messages are too technical to show
    if error["type"] == "value_error":
        return f"{label}: {error['msg'].removeprefix('Value error, ')}"
    return f"{label}: {rules}"


def error_message(response: requests.Response) -> str:
    try:
        # Some error responses have a JSON null body
        body = response.json() or {}
    except ValueError:
        body = {}
    if response.status_code == 422:
        return "\n\n".join(validation_message(error) for error in body["detail"])
    if response.status_code < 500 and body.get("message"):
        return body["message"]
    return "Something went wrong on the server. Please try again later."


UNREACHABLE_MESSAGE = "Can't reach the server. Please try again later."


def post_credentials(
    action: str, user_id: str, password: str
) -> tuple[requests.Response | None, str | None]:
    """Returns the response on success, otherwise the message to show the user."""
    try:
        response = requests.post(
            f"{BACKEND_URL}/user/{action}/",
            json={"user_id": user_id, "password": password},
            timeout=AUTH_TIMEOUT_SECONDS,
        )
    except requests.RequestException:
        return None, UNREACHABLE_MESSAGE
    return (response, None) if response.ok else (None, error_message(response))


def login(user_id: str, password: str) -> tuple[str | None, str | None]:
    """Returns the access token on success, otherwise the message to show the user."""
    response, error = post_credentials("login", user_id, password)
    if error:
        return None, error
    # The backend sends the token as a cookie; these calls come from the Streamlit server, so we keep it ourselves
    token = response.cookies.get("access_token")
    if not token:
        return None, "Something went wrong on the server. Please try again later."
    return token, None


def signup(user_id: str, password: str) -> str | None:
    return post_credentials("signup", user_id, password)[1]


def auth_headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def chat_headers(token: str, session_id: str) -> dict:
    # Every /chat call says which of the user's sessions it belongs to
    return auth_headers(token) | {"session-id": str(session_id)}


def authorized_request(
    method: str,
    path: str,
    token: str,
    timeout: int = AUTH_TIMEOUT_SECONDS,
    status_messages: dict[int, str] | None = None,
    **kwargs,
) -> tuple[requests.Response | None, str | None]:
    """Returns the response on success, otherwise the message to show the user.

    status_messages gives the message for status codes the backend sends without one.
    """
    try:
        response = requests.request(
            method,
            f"{BACKEND_URL}/{path}",
            headers=auth_headers(token),
            timeout=timeout,
            **kwargs,
        )
    except requests.RequestException:
        return None, UNREACHABLE_MESSAGE
    if response.ok:
        return response, None
    message = (status_messages or {}).get(response.status_code)
    return None, message or error_message(response)


def session_request(
    method: str, path: str, token: str, **kwargs
) -> tuple[requests.Response | None, str | None]:
    return authorized_request(method, f"session/{path}", token, **kwargs)


def get_sessions(flow: str, token: str) -> tuple[list[dict] | None, str | None]:
    """Returns the user's sessions for this flow, newest first, otherwise the message to show the user."""
    response, error = session_request("GET", f"{flow}/get-all/", token)
    if error:
        return None, error
    # ISO 8601 times from the same server sort correctly as text
    return (
        sorted(
            response.json(),
            key=lambda chat_session: chat_session["created_at"],
            reverse=True,
        ),
        None,
    )


def create_session(
    flow: str, token: str, name: str
) -> tuple[dict | None, str | None]:
    response, error = session_request(
        "POST", "", token, json={"session_name": name, "flow": flow}
    )
    return (None, error) if error else (response.json(), None)


def delete_session(flow: str, token: str, session_id: str) -> str | None:
    return session_request(
        "DELETE", flow, token, params={"session_id": str(session_id)}
    )[1]


def get_session_detail(
    flow: str, token: str, session_id: str
) -> tuple[list[dict] | None, str | None]:
    """Returns the session's messages, oldest first, otherwise the message to show the user."""
    response, error = session_request(
        "GET",
        f"{flow}/get-session-detail/",
        token,
        params={"session_id": str(session_id)},
    )
    return (None, error) if error else (response.json(), None)


def get_files(token: str) -> tuple[list[dict] | None, str | None]:
    """Returns the user's uploaded files, otherwise the message to show the user."""
    response, error = authorized_request("GET", "attachment/get-all", token)
    return (None, error) if error else (response.json(), None)


def upload_file(
    token: str, name: str, content: bytes, mime_type: str
) -> tuple[dict | None, str | None]:
    """Returns the stored file on success, otherwise the message to show the user."""
    response, error = authorized_request(
        "POST",
        "attachment/upload",
        token,
        timeout=REQUEST_TIMEOUT_SECONDS,
        files={"file": (name, content, mime_type)},
    )
    return (None, error) if error else (response.json(), None)


def retry_file(token: str, file_id: str) -> str | None:
    """Starts the file's ingestion again. Returns the message to show the user if that failed."""
    return authorized_request(
        "PUT",
        f"attachment/retry-ingestion/{file_id}",
        token,
        status_messages={
            409: "This file can't be retried. It is either ready or has reached the retry limit."
        },
    )[1]


def delete_file(token: str, file_id: str) -> str | None:
    return authorized_request(
        "DELETE",
        f"attachment/{file_id}",
        token,
        status_messages={404: "This file no longer exists."},
    )[1]


def stream_backend(flow: str, token: str, session_id: str, user_query: str):
    with requests.post(
        f"{BACKEND_URL}/chat/{flow}/",
        json={"user_query": user_query},
        headers=chat_headers(token, session_id),
        timeout=REQUEST_TIMEOUT_SECONDS,
        stream=True,
    ) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if not line.startswith(b"data: "):
                continue
            payload = line.removeprefix(b"data: ")
            if payload == b"[DONE]":
                return
            yield json.loads(payload)


def clear_backend_chat(flow: str, token: str, session_id: str):
    response = requests.delete(
        f"{BACKEND_URL}/chat/{flow}",
        headers=chat_headers(token, session_id),
        timeout=METRICS_TIMEOUT_SECONDS,
    )
    response.raise_for_status()


def get_metrics(token: str):
    # Metrics are per user, so unlike the other /chat calls this one needs no session
    response = requests.get(
        f"{BACKEND_URL}/chat/metrics/",
        headers=auth_headers(token),
        timeout=METRICS_TIMEOUT_SECONDS,
    )
    response.raise_for_status()
    return response.json()
