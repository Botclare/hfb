<div align="center">

<h2>YukkiMusic</h2>

<b>Telegram Group Calls Streaming Bot</b><br>
Supports YouTube links &amp; playlists, Telegram media files, and M3U8 streams.

<a href="../LICENSE">
    <img src="https://img.shields.io/badge/License-MIT-blue?style=for-the-badge" alt="License"/>
</a>
<a href="https://www.python.org/">
    <img src="https://img.shields.io/badge/Written%20in-Python-blue?style=for-the-badge&logo=python" alt="Python"/>
</a>
<a href="../Dockerfile">
    <img src="https://img.shields.io/badge/Docker-Ready-2496ED?style=for-the-badge&logo=docker&logoColor=white" alt="Docker"/>
</a>
<br><br>

<img src="anonx.jpg" width="720" height="auto" alt="YukkiMusic">

<p>
YukkiMusic lets you stream high-quality, low-latency audio and video into Telegram group video chats.<br>
Built with Python, Pyrogram, and Py-TgCalls, and ready for Docker, VPS, or Heroku deployment.
</p>

</div>

<hr>

<h2>🔥 Features</h2>

- 🎧 Low-latency audio &amp; video streaming in <b>Telegram group video chats</b>
- 🌐 Supports <b>YouTube</b> (search, tracks, shorts, playlists), <b>Telegram media</b>, and <b>M3U8</b> links
- ⚡ Queue management with force-play, loop, seek, and YouTube <b>Autoplay</b>
- 💾 Optional <b>Telegram channel song cache</b> (`STORAGE_ID` / `SONGS_MONGO_URL`) for faster repeat plays
- 🎨 Styled inline player controls, per-chat settings, and 14 built-in languages
- 🐳 Containerized setup with <b>Docker</b> (`python:3.13-slim`, `uv`, `deno`, and `ffmpeg` preconfigured)

<hr>

<h2>🐳 Docker Setup</h2>

<h3>✔️ Prerequisites</h3>

- <a href="https://docs.docker.com/get-docker/">Docker</a> installed on your host
- Environment variables from <a href="../sample.env">sample.env</a>

```bash
# 1. Clone the repository
git clone https://github.com/SenpaiLabs/YukkiMusic && cd YukkiMusic

# 2. Create and edit your .env file
cp sample.env .env
# Edit .env with your credentials

# 3. Build the Docker image
docker build -t yukkimusic .

# 4. Run the container
docker run -d --name yukkimusic --env-file .env --restart unless-stopped yukkimusic
```

> 📝 `.dockerignore` excludes local `.env` and `anony/cookies/*.txt` from the image. Set `COOKIES_URL` in `.env` (see [cookies guide](../anony/cookies/README.md)) or mount your cookies folder at runtime with `-v ./anony/cookies:/app/anony/cookies`.

<details>
    <summary>Useful Docker commands</summary>

```bash
# Follow live logs
docker logs -f yukkimusic

# Restart or stop the bot
docker restart yukkimusic
docker stop yukkimusic

# Rebuild and restart after pulling updates
git pull && docker build -t yukkimusic . && docker rm -f yukkimusic && docker run -d --name yukkimusic --env-file .env --restart unless-stopped yukkimusic
```

</details>

<hr>

<h2>☁️ Manual Deployment</h2>

<h3>✔️ Prerequisites</h3>

- <a href="https://www.python.org">Python 3.11+</a> installed
- <a href="https://deno.com/">deno</a> &amp; <a href="https://ffmpeg.org/">ffmpeg</a> available in `PATH`
- Required variables configured in <a href="../sample.env">sample.env</a>

<details>
    <summary>
        <h3>Linux / macOS (VPS / Local)</h3>
    </summary>

<h4>⚡ Quick Interactive Setup (Ubuntu / Debian)</h4>

```bash
git clone https://github.com/SenpaiLabs/YukkiMusic && cd YukkiMusic
bash setup
bash start
```

<h4>🛠️ Manual Setup</h4>

```bash
git clone https://github.com/SenpaiLabs/YukkiMusic && cd YukkiMusic

# Install uv
curl -Ls https://astral.sh/uv/install.sh | sh
export PATH="$HOME/.local/bin:$PATH"

# Install dependencies
uv sync --frozen

# Create and configure .env
cp sample.env .env
# Edit .env with your credentials

# Start the bot
bash start
```

</details>

<details>
    <summary>
        <h3>Windows (PowerShell)</h3>
    </summary>

```powershell
git clone https://github.com/SenpaiLabs/YukkiMusic; cd YukkiMusic

# Install uv
irm https://astral.sh/uv/install.ps1 | iex

# Install dependencies
uv sync --frozen

# Create and configure .env
Copy-Item sample.env .env
# Edit .env with your credentials

# Start the bot
uv run python3 -m anony
```

> ⭐ Or use Git Bash / WSL to run `bash start`.

</details>

<details>
    <summary>
        <h3>Deploy to Heroku</h3>
    </summary>

Click the button below to deploy using `app.json` (container stack):<br><br>
<a href="https://dashboard.heroku.com/new?template=https://github.com/SenpaiLabs/YukkiMusic">
    <img src="https://img.shields.io/badge/Deploy%20On%20Heroku-black?style=for-the-badge&logo=heroku" alt="Deploy to Heroku"/>
</a>

</details>

<hr>

<h2>⚙️ Configuration</h2>

Edit `.env` (or pass the variables directly to Docker / your host environment):

<details>
    <summary>Required &amp; optional .env variables</summary>

```env
# Required
API_ID=123456
API_HASH=abcdef1234567890
BOT_TOKEN=123456:ABC-DEF
OWNER_ID=123456789
LOGGER_ID=-1001234567890
MONGO_URL=mongodb+srv://...
SESSION=BQgfh...AA

# Optional: Telegram channel song cache
STORAGE_ID=-1001234567890
SONGS_MONGO_URL=mongodb+srv://...
```

- `STORAGE_ID`: Private channel ID where the bot caches downloaded songs (bot must be admin; leave empty to disable).
- `SONGS_MONGO_URL`: Optional separate MongoDB URL for the song cache (`AnonSongCache.song_cache`); defaults to `MONGO_URL`.
- Check <a href="../config.py">config.py</a> for all additional options (`DURATION_LIMIT`, `QUEUE_LIMIT`, `PLAYLIST_LIMIT`, `COOKIES_URL`, `SESSION2`, `SESSION3`, `THUMB_GEN`, `VIDEO_PLAY`, etc.).

</details>

<hr>

<h2>🧐 Usage</h2>

1. Add the bot to your Telegram supergroup.
2. Promote it to <b>admin</b> with invite users permission.
3. Control playback with chat commands:

<details>
    <summary>Commands overview</summary>

```text
/play [query or link]     -> Play audio in video chat (supports reply to media & M3U8)
/vplay [query or link]    -> Play video in video chat
/playforce | /vplayforce  -> Force play immediately (admins)
/pause                    -> Pause playback
/resume                   -> Resume playback
/skip | /next             -> Skip to next track
/stop | /end              -> Stop playback and clear queue
/seek | /seekback [sec]   -> Seek forward or backward (min 10s)
/queue | /playing         -> Show current queue
/loop [1-10 | off]        -> Loop the active track (0 or off to disable)
/autoplay [on | off]      -> Toggle YouTube autoplay
/settings | /playmode     -> Manage group play mode, delete & language
/lang                     -> Change group language
/ping | /stats            -> Check bot latency and stats
```

</details>

<hr>

<h2>❤️ Contributing</h2>

Contributions are welcome!

1. Fork the repository.
2. Create your branch: `git checkout -b feature/new`.
3. Commit changes: `git commit -m "feat: add new feature"`.
4. Push: `git push origin feature/new`.
5. Open a Pull Request.

<hr>

<h2>🗒️ License</h2>

This project is licensed under the <b>MIT License</b> — see <a href="../LICENSE">LICENSE</a> for details.

<hr>

<h2>🤞 Updates and support</h2>

- <a href="https://t.me/Senpai_Updates">Updates channel</a>
- <a href="https://t.me/THE_DRAGON_SUPPORT">Support group</a>

<hr>

<h2>👀 Acknowledgements</h2>

- Based on <a href="https://github.com/AnonymousX1025/AnonXMusic">AnonXMusic</a> by <a href="https://github.com/AnonymousX1025">@AnonymousX1025</a>.
- Thanks to all open-source contributors.

<hr>

<div align="center">

⭐ Enjoying the tunes? <b>Star the repo</b> — feedback keeps the rhythm going!

</div>
