# Campus Lost & Found Portal
Flask + SQLite app for reporting, searching and claiming lost items on campus.

## Features
Student registration, login and logout; lost and found reports with photo upload; search and filters; claim requests; admin dashboard.

## Run
    python -m venv .venv
    source .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python app.py
Open http://127.0.0.1:5000

## Database
`lostfound.db` is created on first run from `schema.sql`, with sample users and `sample_data.sql`. Delete the file to reset.

## Demo accounts
| Role | Email | Password |
|---|---|---|
| Admin | admin@campus.edu | Admin@123 |
| Student | asha@campus.edu | Student@123 |
| Student | ravi@campus.edu | Student@123 |

## Claim flow
A student claims a found item with proof. The admin approves or rejects it. Approval marks the item returned and shows the finder's contact to the claimant.

## Test
    python -m unittest discover tests

## Before real deployment
Remove or change the demo accounts, set a `SECRET_KEY` environment variable, and use a production server over HTTPS.

## Upload to GitHub
Create an empty repository, then inside this folder:

    git init
    git add .
    git commit -m "Campus Lost & Found Portal"
    git branch -M main
    git remote add origin <your-repo-url>
    git push -u origin main
