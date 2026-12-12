# Steam Ping

A Discord bot that posts in a channel when a new game appears in a friend's public Steam library.

<img width="552" height="501" alt="image" src="https://github.com/user-attachments/assets/4feb1a1d-9cc7-4d5f-9f42-84fdb7f4f3e0" />

Steam does not send a "bought" event. The bot remembers the game list through the official Web API and compares it with the next snapshot. A purchase, a gift, and a free claim look the same: a new entry appears in the library. The first check stays quiet and only remembers what is already there.

If Game details on the profile are private, there is nothing to watch. DLC, soundtracks, and demos are not posted. A batch of dozens of games at once counts as the library being opened, and Discord is not flooded.

## Free setup

No website and no host. The program sits on your computer, asks Steam itself, and writes to a Discord channel. The panel at `http://127.0.0.1:8741` opens only in your browser. Leave it off the internet: notifications do not use it.

While the program window is closed or the computer is asleep, checks stop.

### What you need

- Python 3.11 or newer.
- An ordinary Steam account. A limited account does not get an API key.
- A Discord server where you can create a webhook in the channel you want.
- Game details set to Public on the friend's profile. A private library is empty to the program.

A webhook is a password for the channel. Do not send it to people, paste it into chat, or commit it to git.

### 1. Install Python

Download the installer from [python.org/downloads](https://www.python.org/downloads/).

On Windows, check **Add python.exe to PATH** in the installer.

### 2. Open the project folder

Run every command below in the folder that contains `requirements.txt` and `.env.example`.

### 3. Install dependencies

Windows:

```bat
py -3 -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
```

macOS and Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### 4. Steam key

Open [steamcommunity.com/dev/apikey](https://steamcommunity.com/dev/apikey) while logged in to Steam.

In the domain field, write `localhost`. Copy the key into `.env`:

```env
STEAM_API_KEY=your_key_here
```

### 5. Discord webhook

In the channel: **Edit Channel → Integrations → Webhooks → New Webhook → Copy Webhook URL**.

Paste the URL into `.env`:

```env
DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/...
```

A Discord bot and a bot token are not required for this path.

### 6. Friend's profile

The friend opens profile privacy in Steam and sets **Game details** to Public.

Put their link in `.env`. Several friends go on one line, separated by commas.

```env
WATCH_STEAM_IDS=https://steamcommunity.com/id/nickname
```

A vanity name or a SteamID64 also works.

### 7. Start

Windows, in the same folder, with `.venv` activated:

```bat
python -m app
```

macOS and Linux:

```bash
python -m app
```

Leave the window open.

Panel, if you want to look at it: [http://127.0.0.1:8741](http://127.0.0.1:8741). You can leave it closed.

### 8. Check that it works

One message arrives in the Discord channel right away: auto-send is on. That message only checks the connection.

The first comparison only remembers games already in the friend's library and does not post about them. A card goes out on its own when a new game appears. The pause between checks is 10 minutes (`POLL_INTERVAL_SECONDS=600` in `.env`, minimum 60).

The **Show example** button only draws a card on the panel. It does not write to Discord. A live profile is checked in the background.

The shortest path is `STEAM_API_KEY`, `WATCH_STEAM_IDS`, and `DISCORD_WEBHOOK_URL`. You can also paste the webhook into the Auto-send block on the panel, without a restart. The process has to stay running. The `/watch` and `/channel` commands are only needed when you use the bot in place of a webhook.

### Keep the computer awake

Windows: Settings → System → Power. The screen can turn off. Turn sleep off while the program is running.

Close the terminal and notifications stop. Start `python -m app` again from the project folder with `.venv` activated.

The `.env` file and the `data` folder with remembered libraries have to stay in place. If you delete `data`, the first check goes quiet again and remembers the current games from scratch.

On your own machine, systemd or a session that does not sleep will do.

### What counts as a purchase

The channel gets one fact: a game appeared in the public library that was not in the previous snapshot. A gift and a free claim look the same. DLC, soundtracks, and demos are not sent. The API has no purchase date.

Checks:

```bash
pytest
```

## What goes in `.env`

| Variable | Purpose |
| --- | --- |
| `STEAM_API_KEY` | Key from [steamcommunity.com/dev/apikey](https://steamcommunity.com/dev/apikey) |
| `DISCORD_TOKEN` | Bot token from the [Discord developer portal](https://discord.com/developers/applications) |
| `DISCORD_GUILD_ID` | Server id, so commands show up at once. This server keeps its list in the main database. Every other server gets a file under `data/guilds/` |
| `WATCH_STEAM_IDS` | Links, vanity names, or SteamID64 values, separated by commas |
| `NOTIFY_CHANNEL_ID` | Channel, if you do not want to pick it with `/channel` |
| `DISCORD_WEBHOOK_URL` | Channel webhook. Together with the friend list, this turns auto-send on |
| `POLL_INTERVAL_SECONDS` | Pause between checks. Default 600, minimum 60 |
| `DEMO_MODE` | `auto` leaves the example on until both keys are set |

Privileged Discord intents are not required. The invite needs the `bot` and `applications.commands` scopes, plus permission to send messages and embed links. The invite link appears on the panel once the token is in place.

Commands are visible to people who can manage the server. Each server has its own profile list and library snapshots: `/watch` on one server is not visible on another, and a notification goes only to that server's channel.

- `/watch` - start watching a profile
- `/unwatch` - remove a profile
- `/list` - who is on the list
- `/channel` - post in this channel
- `/check` - compare libraries now
- `/status` - key, channel, interval
- `/test` - a test message. It does not mean a purchase

The process has to keep running. Close the terminal and checks stop.

## Limits

- Each Discord server has its own database file. There is no shared profile list across servers.
- The API has no purchase date. The only fact is that this game was not in the previous snapshot.
- A refund, and the same game showing up again, are not announced a second time.
- A short or suddenly huge Steam response does not turn into a pile of notifications.
- The Steam key and the Discord token stay in `.env` and are not shown on the panel.
