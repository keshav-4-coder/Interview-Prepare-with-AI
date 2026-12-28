from django.conf import settings
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('', include('mock.urls')),
]
if settings.GOOGLE_SIGN_IN:
    urlpatterns.append(path('social/', include('social_django.urls', namespace='social')))
