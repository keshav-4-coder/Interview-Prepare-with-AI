from django.conf import settings


def is_guest(user):
    """Guests come from the "Try 3 questions" button. Real usernames are email addresses."""
    return user.is_authenticated and user.username.startswith('guest-') and '@' not in user.username


def site(request):
    return {
        'google_sign_in': settings.GOOGLE_SIGN_IN,
        'ai_ready': bool(settings.GEMINI_API_KEY),
        'guest': hasattr(request, 'user') and is_guest(request.user),
    }
