"""Discover Codex's active service and read its user-visible model picker."""
import asyncio
from contextlib import suppress
import json
import os
from pathlib import Path
import subprocess

from .models import codex_path
from .relay import admin_socket


def open_service_socket(path):
    try:
        return admin_socket(path)
    except OSError as exc:
        if isinstance(exc, (FileNotFoundError, ConnectionRefusedError)) or getattr(exc, 'winerror', None) == 10061:
            return None
        raise


def daemon_info():
    home = Path(os.environ.get('CODEX_HOME', Path.home() / '.codex'))
    socket_path = home / 'app-server-control/app-server-control.sock'
    if os.name != 'nt' and not socket_path.exists():
        return None
    retry = 'Reopen Codex, then run route-for-codex onboard.'
    try:
        result = subprocess.run([codex_path(), 'app-server', 'daemon', 'version'], encoding='utf-8',
                                errors='replace', capture_output=True, timeout=15)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f'Timed out inspecting the Codex service. {retry}') from exc
    if result.returncode:
        try:
            socket_path.stat()
            connection = open_service_socket(socket_path)
        except FileNotFoundError:
            return None
        except OSError as exc:
            raise RuntimeError(f'Could not open the Codex service socket ({exc}). {retry}') from exc
        if connection is None:
            return None
        connection.close()
        raise RuntimeError(f'Could not inspect the running Codex service. '
                           f'codex app-server daemon version exited with code {result.returncode}. {retry}')
    try:
        info = json.loads(result.stdout)
    except ValueError as exc:
        raise RuntimeError(f'Could not read the Codex service response. {retry}') from exc
    if not isinstance(info, dict) or info.get('status') not in ('running', 'notRunning', 'stopped'):
        raise RuntimeError(f'Could not read the Codex service response. {retry}')
    if info['status'] != 'running':
        return None
    if not all(isinstance(info.get(key), str) and info[key] for key in ('socketPath', 'appServerVersion')):
        raise RuntimeError(f'The Codex service response is missing its socket or version. {retry}')
    return info


async def read_stdio(binary, query=None, *, profile=None, timeout=45):
    env = None
    if profile is not None:
        env = dict(os.environ, CODEX_HOME=str(profile))
        for name in ('OPENAI_API_KEY', 'CODEX_API_KEY', 'CODEX_ACCESS_TOKEN', 'OPENAI_BASE_URL'):
            env.pop(name, None)
    process = await asyncio.create_subprocess_exec(str(binary), 'app-server', '--listen', 'stdio://',
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
                cwd=profile, env=env, limit=8 << 20)
    async def request(frame):
        process.stdin.write(json.dumps(frame).encode() + b'\n')
        await process.stdin.drain()
        while line := await process.stdout.readline():
            reply = json.loads(line)
            if reply.get('id') == frame['id']:
                return reply
        raise RuntimeError('Codex closed the model picker connection')

    try:
        return await asyncio.wait_for((query or model_list)(request), timeout)
    finally:
        # Give Codex EOF and drain the pipes before the event loop closes.
        process.stdin.close()
        try:
            await asyncio.wait_for(process.communicate(), 2)
        except TimeoutError:
            if process.returncode is None:
                with suppress(ProcessLookupError):
                    process.kill()
            await process.communicate()


async def call(request, method, params, seq):
    reply = await request(dict(id=seq, method=method, params=params))
    if 'result' not in reply:
        raise RuntimeError(f'Codex rejected {method}')
    return reply['result']


async def initialize(request):
    await call(request, 'initialize', {'clientInfo': {'name': 'route_picker_check', 'version': '1'},
                                       'capabilities': {'experimentalApi': True}}, 1)


async def configured_provider(request):
    await initialize(request)
    settings = await call(request, 'config/read', {}, 2)
    return settings['config'].get('model_provider')


async def model_list(request, reload_provider=None):
    await initialize(request)
    if reload_provider:
        settings = await call(request, 'config/read', {}, 2)
        if settings['config'].get('model_provider', 'openai') != reload_provider:
            raise RuntimeError('Codex is using a different provider. Check your active profile.')
        updated = await call(request, 'modelProvider/default/set', {'providerId': reload_provider}, 3)
        if updated.get('status') != 'ok':
            raise RuntimeError('Codex could not reload the registered Route provider')
    rows = {}
    cursor = None
    for page in range(64):
        result = await call(request, 'model/list', {'cursor': cursor, 'limit': 100}, page + 4)
        rows.update((row['model'], row['displayName']) for row in result['data'])
        cursor = result.get('nextCursor')
        if not cursor:
            return rows
    raise RuntimeError('Codex model list exceeded its page limit')


def read_service(path, reload_provider=None):
    from websockets.sync.client import unix_connect
    sock = open_service_socket(path)
    if sock is None:
        return None
    with sock, unix_connect(sock=sock, uri='ws://localhost/rpc', open_timeout=8, close_timeout=2) as ws:
        async def request(frame):
            ws.send(json.dumps(frame))
            while True:
                reply = json.loads(ws.recv(timeout=30))
                if reply.get('id') == frame['id']:
                    return reply
        return asyncio.run(model_list(request, reload_provider))


def verify(clients, catalogs, native, service, provider):
    from websockets.exceptions import WebSocketException

    for label, binary, version in clients:
        expected = {row['slug']: row['display_name'] for row in catalogs[version]
                    if row.get('visibility', 'list') == 'list'}

        def missing(rows):
            if not expected or not expected.items() <= rows.items():
                return 'the eligible Route models'
            if native and not any(not slug.startswith('route-') for slug in rows):
                return 'the native Codex models'
            return None

        visible = None
        try:
            if label == 'Codex service':
                visible = read_service(service['socketPath'])
                if visible is not None and missing(visible):
                    visible = read_service(service['socketPath'], reload_provider=provider)
            if visible is None:
                visible = asyncio.run(read_stdio(binary))
        except (OSError, WebSocketException, subprocess.SubprocessError) as exc:
            raise RuntimeError(f'Could not read the model picker in {label} {version}. '
                               'Run route-for-codex onboard to retry.') from exc
        problem = missing(visible)
        if problem:
            raise RuntimeError(f'{label} {version} has not loaded {problem}. '
                               'Run route-for-codex onboard to retry.')
