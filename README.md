# 🌸 Hanami

A self-hosted Discord bot that shares your GitHub commits in a channel, but only the
ones you approve. It works with an organization or with your own repositories.

1. You push to one of your repositories on GitHub.
2. Hanami DMs you each of your commits: the message, a preview of the embed, and
   **Accept** and **Reject** buttons.
3. Accept posts the embed in your channel. Reject means it is never posted.

You are asked about each commit once, whichever branches it ends up on. Commits by
other people are ignored. Waiting commits and their buttons survive a restart.

Use `/clean` in the DM to delete Hanami's messages about commits you already handled.
Commits still waiting for your answer stay.

Each copy of Hanami serves one person and one GitHub organization or account, so you run
your own. It was made for [Sakurahosting](https://sakurahosting.eu).

## Install

Needs Git and Python 3.11 or newer. In PowerShell:

```powershell
git clone https://github.com/Sakurahosting/Hanami.git
cd Hanami
python -m venv .venv
.venv\Scripts\python -m pip install -e .
Copy-Item .env.example .env
```

On Linux, use `.venv/bin/python` and `cp` instead.

Fill in `.env`; each setting is explained there. For repositories on your own account
instead of an organization, use your username for both `GITHUB_USERNAME` and
`GITHUB_ORG`.

To generate a webhook secret:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

To copy IDs, turn on Developer Mode in Discord (Settings → Advanced), then right-click
yourself for `OWNER_ID` and the channel to post in for `DEV_CHANNEL_ID`.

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

GitHub must be able to reach Hanami from the internet, preferably over HTTPS. Point one
of these at `http://127.0.0.1:8080`:

- **At home:** a tunnel such as Cloudflare Tunnel, so you don't have to open any ports
- **On a server:** a reverse proxy such as Caddy or nginx

To check it, open `https://your-domain/health`. It answers `ok`.

## Host on Pterodactyl

Fork this repository first, so that you decide when your bot gets new code. Then use the
generic Python egg with Python 3.11 or newer. In the startup settings:

- **Git Repo Address:** the address of your fork, branch `main`
- **Auto Update:** `1`, so a restart picks up the latest code from your fork
- **App py file:** `app.py`
- **Requirements file:** `requirements.txt`
- **Git Username** and **Git Access Token:** only needed if the repository is private

Upload `.env` in the file manager, with `HOST=0.0.0.0` and `PORT` set to the server's
allocated port. Point your tunnel or reverse proxy at that port.

The panel shows the bot as running when it prints `Server marked as ready`, so the egg's
start configuration must have that as its `done` text.

## GitHub

For an organization, open its **Settings → Webhooks → Add webhook**. One webhook covers
all its repositories. For your own account, add the webhook in the settings of each
repository you want to share from.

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
