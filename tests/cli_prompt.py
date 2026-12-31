"""Prove the published default installer reaches a private key prompt from a project directory."""
import argparse
import os
from pathlib import Path
import subprocess
import tempfile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('launcher', nargs='?', choices=['direct', 'npx'], default='direct')
    parser.add_argument('--fresh', action='store_true', help='Check first installation on a fresh runner')
    args = parser.parse_args()
    ref = os.environ['GITHUB_SHA']
    prefix = f'https://raw.githubusercontent.com/{os.environ["GITHUB_REPOSITORY"]}/{ref}/install.'
    if args.launcher == 'npx':
        if os.name == 'nt':
            command = ['pwsh', '-NoProfile', '-Command', 'npx route-for-codex; exit $LASTEXITCODE']
        else:
            command = ['npx', 'route-for-codex']
    elif os.name == 'nt':
        # The first install step uses Windows PowerShell 5.1. Exercise PowerShell 7 here.
        command = ['pwsh', '-NoProfile', '-Command',
                   f"Invoke-RestMethod '{prefix}ps1' | Invoke-Expression"]
    else:
        command = ['bash', '-c', f'bash -c "$(curl -fsSL {prefix}sh)"']
    with tempfile.TemporaryDirectory(prefix='route project ') as work:
        env = dict(os.environ, ROUTE_HOME=str(Path(work) / 'route'))
        # The official Mac launcher points into CODEX_HOME/packages. On a fresh
        # runner that installation must survive cleanup for the login-shell check.
        if not args.fresh:
            env['CODEX_HOME'] = str(Path(work) / 'codex')
        if args.launcher == 'npx':
            env['npm_config_yes'] = 'true'
            # Push checks use only the local tarball. Release checks resolve the
            # bare command from npm in an empty directory with a fresh cache.
            env['npm_config_cache'] = str(Path(work) / 'npm-cache')
            if tarball := env.get('ROUTE_NPM_TARBALL'):
                npm = 'npm.cmd' if os.name == 'nt' else 'npm'
                subprocess.run([npm, 'install', '--offline', '--ignore-scripts', '--no-audit',
                                '--no-fund', tarball], cwd=work, env=env, check=True, timeout=60)
        data = (Path(os.environ['LOCALAPPDATA']) / 'RouteForCodexCLI' if os.name == 'nt'
                else Path.home() / '.local/share/route-for-codex')
        if args.fresh and data.exists():
            raise RuntimeError('Expected a clean Route installation directory')
        result = subprocess.run(command, cwd=work, env=env, input='\n', capture_output=True,
                                text=True, errors='replace', timeout=900 if args.fresh else 240)
        output = result.stdout + result.stderr
        expected = ('OpenAI API key', 'Cancelled')
        if args.fresh:
            expected += ('Downloading the verified gateway',)
        else:
            expected += ('Route is already installed.',)
        if result.returncode == 0 or not all(message in output for message in expected):
            raise RuntimeError('The public install command did not reach and cancel the key prompt: '
                               + output[-1500:])
    print('The normal one-command install reached the key prompt. Cancellation made no API requests.')


if __name__ == '__main__':
    main()
