import asyncio
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from route.client_catalog import daemon_info, model_list, verify


class DaemonDiscoveryTest(unittest.TestCase):
    def setUp(self):
        profile = self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(patch.dict(os.environ, CODEX_HOME=profile))
        self.enterContext(patch('route.client_catalog.codex_path', return_value='codex'))
        self.enterContext(patch('route.client_catalog.subprocess.run', return_value=subprocess.CompletedProcess([], 1)))
        self.endpoint = Path(profile) / 'app-server-control/app-server-control.sock'
        self.endpoint.parent.mkdir()
        self.endpoint.touch()

    def test_leftover_socket_is_inactive_when_connection_is_refused(self):
        refused_on_windows = OSError('No listener')
        refused_on_windows.winerror = 10061
        for error in (ConnectionRefusedError(), refused_on_windows):
            with self.subTest(error=error), patch('route.client_catalog.admin_socket', side_effect=error):
                self.assertIsNone(daemon_info())
                self.assertTrue(self.endpoint.exists())

    def test_socket_access_error_is_reported(self):
        with patch('route.client_catalog.admin_socket', side_effect=PermissionError('Access denied')):
            with self.assertRaisesRegex(RuntimeError, 'Access denied'):
                daemon_info()

    def test_failed_version_probe_for_listening_socket_reports_exit_code(self):
        with patch('route.client_catalog.admin_socket') as connect:
            with self.assertRaisesRegex(RuntimeError, 'exited with code 1'):
                daemon_info()
            connect.return_value.close.assert_called_once()


class ClientCatalogTest(unittest.TestCase):
    clients = [('Codex service', None, '0.172.0')]
    route = {'route-gpt-6.2-sol': 'Route 6.2 Sol'}
    native = {'gpt-6.2-sol': 'GPT-6.2-Sol'}
    catalogs = {'0.172.0': [{'slug': 'route-gpt-6.2-sol', 'display_name': 'Route 6.2 Sol'}]}

    def test_stale_service_is_reloaded_and_checked_again(self):
        with patch('route.client_catalog.read_service', side_effect=[self.native, self.native | self.route]) as read:
            verify(self.clients, self.catalogs, True, {'socketPath': 'socket'}, 'openai')
            read.assert_called_with('socket', reload_provider='openai')

    def test_service_exit_during_setup_falls_back_to_fresh_picker(self):
        binary = Path('codex')
        with patch('route.client_catalog.admin_socket', side_effect=ConnectionRefusedError()), \
                patch('route.client_catalog.read_stdio', return_value=self.native | self.route) as read:
            verify([('Codex service', binary, '0.172.0')], self.catalogs, True, {'socketPath': 'socket'}, 'openai')
            read.assert_awaited_once_with(binary)

    def test_partial_or_unbranded_picker_cannot_pass(self):
        for visible in (self.route, self.native, self.native | {'route-gpt-6.2-sol': 'Sol'}):
            with self.subTest(visible=visible), patch('route.client_catalog.read_service', return_value=visible):
                with self.assertRaisesRegex(RuntimeError, 'has not loaded'):
                    verify(self.clients, self.catalogs, True, {'socketPath': 'socket'}, 'route-combined')

    def test_respects_a_different_configured_provider(self):
        request = AsyncMock(side_effect=[{'result': {}}, {'result': {'config': {'model_provider': 'other'}}}])
        with self.assertRaisesRegex(RuntimeError, 'different provider'):
            asyncio.run(model_list(request, reload_provider='route-combined'))
        self.assertEqual(request.await_count, 2)

    def test_key_only_and_paginated_model_list(self):
        request = AsyncMock(side_effect=[{'result': {}}, {'result': {'data': [], 'nextCursor': 'second'}},
                   {'result': {'data': [{'model': 'route-gpt-6.2-sol', 'displayName': 'Route 6.2 Sol'}]}}])
        rows = asyncio.run(model_list(request))
        self.assertEqual(request.await_args.args[0]['params']['cursor'], 'second')
        with patch('route.client_catalog.read_service', return_value=rows) as read:
            verify(self.clients, self.catalogs, False, {'socketPath': 'socket'}, 'route-combined')
            read.assert_called_once()
