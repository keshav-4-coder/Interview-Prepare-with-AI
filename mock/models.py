from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone


class Interview(models.Model):
    class Level(models.TextChoices):
        STUDENT = 'student', 'Student or intern'
        JUNIOR = 'junior', 'Junior, up to 2 years'
        MID = 'mid', 'Mid-level, 2 to 5 years'
        SENIOR = 'senior', 'Senior, over 5 years'

    class Kind(models.TextChoices):
        MIXED = 'mixed', 'A mix'
        TECHNICAL = 'technical', 'Technical'
        BEHAVIOURAL = 'behavioural', 'Behavioural'
        HR = 'hr', 'HR round'

    class Length(models.IntegerChoices):
        SHORT = 3, '3 questions, about 6 minutes'
        NORMAL = 5, '5 questions, about 10 minutes'
        FULL = 8, '8 questions, about 16 minutes'

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='interviews')
    role = models.CharField('Role', max_length=120)
    company = models.CharField('Company', max_length=120, blank=True)
    level = models.CharField('Experience', max_length=10, choices=Level, default=Level.STUDENT)
    kind = models.CharField('Type of interview', max_length=12, choices=Kind, default=Kind.MIXED)
    focus = models.CharField('Topics to focus on', max_length=300, blank=True)
    length = models.PositiveSmallIntegerField('Length', choices=Length, default=Length.NORMAL)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
    practice = models.BooleanField(default=False, help_text='Written questions and plain checks, without the AI')

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.role} ({self.get_kind_display()})'

    def get_absolute_url(self):
        return reverse('report' if self.finished_at else 'room', args=[self.pk])

    @property
    def score(self):
        """The average of the marked answers. None until at least one is marked, and always in practice mode."""
        if self.practice:
            return None
        scores = [a.score for a in self.answers.all() if a.score is not None]
        return round(sum(scores) / len(scores)) if scores else None

    def finish(self):
        if not self.finished_at:
            self.finished_at = timezone.now()
            self.save(update_fields=['finished_at'])


class Answer(models.Model):
    """A question and what the person said to it."""

    interview = models.ForeignKey(Interview, on_delete=models.CASCADE, related_name='answers')
    order = models.PositiveSmallIntegerField()
    question = models.TextField()
    looking_for = models.TextField(blank=True)
    text = models.TextField(blank=True)
    spoken = models.BooleanField(default=False)
    skipped = models.BooleanField(default=False)
    feedback = models.JSONField(null=True, blank=True)

    class Meta:
        ordering = ['order']
        constraints = [models.UniqueConstraint(fields=['interview', 'order'], name='one_answer_per_place')]

    MARKS = {'relevance': 'Answers the question', 'evidence': 'Gives real examples', 'clarity': 'Easy to follow'}

    def __str__(self):
        return self.question[:80]

    @property
    def score(self):
        """Out of 100. The AI marks three things from 1 to 5, and the sum is done here so it always adds up."""
        if self.skipped:
            return 0
        if not self.feedback or 'checks' in self.feedback:
            return None
        marks = [self.feedback[name] for name in self.MARKS]
        return round((sum(marks) - len(marks)) / (4 * len(marks)) * 100)

    @property
    def marks(self):
        return [(label, self.feedback[name]) for name, label in self.MARKS.items()] if self.score is not None and self.feedback else []
