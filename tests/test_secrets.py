import os
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from django.core.management import call_command
from django.test import SimpleTestCase, override_settings

from interview.settings import secret
from mock.interviewer import InterviewerError


class SecretTests(SimpleTestCase):
    def read(self, files, name='GEMINI_API_KEY'):
        with TemporaryDirectory() as folder:
            for file, text in files.items():
                (Path(folder) / file).write_text(text)
            with patch.dict(os.environ, {name: ''}):
                return secret(name, Path(folder))

    def test_reads_render_secret_files(self):
        for files in ({'GEMINI_API_KEY': 'abc\n'}, {'gemini.txt': 'abc'}, {'.env': 'X=1\nGEMINI_API_KEY="abc"'}, {'any': 'GEMINI_API_KEY = abc'}):
            self.assertEqual(self.read(files), 'abc', files)

    def test_ignores_other_files_and_prefers_the_setting(self):
        self.assertEqual(self.read({'notes': 'hello', 'GEMINI_notes': 'two words'}), '')
        with patch.dict(os.environ, {'GEMINI_API_KEY': 'set'}):
            self.assertEqual(secret('GEMINI_API_KEY'), 'set')

    def test_accepts_one_other_name(self):
        with TemporaryDirectory() as folder, patch.dict(os.environ, {'GEMINI_API_KEY': ''}):
            (Path(folder) / 'Api key.txt').write_text('abc')
            self.assertEqual(secret('GEMINI_API_KEY', Path(folder)), '')
            self.assertEqual(secret('GEMINI_API_KEY', Path(folder), also='apikey'), 'abc')

    def test_check_never_prints_a_key(self):
        out = StringIO()
        with patch.dict(os.environ, {'AIza' + 'x' * 35 + 'KEY': 'y'}), override_settings(GEMINI_API_KEY='AIzaSECRET', DEBUG=False), \
                patch('mock.management.commands.check_ai.plan_questions', side_effect=InterviewerError('Busy')):
            call_command('check_ai', stdout=out)
        self.assertIn('FAILED', out.getvalue())
        self.assertNotIn('AIza', out.getvalue())
