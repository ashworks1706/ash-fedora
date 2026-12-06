# Security

## What is exposed

Everything remote is reachable **only from devices signed in to your Tailscale account**,
with one deliberate exception:

| Exposure | Who can reach it |
|---|---|
| Dashboard, VS Code, web terminal, Moonlight Web, ExcaliDash (`https://<host>.ts.net[:port]`) | your Tailscale devices |
| The laptop's camera, mic and speakers (dashboard Laptop panel) | your Tailscale identity only; a red notice shows on the laptop while camera or mic is live, and each use is logged |
| Sunshine / Moonlight ports | Tailscale only; the firewall rejects them on other networks |
| SSH | Tailscale SSH, authenticated by your Tailscale identity |
| `demo PORT` (`:8443`) | **anyone with the link**, only while the command runs |
| Apps made with `box run` (`:8200`–`:8299`) | your Tailscale devices; each app does its own login, if any |

Inside the tailnet, the dashboard API and web terminal also require the owner's
Tailscale identity (the `Tailscale-User-Login` header set by `tailscale serve`), and
state-changing requests must come from the dashboard or terminal pages themselves.
Camera and mic streams also refuse requests from other sites (`Sec-Fetch-Site`),
so another web page can't turn them on. code-server keeps its own password. Everything listens on `127.0.0.1` behind `tailscale serve`.

The API can only start/stop a fixed list of services, plus the apps made with `box run`.

**Programs on the laptop count as you.** A request from the laptop to its own tailnet address
(`https://<host>.ts.net/api/...`) gets your Tailscale identity, so any program or container with
network access can use the dashboard API, including the camera and the mic. That is why box
sandboxes, which run code from agents, have no network by default, and with `--internet` reach
public websites only, through the `box-egress` proxy, which refuses the laptop, the tailnet and the
home network. Run only trusted images with `box run` (they have normal network access).

Note: the web terminal and code-server give a full shell to whoever passes those checks,
so treat your Tailscale account like an SSH key.

## Secrets and this repo

Never committed: code-server's password, the iPad Sunshine's web login (`webui.env`) (a template is committed; each install
generates one), Sunshine's credentials and pairings, Moonlight Web's user database,
Google Calendar OAuth files, GitHub tokens, SSH keys.

`scripts/sync-from-system.sh` runs `scripts/check-secrets.sh`, which fails on:

- common key formats (GitHub, Google, OpenAI/Anthropic, AWS, Slack, npm, private keys)
- `password:` values and OAuth `client_secret` / `refresh_token` fields
- known-sensitive file names (`token.json`, `credentials.json`, `*.pem`, …)
- exact strings you list in `local.secrets` (gitignored), e.g. your real passwords

Run it by hand any time: `./scripts/check-secrets.sh`.

## Reporting

If you find a credential or sensitive value in this repo, don't open a public issue
with it; report privately with the value redacted.
