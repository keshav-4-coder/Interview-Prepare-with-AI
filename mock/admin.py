from django.contrib import admin

from .models import Interview

# Answers are private to the person who gave them, so only the interviews are listed.


@admin.register(Interview)
class InterviewAdmin(admin.ModelAdmin):
    list_display = ['role', 'kind', 'level', 'user', 'created_at', 'finished_at']
    list_filter = ['kind', 'level']
