"""Gunicorn reads this file by itself when it starts in this folder."""

import os


def on_starting(server):
    """Load every page's code before the first visitor. On a free server that takes many seconds."""
    import django
    from django.core.management import call_command
    from django.urls import get_resolver

    os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'interview.settings')
    django.setup()
    get_resolver().url_patterns
    if os.getenv('CHECK_AI') == '1':
        call_command('check_ai')
