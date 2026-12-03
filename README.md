# Zawiya School Communication System

Runnable FastAPI + SQLite starter for teacher-parent communication.

## Included
- Role-based login: Parent, Teacher, Admin
- Student profile and attendance
- Teacher attendance entry
- Teacher homework publishing
- Parent inbox and teacher-to-parent messages
- Admin announcements
- Admin user list
- SQLite database seeded with demo records based on the school formats supplied

## Run locally
### Windows
Run `run.bat`, then open http://127.0.0.1:8000

### Linux/macOS
Run `./run.sh`, then open http://127.0.0.1:8000

Demo logins:
- Parent: `parent1` / `parent123`
- Teacher: `teacher1` / `teacher123`
- Admin: `admin` / `admin123`

## Production hardening required
Replace demo credentials, use strong password hashing (Argon2/bcrypt), HTTPS, a persistent secret, backups, audit logs, CSRF protection, granular permissions, and a production database. SMS/WhatsApp/push notifications also require an external provider.
