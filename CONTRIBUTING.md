# Contributing to Route

[User setup](README.md#quickstart) · [Architecture](ARCHITECTURE.md) · [Open issues](https://github.com/samikd35/route-codex/issues)

## Build and test from source

Source builds use Python 3.11+ with Tk (3.13+ on Windows), a Codex CLI with `codex debug models --bundled`, and Homebrew on Apple Silicon macOS or Go on other build hosts.

```sh
git clone https://github.com/samikd35/route-codex.git
cd route-codex
python3 tools/install.py
.venv/bin/python -m unittest discover -v
```

On Windows, use `py -3.13 tools\install.py`. Add `--connect` to run interactive setup. On macOS, `--from-go` builds the relay when the Homebrew bottle is unavailable. Keep the checkout in place so Codex can launch its helpers. The automated suite uses disposable profiles and fixture credentials.

<details>
<summary>Build a native development package</summary>

Build on the target OS. The macOS package contains Route.app and a login agent, the Windows per-user installer adds Start menu and login shortcuts, and the Debian package adds an application entry and a terminal command.

```sh
.venv/bin/python -m pip install 'pyinstaller>=6.12,<7'
.venv/bin/python tools/package.py
```

To build the Debian package in a container, run the following command.

```sh
docker buildx build --output type=local,dest=dist -f tools/linux.Dockerfile .
```

</details>

Read the [architecture](ARCHITECTURE.md), [combined model picker proof](docs/combined-picker-proof.md), [API-key-only image example](docs/api-key-only-images.md), and [release checks](docs/qualification.md) for implementation details and reproducible tests.

## Report a problem

[Open an issue](https://github.com/samikd35/route-codex/issues/new) with your OS and CPU, the Route revision, the output of `codex --version`, and whether you used the CLI or Desktop. Include the installer you ran, the last step that worked, and what you expected to happen next. For a picker issue, say whether you started a new chat or reopened an existing one.

Remove API keys, authorization headers, personal paths and private conversation content. Keep credential files and raw logs off the public issue tracker.
