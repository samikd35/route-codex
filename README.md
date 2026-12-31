# Route for Codex · API credits and your next coding turn

When OpenAI offered API credits with my ChatGPT subscription, my first thought was, **“Can I use those credits to keep coding in the Codex chat I already have open?”** That’s why I built Route.

Codex already accepts API keys. The tricky part is **which credits cover the work**. OpenAI lets eligible ChatGPT Pro and Business subscribers claim API credits for a linked API organization. Those credits don’t add to your signed-in Codex allowance. OpenAI also [excludes Codex usage through API keys](https://help.openai.com/en/articles/20001626-api-credits-benefit-for-eligible-chatgpt-subscriptions) from this benefit.

Route puts your API project next to ChatGPT in the model picker. Choose a **Route** model to send the next coding turn through your project using the Responses API. Switch back to ChatGPT in the same chat when you want to use your plan again.

> **Before you spend:** OpenAI decides whether a grant applies. We’ve verified that Route sends the request to your project. We haven’t verified that subscription credits pay for it. [Check your grant and usage](https://github.com/samikd35/route-codex/blob/main/docs/install.md#check-your-api-credits) before relying on it.

[Quickstart](#quickstart) · [Install without Node.js](https://github.com/samikd35/route-codex/blob/main/docs/install.md#install-without-nodejs-or-git) · [Troubleshooting](https://github.com/samikd35/route-codex/blob/main/docs/install.md#troubleshooting) · [How it works](https://github.com/samikd35/route-codex/blob/main/ARCHITECTURE.md) · [MIT license](https://github.com/samikd35/route-codex/blob/main/LICENSE)

> **Beta · macOS and Windows.** Start with Codex CLI. The [Desktop setup](#platform-support) is still in testing.

## Quickstart

You’ll need [Node.js with npm](https://nodejs.org/en/download) and an [OpenAI project key](https://platform.openai.com/api-keys) with billing enabled and access to a compatible GPT-6 or later model. Route checks which models your project and your installed Codex version support.

**Verifying a new key makes two billable model requests.** Enter the key only at the hidden prompt. Keep it out of shell commands, chat messages and screenshots.

### Install Route

Open your project folder in **Terminal on macOS** or **PowerShell on Windows** and run

```sh
npx route-for-codex
```

If npm asks to install [`route-for-codex`](https://www.npmjs.com/package/route-for-codex), enter `y`. Route installs the official Codex CLI if needed, then prompts for your key. The first install can take a few minutes.

[Inspect the downloads and checksums](https://github.com/samikd35/route-codex/blob/main/docs/install.md#what-gets-installed) · [Install now and connect later](https://github.com/samikd35/route-codex/blob/main/docs/install.md#install-now-connect-later)

### Connect your key

1. At **OpenAI API key**, paste your key and press Enter. The terminal hides what you type.
2. Route checks your available models. If it asks you to choose one, enter an ID from the list. Wait for **Ready to use Route**. Setup prints the model name to look for.
3. Accept **Open Codex** to start in this folder. If the installer exits, open a fresh terminal in your project and run `codex`.

### Choose a model and send your first message

In the **CLI**, type `/model` inside Codex. In **Desktop**, open the model picker in the chat. Follow the last line of setup to reopen your chat or start a new one.

| Example picker entry | Where the next turn goes |
| --- | --- |
| **Route 6.2 Sol** | Your OpenAI API project |
| **GPT-6.2 Sol** | Your existing ChatGPT account, when signed in |

**Already using ChatGPT?** Reopen an existing chat to switch between accounts. This requires Codex to save your ChatGPT sign-in in the active profile’s `auth.json`. If you only have a project key, start a new chat and leave ChatGPT signed out.

Select the **Route** entry printed by setup. Ask Codex to **“Explain what this project does in two sentences. Don’t change any files.”** A reply confirms the connection. Check billing separately. If you see both entries, switch to the model without the Route prefix and ask **“Which file should I read first?”** in the same chat.

Route runs locally and forwards your requests to OpenAI. When you switch accounts, earlier messages can travel with the next request.

## Everyday commands

Run these in a new terminal outside Codex. `route-for-codex status` prints `Connected.` when the local relay and gateway are ready. This checks local connectivity. It can’t tell you which credits apply.

| I want to… | Command |
| --- | --- |
| Finish setup or verify the connection | `route-for-codex onboard` |
| Check the connection | `route-for-codex status` |
| Restore a saved connection | `route-for-codex reconnect` |
| Change the project key | `route-for-codex replace` |
| Restore my Codex settings and keep the saved key | `route-for-codex disconnect` |
| Disconnect and delete the saved key from this device | `route-for-codex forget` |

Route uses the OS credential store and offers session-only access if storage is unavailable. If a Route turn hits a quota error, choose a model without the Route prefix to continue with ChatGPT when available. [Recover a connection or uninstall](https://github.com/samikd35/route-codex/blob/main/docs/install.md#troubleshooting)

## How Route works

Route reads the models available to your API key and adds compatible ones to the Codex picker with a **Route** prefix. A local gateway reads your selection on each turn. It sends Route requests through a local relay that supplies your project key. With a compatible ChatGPT sign-in, the original models keep using your existing connection.

[Request flow and credential storage](https://github.com/samikd35/route-codex/blob/main/ARCHITECTURE.md) · [Same-chat switching test](https://github.com/samikd35/route-codex/blob/main/docs/combined-picker-proof.md)

## Platform support

| Platform | Tested path | What still needs testing |
| --- | --- | --- |
| macOS | Apple Silicon and Intel terminal installs, native package, CLI coding | Interactive Codex Desktop setup and switching |
| Windows | PowerShell and `npx` installs, x64 desktop package and CLI setup on hosted runners | Interactive Windows 11 setup, restart and Desktop |
| Debian 13 | Development `.deb` build | Desktop integration, login recovery and Secret Service |

[Terminal installer checks](https://github.com/samikd35/route-codex/actions/runs/53023274412) · [Native builds and clean installs](https://github.com/samikd35/route-codex/actions/runs/53018648179) · [Test history](https://github.com/samikd35/route-codex/blob/main/docs/qualification.md)

## Contributing

[Build from source and run the tests](https://github.com/samikd35/route-codex/blob/main/CONTRIBUTING.md) · [Report a problem](https://github.com/samikd35/route-codex/issues/new) · [Explore the architecture](https://github.com/samikd35/route-codex/blob/main/ARCHITECTURE.md)

## License

Route is licensed under the [MIT License](https://github.com/samikd35/route-codex/blob/main/LICENSE), copyright 2026 Route contributors. The bundled Caddy relay carries the [Apache License 2.0](https://github.com/samikd35/route-codex/blob/main/route/bin/LICENSE).
