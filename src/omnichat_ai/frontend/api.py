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
FIELDS = {"user_id": ("User ID", USER_ID_RULES), "password": ("Password", PASSWORD_RULES)}


def validation_message(error: dict) -> str:
    label, rules = FIELDS.get(error["loc"][-1], ("Request", error["msg"]))
    # Our own validators explain themselves; pydantic's length and pattern messages are too technical to show
    if error["type"] == "value_error":
        return f"{label}: {error['msg'].removeprefix('Value error, ')}"
    return f"{label}: {rules}"


def error_message(response: requests.Response) -> str:
    try:
        body = response.json()
    except ValueError:
        body = {}
    if response.status_code == 422:
        return "\n\n".join(validation_message(error) for error in body["detail"])
    if response.status_code < 500 and body.get("message"):
        return body["message"]
    return "Something went wrong on the server. Please try again later."


def post_credentials(action: str, user_id: str, password: str) -> tuple[requests.Response | None, str | None]:
    """Returns the response on success, otherwise the message to show the user."""
    try:
        response = requests.post(
            f"{BACKEND_URL}/user/{action}/",
            json={"user_id": user_id, "password": password},
            timeout=AUTH_TIMEOUT_SECONDS,
        )
    except requests.RequestException:
        return None, "Can't reach the server. Please try again later."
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


def stream_backend(flow: str, token: str, user_query: str):
    with requests.post(
        f"{BACKEND_URL}/chat/{flow}/",
        json={"user_query": user_query},
        headers=auth_headers(token),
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


def clear_backend_chat(token: str):
    response = requests.delete(f"{BACKEND_URL}/chat/", headers=auth_headers(token), timeout=METRICS_TIMEOUT_SECONDS)
    response.raise_for_status()


def get_metrics(token: str):
    response = requests.get(f"{BACKEND_URL}/chat/metrics/", headers=auth_headers(token), timeout=METRICS_TIMEOUT_SECONDS)
    response.raise_for_status()
    return response.json()
