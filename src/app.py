"""
High School Management System API

A super simple FastAPI application that allows students to view and sign up
for extracurricular activities at Mergington High School.
"""

import json
import logging
import secrets
import time
from pathlib import Path

from fastapi import Cookie, Depends, FastAPI, HTTPException, Request, Response
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse
from pydantic import BaseModel
from pwdlib import PasswordHash
from pwdlib.exceptions import HashVerificationError, UnknownHashError

logger = logging.getLogger(__name__)

app = FastAPI(title="Mergington High School API",
              description="API for viewing and signing up for extracurricular activities")

# Mount the static files directory
current_dir = Path(__file__).parent
app.mount("/static", StaticFiles(directory=current_dir / "static"), name="static")

teachers_file = current_dir / "teachers.json"
password_hash = PasswordHash.recommended()
session_cookie = "teacher_session"
session_lifetime = 8 * 60 * 60
sessions: dict[str, float] = {}


class LoginCredentials(BaseModel):
    username: str
    password: str


def is_teacher(token: str | None) -> bool:
    if not token:
        return False
    expires_at = sessions.get(token)
    if expires_at is None:
        return False
    if expires_at <= time.monotonic():
        sessions.pop(token, None)
        return False
    return True


def require_teacher(teacher_session: str | None = Cookie(default=None)):
    if not is_teacher(teacher_session):
        raise HTTPException(status_code=401, detail="Teacher login required")


@app.post("/auth/login")
def login(credentials: LoginCredentials, request: Request, response: Response):
    try:
        with teachers_file.open(encoding="utf-8") as file:
            teachers = json.load(file)
        if not isinstance(teachers, dict) or not all(
            isinstance(key, str) and isinstance(value, str)
            for key, value in teachers.items()
        ):
            raise ValueError("Teacher credentials must map usernames to password hashes")
    except (OSError, ValueError) as exc:
        logger.error("Could not load teacher credentials: %s", exc)
        raise HTTPException(status_code=503, detail="Teacher login is not configured") from exc

    stored_hash = teachers.get(credentials.username)
    try:
        valid = stored_hash is not None and password_hash.verify(
            credentials.password, stored_hash
        )
    except (HashVerificationError, UnknownHashError) as exc:
        logger.error("Invalid teacher password hash for %s", credentials.username)
        raise HTTPException(status_code=503, detail="Teacher login is not configured") from exc
    if not valid:
        raise HTTPException(status_code=401, detail="Invalid username or password")

    previous_session = request.cookies.get(session_cookie)
    if previous_session:
        sessions.pop(previous_session, None)
    now = time.monotonic()
    for token, expires_at in list(sessions.items()):
        if expires_at <= now:
            sessions.pop(token, None)
    token = secrets.token_urlsafe(32)
    sessions[token] = now + session_lifetime
    response.set_cookie(
        session_cookie, token, max_age=session_lifetime, httponly=True,
        samesite="strict", secure=request.url.scheme == "https",
    )
    response.headers["Cache-Control"] = "no-store"
    return {"authenticated": True}


@app.get("/auth/session")
def session_status(response: Response, teacher_session: str | None = Cookie(default=None)):
    response.headers["Cache-Control"] = "no-store"
    return {"authenticated": is_teacher(teacher_session)}


@app.post("/auth/logout")
def logout(response: Response, teacher_session: str | None = Cookie(default=None)):
    if teacher_session:
        sessions.pop(teacher_session, None)
    response.delete_cookie(session_cookie)
    response.headers["Cache-Control"] = "no-store"
    return {"authenticated": False}

# In-memory activity database
activities = {
    "Chess Club": {
        "description": "Learn strategies and compete in chess tournaments",
        "schedule": "Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 12,
        "participants": ["michael@mergington.edu", "daniel@mergington.edu"]
    },
    "Programming Class": {
        "description": "Learn programming fundamentals and build software projects",
        "schedule": "Tuesdays and Thursdays, 3:30 PM - 4:30 PM",
        "max_participants": 20,
        "participants": ["emma@mergington.edu", "sophia@mergington.edu"]
    },
    "Gym Class": {
        "description": "Physical education and sports activities",
        "schedule": "Mondays, Wednesdays, Fridays, 2:00 PM - 3:00 PM",
        "max_participants": 30,
        "participants": ["john@mergington.edu", "olivia@mergington.edu"]
    },
    "Soccer Team": {
        "description": "Join the school soccer team and compete in matches",
        "schedule": "Tuesdays and Thursdays, 4:00 PM - 5:30 PM",
        "max_participants": 22,
        "participants": ["liam@mergington.edu", "noah@mergington.edu"]
    },
    "Basketball Team": {
        "description": "Practice and play basketball with the school team",
        "schedule": "Wednesdays and Fridays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["ava@mergington.edu", "mia@mergington.edu"]
    },
    "Art Club": {
        "description": "Explore your creativity through painting and drawing",
        "schedule": "Thursdays, 3:30 PM - 5:00 PM",
        "max_participants": 15,
        "participants": ["amelia@mergington.edu", "harper@mergington.edu"]
    },
    "Drama Club": {
        "description": "Act, direct, and produce plays and performances",
        "schedule": "Mondays and Wednesdays, 4:00 PM - 5:30 PM",
        "max_participants": 20,
        "participants": ["ella@mergington.edu", "scarlett@mergington.edu"]
    },
    "Math Club": {
        "description": "Solve challenging problems and participate in math competitions",
        "schedule": "Tuesdays, 3:30 PM - 4:30 PM",
        "max_participants": 10,
        "participants": ["james@mergington.edu", "benjamin@mergington.edu"]
    },
    "Debate Team": {
        "description": "Develop public speaking and argumentation skills",
        "schedule": "Fridays, 4:00 PM - 5:30 PM",
        "max_participants": 12,
        "participants": ["charlotte@mergington.edu", "henry@mergington.edu"]
    }
}


@app.get("/")
def root():
    return RedirectResponse(url="/static/index.html")


@app.get("/activities")
def get_activities():
    return activities


@app.post("/activities/{activity_name}/signup", dependencies=[Depends(require_teacher)])
def signup_for_activity(activity_name: str, email: str):
    """Sign up a student for an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is not already signed up
    if email in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is already signed up"
        )

    # Add student
    activity["participants"].append(email)
    return {"message": f"Signed up {email} for {activity_name}"}


@app.delete("/activities/{activity_name}/unregister", dependencies=[Depends(require_teacher)])
def unregister_from_activity(activity_name: str, email: str):
    """Unregister a student from an activity"""
    # Validate activity exists
    if activity_name not in activities:
        raise HTTPException(status_code=404, detail="Activity not found")

    # Get the specific activity
    activity = activities[activity_name]

    # Validate student is signed up
    if email not in activity["participants"]:
        raise HTTPException(
            status_code=400,
            detail="Student is not signed up for this activity"
        )

    # Remove student
    activity["participants"].remove(email)
    return {"message": f"Unregistered {email} from {activity_name}"}
