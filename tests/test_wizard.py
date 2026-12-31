import io
import os
from contextlib import redirect_stdout, redirect_stderr
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from route.cli import Session, onboard
from tests.fixture import free_port


class WizardTest(unittest.TestCase):
    def test_preflight_allows_a_slow_codex_start_before_reading_the_key(self):
        from route import client_catalog, picker

        async def cold_start(binary, query, *, profile, timeout=45):
            if timeout < 16:
                raise TimeoutError
            self.assertEqual(query, client_catalog.configured_provider)
            return picker.PROVIDER

        clients = [('Codex CLI', Path('codex'), '0.171.0')]
        with patch('route.picker.installed_clients', return_value=clients), \
                patch('route.picker.client_version', return_value='0.171.0'), \
                patch('route.client_catalog.daemon_info', return_value=None), \
                patch('route.client_catalog.read_stdio', side_effect=cold_start):
            picker.preflight()

    def test_incompatible_codex_stops_before_asking_for_a_key(self):
        session = Mock(state={})
        session.active.return_value = False
        prompt = Mock()
        prompt.text.side_effect = AssertionError('Asked for a key before checking Codex')
        clients = [('Codex CLI', Path('codex'), '0.162.1')]
        with patch('route.picker.installed_clients', return_value=clients), \
                patch('route.picker.client_version', return_value='0.162.1'), \
                patch('route.client_catalog.daemon_info', return_value=None), \
                patch('route.client_catalog.read_stdio', side_effect=RuntimeError('Codex rejected config/read')), \
                patch('route.cli.check') as check, redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            with self.assertRaisesRegex(RuntimeError, r'Codex CLI 0\.162\.1.*Update'):
                onboard(session, prompt)
        prompt.text.assert_not_called()
        session.start.assert_not_called()
        check.assert_not_called()

    def test_retry_then_resume_without_repeating_verification(self):
        with tempfile.TemporaryDirectory(dir='/tmp') as root, patch.dict(os.environ, ROUTE_HOME=root, CODEX_HOME=root), \
                patch('route.cli.PORT', free_port()), patch('route.cli.vault'), patch('route.cli.check') as check, \
                patch('route.picker.preflight'), \
                patch('route.client_catalog.verify'), patch('route.picker.native_login', return_value=False), patch('route.picker.desktop_clients', return_value=()), \
                patch('route.picker.client_version', return_value='0.171.0'), patch('sys.stdin.isatty', return_value=True), \
                patch('route.cli.discover') as discover, redirect_stdout(io.StringIO()) as output, redirect_stderr(io.StringIO()):
            prompt = Mock()
            prompt.text.side_effect = ['bad-fixture-key', 'good-fixture-key']
            prompt.yes.return_value = True
            discover.side_effect = [HTTPError('fixture', 401, '', {}, None), {'models': [
                {'slug': 'gpt-6.2-sol', 'supported_reasoning_levels': [{'effort': 'medium'}],
                 'default_reasoning_level': 'medium'}]}]
            session = Session()
            session.load()
            try:
                onboard(session, prompt)
                onboard(session, prompt)
                check.assert_called_once()
                self.assertEqual(prompt.text.call_count, 2)
                self.assertEqual(prompt.yes.call_count, 1)
                self.assertIn('Route 6.2 Sol', output.getvalue())
                self.assertIn('already verified', output.getvalue())
                self.assertNotIn('fixture-key', output.getvalue())
                self.assertNotIn('Ordinary models', output.getvalue())
            finally:
                session.stop()
