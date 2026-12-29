import importlib.util
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import unittest
import venv


class InstallTest(unittest.TestCase):
    def test_retry_seeds_missing_pip_before_bundling(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            env = root / '.venv'
            venv.create(env, with_pip=False, symlinks=os.name != 'nt')
            tools = root / 'tools'
            tools.mkdir()
            installer = tools / 'install.py'
            shutil.copyfile(Path(__file__).resolve().parents[1] / 'tools/install.py', installer)
            # The bundle step runs in the target venv. Stop there to avoid any network or setup.
            (tools / 'bundle.py').write_text(
                'import pip, sys\nfrom pathlib import Path\n'
                'assert Path(pip.__file__).resolve().is_relative_to(Path(sys.prefix).resolve())\n'
                'sys.exit(39)\n'
            )
            for needs_pip in (True, False):
                result = subprocess.run([sys.executable, str(installer)], capture_output=True, text=True)
                self.assertEqual(result.returncode, 39, result.stderr)
                self.assertEqual('Setting up pip' in result.stdout, needs_pip)

    def test_login_entry_invokes_the_stable_launcher(self):
        module = load_install_cli()
        launcher = '/opt/route/bin/route-for-codex'
        home = Path('/tmp/route-home')
        expected = {
            'darwin': home / 'Library/LaunchAgents/local.route.login.plist',
            'win32': home / 'Microsoft/Windows/Start Menu/Programs/Startup/Route Login.cmd',
            'linux': home / '.config/autostart/route-codex.desktop',
        }
        for system, path in expected.items():
            actual, payload = module.login_entry(launcher, system, home)
            self.assertEqual(actual, path)
            text = payload.decode()
            self.assertIn(launcher, text)
            self.assertIn('login', text)
        plist = plistlib.loads(module.login_entry(launcher, 'darwin', home)[1])
        self.assertEqual(plist['ProgramArguments'], [launcher, 'login'])
        self.assertTrue(plist['RunAtLoad'])
        quoted = module.login_entry('/opt/my route/bin/route-for-codex', 'linux', home)[1].decode()
        self.assertIn("Exec='/opt/my route/bin/route-for-codex' login\n", quoted)

    def test_install_login_writes_the_entry_without_enabling_it(self):
        module = load_install_cli()
        with tempfile.TemporaryDirectory() as temp:
            home = Path(temp)
            launcher = home / 'bin' / 'route-for-codex'
            launcher.parent.mkdir()
            launcher.write_text('#!/bin/sh\n')
            path = module.install_login(launcher, home=home, enable=False)
            self.assertTrue(path.is_file())
            self.assertIn(str(launcher), path.read_text())


def load_install_cli():
    path = Path(__file__).resolve().parents[1] / 'tools/install_cli.py'
    spec = importlib.util.spec_from_file_location('route_install_cli', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module
