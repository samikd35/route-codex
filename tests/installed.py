"""Exercise a native installation with stock Codex on a disposable test account."""
import argparse
import errno
from contextlib import contextmanager, nullcontext
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import platform
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tomllib
from unittest.mock import patch

from route import relay
from tests.fixture import provider


PORT = 42839
MODEL = 'gpt-6.2-sol'
DUMMY_KEY = 'installer-fixture-upstream'


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def run(args, env, cwd, *, answers=None, expected=0, timeout=150):
    # Never report prompts, assistant output, auth helper output or supplied stdin.
    started = time.monotonic()
    result = subprocess.run(args, input=answers, stdin=subprocess.DEVNULL if answers is None else None,
                            env=env, cwd=cwd, capture_output=True, text=True, encoding='utf-8',
                            errors='replace', timeout=timeout)
    print('stage', args[1], round(time.monotonic()-started,2), flush=True)
    if answers == DUMMY_KEY + '\nn\n':
        for label in ('OpenAI API key', 'Secure storage unavailable','Timed out checking', 'could not load the Route provider configuration', 'Caddy could not start', 'Caddy did not become ready', 'Disconnected without saving', 'timed out', 'Operation not permitted', 'Permission denied', 'Keyring', 'Could not start', 'Tunnel connection failed', 'Unexpected error', 'SSL', 'Traceback', 'Could not locate', 'No such file', 'provider', 'Connection refused', 'Timed out', 'ValueError', 'Could not read', 'Errno', 'socket', 'Subprocess', 'Cannot', 'rejected', 'configured', 'load', 'locate', 'Unable', 'EOF', 'Relay', 'OSError', 'Failed', 'http', 'Error', 'Unexpected', 'Missing', 'Invalid'):
            if label in result.stdout + result.stderr:
                print(label, flush=True)
    if result.returncode != expected:
        known = next((msg for msg in ('Caddy could not start', 'Caddy did not become ready',
                     'Credential rejected', 'Access denied', 'Rate limit reached', 'No selected model',
                     'Route requires a private Windows directory', 'Invalid credential format',
                     'Could not locate the installed Codex CLI', 'Unlock the OS credential store',
                     'Could not inspect the running Codex service', 'Could not open the Codex service socket',
                     'could not load the Route provider configuration')
                     if msg in result.stderr), '')
        if args[1] == 'status' and not known:
            # Status has no key, prompt or upstream response in its output.
            known = result.stderr.strip()[-1200:]
        raise RuntimeError(f'{Path(args[0]).name} {args[1]} exited {result.returncode}. {known}')
    return result.stdout.strip()


def check_discovery_attempts(attempted):
    # The proxy also sees background traffic from the Codex compatibility probe.
    count = attempted.count(relay.ORIGIN)
    require(count == 1, f'Expected one model discovery attempt, saw {count} of {len(attempted)} CONNECT requests')


def check_dummy_key(exe, env, project, action):
    """Drive connect and the OS vault while keeping discovery entirely offline."""
    require(os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and os.environ.get('GITHUB_ACTIONS') == 'true',
            'The native credential check requires a disposable hosted account')
    attempted = []

    class OfflineProxy(BaseHTTPRequestHandler):
        def do_CONNECT(self):
            attempted.append(self.path)
            self.send_error(503, 'Offline installer fixture')

        def log_message(self, *args):
            pass

    with HTTPServer(('127.0.0.1', 0), OfflineProxy) as server:
        worker = threading.Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            proxy = f'http://127.0.0.1:{server.server_port}'
            offline = dict(env, https_proxy=proxy, HTTPS_PROXY=proxy, NO_PROXY='', no_proxy='')
            run([exe, action], offline, project, answers=DUMMY_KEY + '\nn\n', expected=1)
            print('counts', attempted.count(relay.ORIGIN), len(attempted), 'state', (Path(env['ROUTE_HOME'])/'state.json').exists(), 'models', (Path(env['ROUTE_HOME'])/'models.json').exists(), flush=True)
            check_discovery_attempts(attempted)
            config = tomllib.loads((Path(env['CODEX_HOME']) / 'config.toml').read_text())
            require('model_provider' not in config, 'Failed discovery changed the default provider')
            require('saved on this device' in run([exe, 'disconnect'], env, project), 'Native key storage failed')
            require(run([exe, 'reconnect'], env, project) == 'Reconnected.', 'Native key recovery failed')
        finally:
            server.shutdown()
            worker.join()
            require(run([exe, 'forget'], env, project) == 'Disconnected.', 'Dummy credential cleanup failed')
    print('Public connect accepted a dummy key, preserved defaults on discovery failure, and recovered the key from the OS store.', flush=True)


def leave_stale_codex_socket(codex, env, project):
    endpoint = Path(env['CODEX_HOME']) / 'app-server-control/app-server-control.sock'
    require(not endpoint.exists(), 'Expected a fresh Codex control socket path')
    command = [codex, 'app-server', '--listen', 'unix://']
    with subprocess.Popen(command, env=env, cwd=project, stdin=subprocess.DEVNULL,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL) as server:
        try:
            deadline = time.monotonic() + 12
            while not endpoint.exists() and server.poll() is None and time.monotonic() < deadline:
                time.sleep(0.05)
            require(endpoint.exists() and server.poll() is None, 'Codex did not publish a control socket')
        finally:
            if server.poll() is None:
                server.kill()
            server.wait(timeout=10)
    require(endpoint.exists(), 'Abrupt Codex exit did not leave a control socket')
    return endpoint


@contextmanager
def fixture(caddy, codex, env, project, marker):
    home = Path(env['ROUTE_HOME'])
    calls = []
    errors = []

    def respond(handler, raw):
        try:
            request = json.loads(raw)
            require(handler.path == '/v1/responses' and request['model'] == MODEL, 'Wrong destination or model')
            require(handler.headers['Authorization'] == 'Bearer ' + DUMMY_KEY, 'Wrong upstream credential')
            choice = request.get('tool_choice')
            if len(calls) == 0:
                require(isinstance(choice, dict) and choice['name'] == 'route_setup', 'Expected setup challenge')
                item = dict(type='function_call', id='fc_setup', call_id='call_setup',
                            name='route_setup', arguments='{}')
            else:
                if len(calls) == 1:
                    output, = [i for i in request['input'] if i.get('type') == 'function_call_output']
                    require(output['call_id'] == 'call_setup' and choice == 'none', 'Wrong challenge continuation')
                    reply = output['output']
                else:
                    require(len(calls) == 2 and marker in json.dumps(request['input']), 'Missing Codex prompt')
                    reply = marker
                item = dict(type='message', id='msg_' + str(len(calls)), role='assistant',
                            content=[dict(type='output_text', text=reply)])
            calls.append(len(calls))
            response = dict(id='resp_' + str(len(calls)), object='response', output=[])
            handler.start()
            handler.event('response.created', response=response)
            handler.event('response.output_item.done', output_index=0, item=item)
            handler.event('response.completed', response=dict(response, status='completed', output=[item]))
        except Exception as exc:
            errors.append(type(exc).__name__ + ': ' + str(exc))
            handler.send_error(400)

    bundled = json.loads(run([codex, 'debug', 'models', '--bundled'], env, project))
    model = next(m for m in bundled['models'] if m['slug'] == MODEL)
    model['use_responses_lite'] = False  # This fixture speaks streaming Responses.
    (home / 'models.json').write_text(json.dumps({'models': [model]}))
    (home / 'state.json').write_text(json.dumps({'model': MODEL, 'effort': 'medium', 'image_endpoint': True}))
    require(caddy.is_file(), 'Installed Caddy missing')
    with provider(respond) as port, patch.object(relay, 'CADDY', caddy):
        service = relay.Relay(PORT, DUMMY_KEY, origin=f'127.0.0.1:{port}', admin=home / 'admin.sock')
        try:
            (home / 'relay.token').write_text(service.token)
            yield
            require(not errors and len(calls) == 3, f'Failed fixture exchange ({len(calls)} requests): {errors}')
        finally:
            service.close()


def exercise(exe, codex, root, live, source_python=None):
    key = os.environ.pop('ROUTE_INSTALL_TEST_KEY', None)
    if live:
        require(os.environ.get('RUNNER_ENVIRONMENT') == 'github-hosted' and os.environ.get('GITHUB_ACTIONS') == 'true',
                'Live mode requires a disposable GitHub-hosted account')
        require(key, 'Set the ROUTE_INSTALL_TEST_KEY Actions secret for the live qualification run')
    env = dict(os.environ)
    for name in ('OPENAI_API_KEY', 'CODEX_API_KEY', 'CODEX_ACCESS_TOKEN', 'OPENAI_BASE_URL'):
        env.pop(name, None)
    profile, project = root / 'codex', root / 'workspace'
    profile.mkdir()
    project.mkdir()
    env.update(ROUTE_HOME=str(root / 'r'), CODEX_HOME=str(profile))
    config = profile / 'config.toml'
    config.write_text('cli_auth_credentials_store = "file"\n')
    with socket.socket() as sock:
        require(sock.connect_ex(('127.0.0.1', PORT)) != 0, 'Route port already in use')
    require(run([exe, 'status'], env, project) == 'Disconnected.', 'Expected fresh Route profile')
    # Codex emits login status on stderr. Verify the reason as well as the exit code.
    login = subprocess.run([codex, 'login', 'status'], env=env, cwd=project, capture_output=True,
                           text=True, timeout=30)
    require(login.returncode == 1 and 'not logged in' in (login.stdout + login.stderr).lower(),
            'Expected a signed-out Codex profile')
    marker = 'route-' + secrets.token_hex(12)
    mode = 'live' if live else 'fixture'
    print(f'{platform.platform()} {platform.machine()} | {run([codex, "--version"], env, project)} | {mode}', flush=True)
    caddy = (exe.parent / '_internal/route/bin/caddy.exe' if os.name == 'nt'
             else exe.parent.parent / 'Frameworks/route/bin/caddy')
    if source_python:
        caddy = Path(run([source_python, '-I', '-c', 'from route.relay import CADDY; print(CADDY)'], env, project))
    action = 'onboard' if source_python else 'connect'
    if not live:
        check_dummy_key(exe, env, project, action)
        return
    if not live and source_python:
        stale = leave_stale_codex_socket(codex, env, project)
    with nullcontext() if live else fixture(caddy, codex, env, project, marker):
        try:
            if live:
                result = run([exe, action], env, project, answers=key + '\n', timeout=240)
            else:
                result = run([exe, 'onboard'], env, project)
                require('Ready to use Route' in result and 'Uses your OpenAI project key' in result,
                        'Wizard did not explain the registered model')
                repeated = run([exe, 'onboard'], env, project)
                require('already verified' in repeated, 'Repeat setup repeated the connection challenge')
                if source_python:
                    require(stale.exists(), 'Route removed the Codex control socket')
                    print('Onboarding recovered from a stale Codex socket.', flush=True)
            require('Connection test passed.' in result, 'Two-request setup challenge failed')
            doc = tomllib.loads(config.read_text())
            require(doc.get('model_provider') == 'route-combined' and doc['model'] == 'route-' + MODEL,
                    'Route was not selected as the default')
            require(Path(doc['model_providers']['route']['auth']['command']).samefile(source_python or exe),
                    'Codex credential helper does not point to the installed app')
            if live:
                require('saved on this device' in run([exe, 'disconnect'], env, project), 'Native key storage failed')
                require(run([exe, 'reconnect'], env, project) == 'Reconnected.', 'Native credential recovery failed')
            answer = project / 'answer.txt'
            run([codex, 'exec', '--ephemeral', '--skip-git-repo-check', '--sandbox', 'read-only',
                 '--output-last-message', str(answer), 'Reply with exactly this text: ' + marker], env, project)
            require(answer.read_text(encoding='utf-8').strip() == marker, 'Codex returned the wrong answer')
        finally:
            require(run([exe, 'forget'], env, project) == 'Disconnected.', 'Forget failed')
        restored = tomllib.loads(config.read_text())
        require('model_provider' not in restored and 'route' not in restored.get('model_providers', {})
                and restored.get('cli_auth_credentials_store') == 'file', 'Codex settings were not restored')
        require(not (root / 'r/relay.token').exists(), 'Local token survived Forget')
    print(f'Passed ({mode}): installed helper, two-request challenge, Codex answer and cleanup.', flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('exe', type=Path, help='Installed Route executable')
    parser.add_argument('--source-python', type=Path, help='Interpreter of a CLI source installation')
    parser.add_argument('--live', action='store_true')
    args = parser.parse_args()
    exe = args.exe.resolve(strict=True)
    codex = shutil.which('codex')
    require(codex, 'Install Codex CLI first')
    # Darwin limits the length of a Unix socket path.
    temp = tempfile.TemporaryDirectory(prefix='ri-', dir='/tmp' if sys.platform == 'darwin' else None)
    try:
        exercise(exe, codex, Path(temp.name), args.live, args.source_python)
    finally:
        # Stock Codex may still be finishing a plugin clone in its disposable profile.
        deadline = time.monotonic() + 30
        while True:
            try:
                temp.cleanup()
                break
            except OSError as exc:
                if exc.errno != errno.ENOTEMPTY or time.monotonic() >= deadline:
                    raise
                time.sleep(0.5)


if __name__ == '__main__':
    main()
