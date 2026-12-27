# 🌸 Hanami

Shares your commits from the Sakurahosting GitHub organization in the dev channel on
Discord, but only the ones you approve.

1. You push to any repository in the organization.
2. Hanami DMs you each of your commits: the message, a preview of the embed, and
   **Accept** and **Reject** buttons.
3. Accept posts the embed in the dev channel. Reject means it is never posted.

You are asked about each commit once, whichever branches it ends up on. Commits by
other people are ignored. Waiting commits and their buttons survive a restart.

Use `/clean` in the DM to delete Hanami's messages about commits you already handled.
Commits still waiting for your answer stay.

## Install

Needs Python 3.11 or newer. In PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -e .
Copy-Item .env.example .env
```

On Linux, use `.venv/bin/python` and `cp` instead.

Fill in `.env`; each setting is explained there. To generate a webhook secret:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

To copy IDs, turn on Developer Mode in Discord (Settings → Advanced), then right-click
yourself for `OWNER_ID` and the dev channel for `DEV_CHANNEL_ID`.

## Discord

1. Create an application at <https://discord.com/developers/applications>.
2. Under **Bot**, generate the token. No privileged intents are needed.
3. Under **OAuth2 → URL Generator**, pick the scope `bot` and the permissions
   View Channels, Send Messages and Embed Links.
4. Open the generated URL to add the bot to the server.
5. Allow direct messages from members of that server, or Hanami can't DM you.

## Run

From the project folder:

```powershell
.venv\Scripts\python -m hanami
```

GitHub must be able to reach Hanami over HTTPS. On a server, point a reverse proxy
(such as Caddy or nginx) at `127.0.0.1:8080`. `GET /health` answers `ok`.

## Host on Pterodactyl

Use the generic Python egg with Python 3.11 or newer. In the startup settings:

- **Git Repo Address:** `https://github.com/Sakurahosting/Hanami.git`, branch `main`
- **Auto Update:** `1`, so a restart picks up the latest code
- **App py file:** `app.py`
- **Requirements file:** `requirements.txt`
- **Git Username** and **Git Access Token:** only needed if the repository is private

Upload `.env` in the file manager, with `HOST=0.0.0.0` and `PORT` set to the server's
allocated port. Point an HTTPS reverse proxy at that port.

The panel shows the bot as running when it prints `Server marked as ready`, so the egg's
start configuration must have that as its `done` text.

## GitHub

In the organization's **Settings → Webhooks → Add webhook**:

- **Payload URL:** `https://your-domain/github`
- **Content type:** `application/json`
- **Secret:** the value of `GITHUB_WEBHOOK_SECRET`
- **Events:** just the push event

## A commit didn't show up?

Hanami recognizes your commits by GitHub username. If the email address in
`git config user.email` isn't linked to your GitHub account, GitHub doesn't know the
commit is yours, and Hanami logs that it skipped it. Add the address in GitHub's email
settings.

## Test

```powershell
.venv\Scripts\python -m unittest discover tests
```

## License

[MIT](LICENSE)
