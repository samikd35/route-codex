# Install Route for Codex

[Quickstart](../README.md#quickstart) · [Connect your key](../README.md#connect-your-key) · [Troubleshooting](#troubleshooting)

The terminal installer runs under your user account on macOS or Windows. It installs Route, adds the official Codex CLI if needed, and registers a login task to resume a saved connection. It leaves the operating system’s `route` command available.

## Check your API credits

If your subscription came with an API credit offer, check the grant before entering a key. Route setup makes two billable model requests when verifying a new key.

1. **Find the grant.** In the [OpenAI API platform](https://platform.openai.com/settings/organization/billing/overview), select the organization linked to your ChatGPT plan. Open **Billing → Credit grants** and check the balance and expiry date.
2. **Match the project.** Use a key from a project in that organization. A ChatGPT sign-in alone doesn’t select an API project. A key identifies the project. OpenAI determines which charges qualify for the grant.
3. **Check the cost.** After setup, filter [API usage](https://platform.openai.com/usage) by project and time. Compare the recorded activity with the grant balance and actual charges. A usage entry by itself doesn’t establish that a grant paid for it.

OpenAI lists Responses API usage as eligible and explicitly excludes Codex usage through API keys. Route sends coding requests through the Responses API, and OpenAI hasn’t confirmed how it classifies Route turns for this benefit. Budget for API charges. [Eligibility and exclusions](https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions)

## Install now, connect later

With Node.js and npm, run this from Terminal or PowerShell. The installer stops before asking for a key.

```sh
npx route-for-codex --install-only
```

Open a fresh terminal in your project directory and run:

```sh
route-for-codex onboard
```

[Continue with the private key prompt](../README.md#connect-your-key). For installation details, add `--verbose` to the installer command.

## Install without Node.js or Git

Choose the block for your operating system. Each downloads the installer to a temporary file, checks its SHA-256, and runs it in your terminal so you can enter your key privately.

**macOS Terminal**

```sh
(
  set -e
  file="$(mktemp)"
  trap 'rm -f "$file"' EXIT
  curl -fsSL 'https://raw.githubusercontent.com/samikd35/route-codex/4cd945221a49e9c530a26d4e51688e1bd5c5d9c4/install.sh' -o "$file"
  printf '%s  %s\n' '61bdec69374346a3f0c7b613d58aff33a86cb2ed0db9c4f699c070c9584dcc65' "$file" | shasum -a 256 -c -
  /bin/bash "$file"
)
```

**Windows PowerShell**

```powershell
$file = Join-Path ([IO.Path]::GetTempPath()) ("route-" + [guid]::NewGuid() + ".ps1")
try {
    Invoke-WebRequest -UseBasicParsing 'https://raw.githubusercontent.com/samikd35/route-codex/4cd945221a49e9c530a26d4e51688e1bd5c5d9c4/install.ps1' -OutFile $file -ErrorAction Stop
    if ((Get-FileHash $file -Algorithm SHA256).Hash -ne '078e681c1e8b47542b52d5a93aa8ecc87e0a51f35f5dd074c07364479d7389cf') {
        throw 'Installer checksum mismatch'
    }
    & $file
} finally {
    Remove-Item -LiteralPath $file -ErrorAction SilentlyContinue
}
```

To install only, pass `--install-only` to the downloaded macOS script or `-InstallOnly` to the Windows script.

[Continue with the private key prompt](../README.md#connect-your-key).

## What gets installed

The [npm package](https://www.npmjs.com/package/route-for-codex) includes the macOS and Windows installers. To pin the beta, run `npx route-for-codex@0.1.0-beta.1`. The [launcher at 4cd9452](https://github.com/samikd35/route-codex/commit/4cd945221a49e9c530a26d4e51688e1bd5c5d9c4) checks the [source archive at 259e1fe](https://github.com/samikd35/route-codex/commit/259e1fec44aca198bc0db9f22f542e9c7b7a3efa) against SHA-256 `d1f90a98256206ac74728777e107d545d5f5d3e31cd20333385215aa9c28969f`. The [gateway workflow](https://github.com/samikd35/route-codex/actions/runs/53017073640) builds and verifies the four platform binaries. To update, rerun the [current Quickstart command](../README.md#install-route).

| System | Command directory | Login entry |
| --- | --- | --- |
| macOS | `~/.local/share/route-for-codex/bin` | `~/Library/LaunchAgents/local.route.login.plist` |
| Windows | `%LOCALAPPDATA%\RouteForCodexCLI\bin` | `%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup\Route Login.cmd` |

Route stores a saved key in the OS credential store. If the store is unavailable, you can choose session-only use. Disconnecting ends that session. Route also changes the active Codex profile’s provider settings and starts a local gateway. The gateway forwards requests to the account you select. [How credentials and requests move](../ARCHITECTURE.md)

`CODEX_HOME` selects the Codex profile and `ROUTE_HOME` selects Route’s local state. They share the OS account’s credential store. Use a separate OS account for isolated credential testing.

## Check your installation

Open a new terminal and run:

```sh
route-for-codex status
codex --version
```

An install-only setup starts at `Disconnected.`. After onboarding, look for `Connected.` and the Codex version. In Codex, open `/model` to confirm the Route entry. You can check status without sending a paid prompt.

### How long should the first install take?

Allow several minutes on a new Mac. The installer downloads the runtime, Route source, local relay, verified gateway and Python dependencies. It reuses Python 3.13 when available, otherwise it downloads an isolated copy. If Codex is missing, its download comes last. There’s no need to install Go to use this pinned build.

## Troubleshooting

If setup stalls at **Downloading the installer runtime**, check that your network allows GitHub release downloads. Run the command again with `--verbose` for details. If your npm registry doesn’t carry the package, use the [direct scripts](#install-without-nodejs-or-git) above.

| What you see | What to do |
| --- | --- |
| Command not found after installation | Open a new terminal so it picks up the updated PATH. If the installer ran with `--install-only`, run `route-for-codex onboard`. |
| Setup stops while checking Codex | Run `codex --version` and `codex debug models --bundled`. If either fails, repair or update Codex. Run `route-for-codex onboard` again. |
| OpenAI rejects the key or project permissions | Check the project, key permissions and available models. Enter a corrected key at the prompt. Use `route-for-codex replace` for an existing connection. |
| No compatible model appears | Route needs a GPT-6 or later model that both your API project and the installed Codex client support. Check the project’s model access and update Codex. |
| Setup finished but the picker has no Route entries | Run `route-for-codex status`. If the gateway is unavailable, run `route-for-codex reconnect`. Reopen the chat or start one in the profile you configured. |
| The API project is out of credit | In a combined picker, select an ordinary model for the next turn. With only a key, restore project credit or replace the key. |

### Where did my chat go?

Check that you opened the same project and Codex profile. Route can reuse an existing ChatGPT conversation when Codex stores its sign-in in that profile’s `auth.json`. If setup asks you to start a new chat, leave the original chat in place. You can use `route-for-codex disconnect` to restore your previous settings. Never send anyone your `auth.json` file.

## Disconnect or remove Route

Run `route-for-codex disconnect` to restore Codex settings and keep a saved key for later. Run `route-for-codex forget` to restore settings and delete the saved credential. Do this **before** removing the launcher or its files. Reopen Codex to pick up restored settings.

For the terminal installation, remove the login entry and installation folder (the parent of the command directory) listed above if you want to uninstall. Check whether you still need the Codex CLI in that directory first. Keep your Codex profile and chat history.
