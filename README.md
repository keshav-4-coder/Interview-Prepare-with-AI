# InterviewAI

Practise a job interview out loud, then read the transcript with an interviewer's notes in the margin.

**[Try it live](https://interviewai-l3pm.onrender.com)**: press “Try 3 questions”. You don't need an account. If nobody has visited for a while, it takes about a minute to wake up.

![Home page](docs/home.png)

| The interview | The notes |
| --- | --- |
| ![Interview room](docs/room.png) | ![Marked transcript](docs/report.png) |

## What it does

- Writes questions for the role, level, type and topics you choose, and asks something new each time
- Reads your CV, if you add one, and asks about it. The file is never saved
- Lets you speak or type. Speech is turned into text and the recording is thrown away
- Marks each answer for relevance, real examples and clarity, with one thing to change
- Keeps your past interviews and shows how your scores move
- Has a practice mode with written questions and simple checks, which needs no AI key and no account

## Built with

Django 5.2, the Gemini API and plain JavaScript. SQLite on your computer, PostgreSQL online.

## Run it

You need Python 3.11 or newer.

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # then add your GEMINI_API_KEY
python manage.py migrate
python manage.py runserver
```

Open http://127.0.0.1:8000. Browsers only allow the microphone on `localhost`, `127.0.0.1` or an https address.

## Test it

```bash
python manage.py test
```

The tests never call the real AI service.

## Put it online

Two free accounts are enough: [Neon](https://neon.com) for the database and [Render](https://render.com) for the site.

1. In Neon, create a project and copy its connection string. It starts with `postgresql://`.
2. In Render, create a Blueprint from this repository. It reads `render.yaml`.
3. When asked, paste the connection string as `DATABASE_URL`, and add your `GEMINI_API_KEY`.

Render has free databases too, but they are deleted after about a month.

## How it is organised

```
interview/            settings
mock/interviewer.py   everything that talks to the AI
mock/practice.py      practice mode: written questions and simple checks
mock/models.py        interviews, answers and how scores are worked out
mock/views.py         pages
static/js/room.js     the interview room
static/js/recorder.js microphone to WAV
templates/  tests/
```

## Design decisions

**The AI marks, the code adds up.** Gemini gives three marks from 1 to 5. The score out of 100 is worked out in `models.py`, so it always matches the marks on the page.

**No invented scores.** If the AI can't be reached, the answer is saved without a score and can be marked later.

**Practice mode never pretends to be the AI.** It ticks off five simple checks, such as length and whether you gave a result, and shows no score. Visitors who try it are deleted after a day.

**No waiting between questions.** Answers are sent and marked while the next question is already on screen. If one doesn't get through, you can send it again.

**Recording works in every current browser.** The page converts speech to a small WAV file itself, so the server needs no audio tools.

## Limits

- The marks are one opinion, not a prediction of a real interview
- An answer can be up to four minutes long
- There is no password reset yet

## Who runs it

[Keshav Thapa](https://github.com/keshav-4-coder). It began as a university group project of four, where he worked on the front end. He updates and runs it now.
