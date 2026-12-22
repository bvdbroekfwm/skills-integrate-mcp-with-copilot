"""Create or update a locally stored teacher account."""

import argparse
import getpass
import json
import os
from pathlib import Path

from pwdlib import PasswordHash

TEACHERS_FILE = Path(__file__).parent / "teachers.json"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("username", help="Teacher username")
    args = parser.parse_args()
    if not args.username.strip():
        parser.error("Username must not be empty")

    password = getpass.getpass("Teacher password: ")
    if not password or password != getpass.getpass("Confirm password: "):
        parser.error("Passwords must be nonempty and match")

    if TEACHERS_FILE.exists():
        with TEACHERS_FILE.open(encoding="utf-8") as file:
            teachers = json.load(file)
        if not isinstance(teachers, dict) or not all(
            isinstance(key, str) and isinstance(value, str)
            for key, value in teachers.items()
        ):
            raise ValueError("Teacher credentials must map usernames to password hashes")
    else:
        teachers = {}

    teachers[args.username] = PasswordHash.recommended().hash(password)
    fd = os.open(TEACHERS_FILE, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as file:
        json.dump(teachers, file, indent=2)
        file.write("\n")
    print(f"Teacher account saved for {args.username}")


if __name__ == "__main__":
    main()
