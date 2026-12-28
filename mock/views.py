import secrets
from datetime import timedelta

from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from . import interviewer, practice
from .context import is_guest
from .forms import InterviewForm, SignUpForm
from .models import Answer, Interview

AUDIO_LIMIT = 8 * 1024 * 1024  # Just over four minutes of 16 kHz speech
TEXT_LIMIT = 6000
DAILY_LIMIT = 20
PRACTICE_LENGTH = 3
GUEST_LIMIT = 500  # Guests at any one time. Each is deleted after a day

User = get_user_model()


def landing(request):
    return render(request, 'landing.html')


def about(request):
    return render(request, 'about.html')


@require_POST
def try_it(request):
    """Start a practice interview. Visitors without an account become a guest for a day."""
    if not request.user.is_authenticated:
        guests = User.objects.filter(username__startswith='guest-').exclude(username__contains='@')
        guests.filter(date_joined__lt=timezone.now() - timedelta(days=1)).delete()
        if guests.count() >= GUEST_LIMIT:
            messages.error(request, 'Too many people are trying it right now. Create an account instead.')
            return redirect('signup')
        guest = User.objects.create_user(f'guest-{secrets.token_hex(8)}', first_name='Guest')
        login(request, guest, backend='django.contrib.auth.backends.ModelBackend')
        request.session.set_expiry(timedelta(days=1))
    elif request.user.interviews.filter(created_at__date=timezone.localdate()).count() >= DAILY_LIMIT:
        messages.error(request, f'You’ve done {DAILY_LIMIT} interviews today. Come back tomorrow.')
        return redirect('history')
    past = Answer.objects.filter(interview__user=request.user).values_list('question', flat=True)
    with transaction.atomic():
        interview = Interview.objects.create(user=request.user, role='Practice interview', practice=True, length=PRACTICE_LENGTH)
        Answer.objects.bulk_create(
            Answer(interview=interview, order=i, question=question, looking_for=looking_for)
            for i, (question, looking_for, _) in enumerate(practice.plan_questions(PRACTICE_LENGTH, set(past)), 1)
        )
    return redirect('room', interview.pk)


def signup(request):
    guest = request.user if is_guest(request.user) else None
    if request.user.is_authenticated and not guest:
        return redirect('history')
    form = SignUpForm(request.POST or None)
    if form.is_valid():
        try:
            with transaction.atomic():
                user = form.save()
        except IntegrityError:
            # The button was pressed twice and the first press made the account, so sign in to that one
            data = form.cleaned_data
            user = authenticate(request, username=data['email'], password=data['password'])
            if not user:
                return redirect('login')
        if guest:
            guest.interviews.update(user=user)
            guest.delete()
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')
        target = request.POST.get('next', '')
        safe = url_has_allowed_host_and_scheme(target, {request.get_host()}, request.is_secure())
        return redirect(target if safe else 'setup')
    return render(request, 'registration/signup.html', {'form': form, 'next': request.GET.get('next', '')})


@login_required
def setup(request):
    if is_guest(request.user):
        messages.info(request, 'The AI interviewer needs an account. Your practice comes with you.')
        return redirect('signup')
    form = InterviewForm(request.POST or None, request.FILES or None)
    if form.is_valid():
        interview = form.save(commit=False)
        interview.user = request.user
        past = Answer.objects.filter(interview__user=request.user).order_by('-id').values_list('question', flat=True)
        today = request.user.interviews.filter(created_at__date=timezone.localdate()).count()
        if today >= DAILY_LIMIT:
            form.add_error(None, f'You’ve done {DAILY_LIMIT} interviews today. Come back tomorrow.')
        else:
            try:
                questions = interviewer.plan_questions(interview, avoid=list(past[:30]), cv=form.cleaned_data['cv'])
            except interviewer.InterviewerError as error:
                form.add_error(None, str(error))
            else:
                with transaction.atomic():
                    interview.save()
                    Answer.objects.bulk_create(
                        Answer(interview=interview, order=i, question=q.question, looking_for=q.looking_for)
                        for i, q in enumerate(questions, 1)
                    )
                return redirect('room', interview.pk)
    return render(request, 'setup.html', {'form': form})


@login_required
def room(request, pk):
    interview = get_object_or_404(request.user.interviews, pk=pk)
    if interview.finished_at:
        return redirect('report', pk)
    data = {
        'questions': [
            {'question': a.question, 'done': bool(a.text or a.skipped), 'url': reverse('answer', args=[pk, a.order])}
            for a in interview.answers.all()
        ],
        'finish': reverse('finish', args=[pk]),
        'typing': interview.practice,
    }
    return render(request, 'room.html', {'interview': interview, 'data': data})


@login_required
@require_POST
def answer(request, pk, order):
    """Save one answer and mark it. The words are kept even when the marking fails."""
    item = get_object_or_404(Answer.objects.select_related('interview'), interview__user=request.user,
                             interview_id=pk, order=order)
    if request.POST.get('skip'):
        if not item.text:
            item.skipped = True
            item.save(update_fields=['skipped'])
        return JsonResponse({'ok': True})

    recording = None if item.interview.practice else request.FILES.get('audio')
    text = request.POST.get('text', '').strip()[:TEXT_LIMIT]
    audio = None
    if recording:
        if recording.size > AUDIO_LIMIT:
            return JsonResponse({'error': 'That recording is too long. Keep answers under four minutes.'}, status=400)
        audio = recording.read()
        if audio[:4] != b'RIFF':
            return JsonResponse({'error': 'That recording didn’t come through. Record it again or type instead.'}, status=400)
    elif not text and not item.text:
        return JsonResponse({'error': 'Say or type an answer first.'}, status=400)

    if text:
        item.text, item.spoken, item.feedback = text, False, None
    item.skipped = False
    if item.interview.practice:
        item.feedback = practice.give_feedback(item)
        item.save()
        return JsonResponse({'ok': True})
    item.save()

    try:
        feedback = interviewer.give_feedback(item, audio)
    except interviewer.InterviewerError as error:
        return JsonResponse({'error': str(error), 'saved': bool(item.text)}, status=502)
    if audio:
        if not feedback.transcript.strip():
            return JsonResponse({'error': 'I couldn’t hear any speech. Check your microphone or type instead.'}, status=422)
        item.text, item.spoken = feedback.transcript.strip(), True
    item.feedback = feedback.model_dump(exclude={'transcript'})
    item.save()
    return JsonResponse({'ok': True})


@login_required
@require_POST
def finish(request, pk):
    interview = get_object_or_404(request.user.interviews, pk=pk)
    interview.answers.filter(text='').update(skipped=True)
    interview.finish()
    return redirect('report', pk)


@login_required
def report(request, pk):
    interview = get_object_or_404(request.user.interviews.prefetch_related('answers'), pk=pk)
    if not interview.finished_at:
        return redirect('room', pk)
    return render(request, 'report.html', {'interview': interview})


@login_required
@require_POST
def mark_again(request, pk, order):
    """For answers that were saved while the AI was unavailable."""
    item = get_object_or_404(Answer, interview__user=request.user, interview_id=pk, order=order,
                             feedback__isnull=True)
    if item.text:
        try:
            item.feedback = interviewer.give_feedback(item).model_dump(exclude={'transcript'})
            item.save(update_fields=['feedback'])
        except interviewer.InterviewerError as error:
            messages.error(request, str(error))
    return redirect(reverse('report', args=[pk]) + f'#q{order}')


@login_required
def history(request):
    interviews = list(request.user.interviews.prefetch_related('answers'))
    scored = [i for i in reversed(interviews) if i.finished_at and i.score is not None][-12:]
    return render(request, 'history.html', {'interviews': interviews, 'scored': scored})


@login_required
@require_POST
def delete(request, pk):
    get_object_or_404(request.user.interviews, pk=pk).delete()
    messages.success(request, 'Interview deleted')
    return redirect('history')
