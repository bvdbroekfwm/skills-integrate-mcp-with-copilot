# Mergington High School Activities API

A super simple FastAPI application that allows students to view and sign up for extracurricular activities.

## Features

- View all available extracurricular activities
- Teachers can sign in to register and unregister students

## Getting Started

From the repository root:

1. Install the dependencies:
   ```
   pip install -r requirements.txt
   ```

2. Create a teacher account. The command prompts for a password and stores an
   Argon2 password hash in `src/teachers.json`; this local file is gitignored.
   ```
   python -m src.manage_teachers teacher_username
   ```

   Run it again with another username to add a teacher, or with an existing
   username to change that teacher's password. Protect and back up the file;
   never commit or share it.

3. Run the application:
   ```
   uvicorn src.app:app --reload
   ```

4. Open http://localhost:8000. Use the account icon to log in. Visitors can
   still see activities and participants, but only teachers can change signups.
   API documentation is available at http://localhost:8000/docs.

Teacher sessions expire after eight hours and are held in memory: restarting
the server logs teachers out. This is a single-process development setup;
production deployments need HTTPS, appropriate login rate limiting, and
shared session storage if using multiple workers.

## Testing

```
pip install -r requirements-dev.txt
python -m unittest discover -s tests
```

## API Endpoints

| Method | Endpoint                                                          | Description                                                         |
| ------ | ----------------------------------------------------------------- | ------------------------------------------------------------------- |
| GET    | `/activities`                                                     | Get all activities with their details and current participant count |
| POST   | `/auth/login`                                                     | Start a teacher session with a JSON username and password           |
| GET    | `/auth/session`                                                   | Check whether the current session is authenticated                  |
| POST   | `/auth/logout`                                                    | End the current teacher session                                     |
| POST   | `/activities/{activity_name}/signup?email=student@mergington.edu` | Sign up for an activity (teacher only)                              |
| DELETE | `/activities/{activity_name}/unregister?email=student@mergington.edu` | Unregister from an activity (teacher only)                      |

## Data Model

The application uses a simple data model with meaningful identifiers:

1. **Activities** - Uses activity name as identifier:

   - Description
   - Schedule
   - Maximum number of participants allowed
   - List of student emails who are signed up

2. **Students** - Identified in the activity participant list by email.

All data is stored in memory, which means data will be reset when the server restarts.
