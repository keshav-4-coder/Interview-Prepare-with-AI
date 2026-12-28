import json
from datetime import timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.utils import timezone
from google.genai import errors

from mock import interviewer, practice
from mock.models import Answer, Interview


def feedback(transcript='', relevance=5, evidence=3, clarity=4):
    return interviewer.Feedback(
        transcript=transcript, relevance=relevance, evidence=evidence, clarity=clarity,
        strength='Clear start', improve='Add a result', stronger='We shipped it on time.',
    )


PLAN = [interviewer.PlannedQuestion(question=f'Question {i}?', looking_for='Detail') for i in range(1, 4)]
FORM = {'role': 'Backend intern', 'level': 'student', 'kind': 'mixed', 'length': 3}


class Case(TestCase):
    def setUp(self):
        self.user = User.objects.create_user('sita@example.com', 'sita@example.com', 'river-stone-42', first_name='Sita')
        self.client.force_login(self.user)

    def interview(self, user=None):
        interview = Interview.objects.create(user=user or self.user, role='Backend intern', length=3)
        for i in range(1, 4):
            Answer.objects.create(interview=interview, order=i, question=f'Question {i}?')
        return interview

    def answer(self, interview, order=1, result=None, **data):
        with patch('mock.views.interviewer.give_feedback', **(result or {'return_value': feedback()})):
            return self.client.post(f'/interviews/{interview.pk}/answers/{order}/', data)


class AccountTests(TestCase):
    def test_sign_up_signs_in_and_ignores_outside_links(self):
        data = {'first_name': 'Gita', 'email': 'Gita@Example.com', 'password': 'river-stone-42', 'next': 'https://evil.example'}
        self.assertRedirects(self.client.post('/signup/', data), '/interviews/new/')
        self.assertTrue(User.objects.filter(email='gita@example.com').exists())

    def test_pressing_sign_up_twice_signs_in_once(self):
        data = {'first_name': 'Gita', 'email': 'gita@example.com', 'password': 'river-stone-42'}
        self.client_class().post('/signup/', data)
        # The second press checks the email before the first one has saved it
        with patch('mock.forms.SignUpForm.clean_email', lambda form: form.cleaned_data['email']), \
                patch('mock.forms.SignUpForm.validate_unique'):
            self.assertRedirects(self.client.post('/signup/', data), '/interviews/new/')
        self.assertEqual(User.objects.count(), 1)

    def test_weak_password_and_repeated_email(self):
        User.objects.create_user('a@example.com', 'a@example.com', 'river-stone-42')
        reply = self.client.post('/signup/', {'first_name': 'A', 'email': 'A@example.com', 'password': '12345678'})
        self.assertIn('email', reply.context['form'].errors)
        self.assertIn('password', reply.context['form'].errors)

    def test_sign_in_with_email_in_any_case(self):
        User.objects.create_user('a@example.com', 'a@example.com', 'river-stone-42')
        self.assertRedirects(self.client.post('/login/', {'username': 'A@Example.com', 'password': 'river-stone-42'}), '/interviews/')

    def test_private_pages_need_an_account(self):
        for path in ('/interviews/', '/interviews/new/', '/interviews/1/'):
            self.assertRedirects(self.client.get(path), f'/login/?next={path}')

    def test_public_pages(self):
        for path in ('/', '/about/', '/login/', '/signup/'):
            self.assertEqual(self.client.get(path).status_code, 200)


@override_settings(GEMINI_API_KEY='test')
class SetupTests(Case):
    def test_creates_an_interview_with_its_questions(self):
        with patch('mock.views.interviewer.plan_questions', return_value=PLAN):
            self.client.post('/interviews/new/', FORM)
        self.assertEqual(Interview.objects.get().answers.count(), 3)

    def test_nothing_is_saved_when_the_ai_fails(self):
        with patch('mock.views.interviewer.plan_questions', side_effect=interviewer.InterviewerError('Busy')):
            self.assertContains(self.client.post('/interviews/new/', FORM), 'Busy')
        self.assertFalse(Interview.objects.exists())

    def test_past_questions_are_avoided(self):
        self.interview()
        with patch('mock.views.interviewer.plan_questions', return_value=PLAN) as plan:
            self.client.post('/interviews/new/', FORM)
        self.assertIn('Question 1?', plan.call_args.kwargs['avoid'])

    def test_cv_must_be_a_pdf(self):
        reply = self.client.post('/interviews/new/', {**FORM, 'cv': SimpleUploadedFile('cv.pdf', b'not a pdf')})
        self.assertContains(reply, 'Choose a PDF file.')


class AnswerTests(Case):
    def test_typed_answer_is_marked(self):
        interview = self.interview()
        self.assertEqual(self.answer(interview, text='I built an API').status_code, 200)
        saved = interview.answers.get(order=1)
        self.assertEqual((saved.text, saved.spoken, saved.score), ('I built an API', False, 75))

    def test_spoken_answer_becomes_text_and_audio_is_not_kept(self):
        interview = self.interview()
        audio = SimpleUploadedFile('a.wav', b'RIFF0000WAVE', 'audio/wav')
        self.answer(interview, audio=audio, result={'return_value': feedback('I built an API')})
        saved = interview.answers.get(order=1)
        self.assertEqual((saved.text, saved.spoken), ('I built an API', True))
        self.assertNotIn('transcript', saved.feedback)

    def test_silence_is_reported_not_scored(self):
        interview = self.interview()
        audio = SimpleUploadedFile('a.wav', b'RIFF0000WAVE', 'audio/wav')
        self.assertEqual(self.answer(interview, audio=audio).status_code, 422)
        self.assertIsNone(interview.answers.get(order=1).score)

    def test_words_are_kept_when_marking_fails_and_no_score_is_invented(self):
        interview = self.interview()
        reply = self.answer(interview, text='My answer', result={'side_effect': interviewer.InterviewerError('Busy')})
        self.assertEqual((reply.status_code, json.loads(reply.content)['saved']), (502, True))
        saved = interview.answers.get(order=1)
        self.assertEqual((saved.text, saved.score), ('My answer', None))
        interview.finish()
        with patch('mock.views.interviewer.give_feedback', return_value=feedback()):
            self.client.post(f'/interviews/{interview.pk}/answers/1/mark/')
        saved.refresh_from_db()
        self.assertEqual(saved.score, 75)

    def test_empty_answers_are_refused(self):
        self.assertEqual(self.answer(self.interview(), text='  ').status_code, 400)

    def test_other_people_cannot_see_or_answer(self):
        theirs = self.interview(User.objects.create_user('ram'))
        self.assertEqual(self.client.get(f'/interviews/{theirs.pk}/').status_code, 404)
        self.assertEqual(self.client.get(f'/interviews/{theirs.pk}/report/').status_code, 404)
        self.assertEqual(self.answer(theirs, text='x').status_code, 404)
        self.assertEqual(self.client.post(f'/interviews/{theirs.pk}/delete/').status_code, 404)

    def test_finishing_counts_unanswered_questions_as_zero(self):
        interview = self.interview()
        self.answer(interview, text='I built an API')
        self.assertRedirects(self.client.post(f'/interviews/{interview.pk}/finish/'), f'/interviews/{interview.pk}/report/')
        self.assertEqual(Interview.objects.get().score, 25)
        self.assertContains(self.client.get('/interviews/'), '25 out of 100')

    def test_answers_are_escaped_on_the_report(self):
        interview = self.interview()
        self.answer(interview, text='<script>alert(1)</script>')
        self.client.post(f'/interviews/{interview.pk}/finish/')
        self.assertNotContains(self.client.get(f'/interviews/{interview.pk}/report/'), '<script>alert')


class InterviewerTests(Case):
    def test_without_a_key_it_says_so(self):
        with override_settings(GEMINI_API_KEY=''), self.assertRaises(interviewer.InterviewerError):
            interviewer.plan_questions(self.interview())

    @override_settings(GEMINI_API_KEY='test')
    @patch('mock.interviewer.genai.Client')
    def test_unusable_replies_become_a_clear_error(self, client):
        for text in ('', 'not json', '{"questions": []}'):
            client().models.generate_content.return_value.text = text
            with self.assertRaises(interviewer.InterviewerError):
                interviewer.plan_questions(self.interview())

    @override_settings(GEMINI_API_KEY='test', GEMINI_MODELS=['first', 'second'])
    @patch('mock.interviewer.genai.Client')
    def test_uses_the_next_model_when_one_runs_out(self, client):
        generate = client().models.generate_content
        plan = SimpleNamespace(text=interviewer.Plan(questions=PLAN).model_dump_json())
        for problem in (errors.ServerError(503, {}), errors.ClientError(429, {})):
            generate.reset_mock()
            generate.side_effect = [problem, plan]
            self.assertEqual(len(interviewer.plan_questions(self.interview())), 3)
        self.assertEqual([c.kwargs['model'] for c in generate.call_args_list], ['first', 'second'])
        generate.side_effect = errors.ClientError(429, {})
        with self.assertRaisesMessage(interviewer.InterviewerError, 'busy'):
            interviewer.plan_questions(self.interview())



GOOD = (
    'Our booking page let two people take the same seat. I logged every request for a day and found the check only ran in '
    'the browser. I wrote a second check in PostgreSQL and asked a friend to try to break it. We ran 200 test bookings '
    'without a clash. The team released it on Friday, and now I always check things on the server first.'
)


class PracticeTests(TestCase):
    """Practice mode works without a key or an account, and never calls the AI."""

    def setUp(self):
        patcher = patch('mock.interviewer._ask', side_effect=AssertionError('practice mode called the AI'))
        patcher.start()
        self.addCleanup(patcher.stop)

    def start(self, client=None):
        reply = (client or self.client).post('/try/')
        interview = Interview.objects.latest('id')
        self.assertRedirects(reply, f'/interviews/{interview.pk}/')
        return interview

    def say(self, interview, order, **data):
        return self.client.post(f'/interviews/{interview.pk}/answers/{order}/', data)

    def test_a_visitor_can_finish_one_without_an_account(self):
        interview = self.start()
        self.assertEqual(self.say(interview, 1, text=GOOD).status_code, 200)
        self.assertEqual(self.say(interview, 2, text='It went ok.').status_code, 200)
        self.say(interview, 3, skip=1)
        page = self.client.post(f'/interviews/{interview.pk}/finish/', follow=True)
        self.assertContains(page, 'Simple checks, not a person or an AI')
        self.assertContains(page, 'Read an example answer')
        self.assertNotContains(page, 'out of 100')
        self.assertContains(self.client.get('/interviews/'), 'Practice interview')

    def test_checks_tell_a_full_answer_from_a_thin_one(self):
        full = practice.give_feedback(Answer(text=GOOD, question=practice.STORIES[0][0]))
        thin = practice.give_feedback(Answer(text='It went ok.', question=practice.STORIES[0][0]))
        self.assertTrue(all(ok for _, ok in full['checks']), full['checks'])
        self.assertEqual([ok for _, ok in thin['checks']], [False, False, False, False, True])
        self.assertIn('3 words', thin['improve'])

    def test_own_examples_show_an_action_a_detail_and_a_result(self):
        for question, _, example in practice.STORIES:
            checks = dict(map(tuple, practice.give_feedback(Answer(text=example, question=question))['checks']))
            self.assertTrue(checks['Sentences short enough to say aloud'], question)

    def test_audio_is_not_accepted(self):
        reply = self.say(self.start(), 1, audio=SimpleUploadedFile('a.wav', b'RIFF0000WAVE', 'audio/wav'))
        self.assertEqual(reply.status_code, 400)

    def test_next_practice_asks_something_else(self):
        first, second = self.start(), self.start()
        asked = [set(i.answers.values_list('question', flat=True)) for i in (first, second)]
        self.assertFalse(asked[0] & asked[1])

    def test_guests_are_separate_and_gone_after_a_day(self):
        theirs = self.start(self.client_class())
        self.start()
        self.assertEqual(self.client.get(f'/interviews/{theirs.pk}/').status_code, 404)
        User.objects.filter(pk=theirs.user_id).update(date_joined=timezone.now() - timedelta(days=2))
        member = User.objects.create_user('guest-a@example.com', 'guest-a@example.com', 'river-stone-42')
        User.objects.filter(pk=member.pk).update(date_joined=timezone.now() - timedelta(days=9))
        self.start(self.client_class())
        self.assertFalse(User.objects.filter(pk=theirs.user_id).exists())
        self.assertTrue(User.objects.filter(pk=member.pk).exists())

    def test_guests_cannot_use_the_ai_and_keep_their_practice_when_they_sign_up(self):
        interview = self.start()
        self.assertRedirects(self.client.get('/interviews/new/'), '/signup/')
        data = {'first_name': 'Gita', 'email': 'gita@example.com', 'password': 'river-stone-42'}
        self.client.post('/signup/', data)
        interview.refresh_from_db()
        self.assertEqual(interview.user.email, 'gita@example.com')
        self.assertFalse(User.objects.filter(username__startswith='guest-').exists())
        self.assertEqual(self.client.get(f'/interviews/{interview.pk}/').status_code, 200)

    def test_starting_needs_a_button_press(self):
        self.assertEqual(self.client.get('/try/').status_code, 405)

    def test_front_page_says_when_the_ai_is_off(self):
        with override_settings(GEMINI_API_KEY=''):
            self.assertContains(self.client.get('/'), 'The AI interviewer is off right now')
        with override_settings(GEMINI_API_KEY='test'):
            self.assertNotContains(self.client.get('/'), 'off right now')
