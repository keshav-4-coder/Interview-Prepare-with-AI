"""Says whether the AI works, without ever printing a key. Runs at start when CHECK_AI is set to 1."""

import os
import time
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from mock.interviewer import InterviewerError, plan_questions
from mock.models import Interview


def short(name):
    """A long name may be a key that was put in the wrong box, so it is never printed."""
    return name if len(name) <= 30 else f'(a {len(name)}-character name)'


class Command(BaseCommand):
    help = 'Ask the AI one real question and report the result.'

    def handle(self, *args, **options):
        folder = Path('/etc/secrets')
        files = [short(f.name) for f in folder.glob('*') if f.is_file()] if folder.exists() else []
        names = sorted(short(n) for n in os.environ if any(word in n.upper() for word in ('GEMINI', 'GOOGLE', 'API', 'KEY')))
        self.stdout.write(f'AI check: secret files {files}, related settings {names}, Gemini key found: {bool(settings.GEMINI_API_KEY)}')
        started = time.monotonic()
        try:
            questions = plan_questions(Interview(role='Backend developer intern', length=3))
            result = f'{len(questions)} questions, first: {questions[0].question}'
        except InterviewerError as error:
            self.stdout.write(f'AI check: FAILED, {error}')
        else:
            self.stdout.write(f'AI check: OK in {time.monotonic() - started:.1f}s, {result}')
