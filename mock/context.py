from django.conf import settings


def site(request):
    return {'google_sign_in': settings.GOOGLE_SIGN_IN}
