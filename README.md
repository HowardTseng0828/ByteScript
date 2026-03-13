# Discord 音樂機器人（Slash Commands、模組化 Python）

這是一個使用 `discord.py` 的模組化 Discord 音樂機器人，採用 Slash 指令操作。

功能包含：
- 播放 YouTube / SoundCloud
- 支援 Spotify 單曲、專輯、播放清單連結（會自動解析成可播放來源）
- 支援播放清單佇列
- 按鈕控制：`上一首`、`播放/暫停`、`下一首`、`停止`
- 豐富 embed 顯示：
  - 音樂封面與縮圖
  - 點歌的 Discord 使用者
  - 來源、時長、佇列資訊

## 專案結構

```text
.
|-- bot.py                     # 啟動入口
|-- src/
|   |-- bot.py                 # Bot 初始化與 Slash 指令同步
|   |-- config.py              # 環境變數與設定
|   |-- cogs/
|   |   `-- music.py           # Slash 指令
|   |-- models/
|   |   `-- track.py           # Track 資料模型
|   |-- services/
|   |   |-- extractor.py       # yt-dlp 來源解析
|   |   |-- spotify.py         # Spotify URL 解析
|   |   `-- player.py          # 佇列與播放邏輯
|   `-- ui/
|       |-- embeds.py          # Embed 組裝
|       `-- music_controls.py  # 按鈕互動
`-- requirements.txt
```

## 需求

- Python 3.10+
- FFmpeg（需可由系統 PATH 直接呼叫）
- 建議安裝 Node.js LTS（讓 yt-dlp 解析 YouTube 更穩定）
- Discord Bot Token
- Spotify Client ID / Secret（僅在要播放 Spotify 連結時需要）

## 安裝

```bash
pip install -r requirements.txt
```

將 `.env.example` 複製為 `.env`，並填入你的設定：

```env
DISCORD_TOKEN=你的_discord_bot_token
MAX_PLAYLIST_TRACKS=100
SYNC_GUILD_ID=
YTDLP_JS_RUNTIMES=node,deno
SPOTIFY_CLIENT_ID=你的_spotify_client_id
SPOTIFY_CLIENT_SECRET=你的_spotify_client_secret
```

## Discord Portal 設定

在機器人設定中：
- 依伺服器政策決定是否開啟 `SERVER MEMBERS INTENT`
- Slash 指令與語音播放使用預設 intents 即可

機器人權限至少建議包含：
- `Send Messages`
- `Embed Links`
- `Read Message History`
- `Connect`
- `Speak`

## 啟動

```bash
python bot.py
```

## Slash 指令

- `/加入`
- `/播放 query:<歌曲或連結>`
- `/佇列`
- `/下一首`
- `/上一首`
- `/暫停`
- `/繼續`
- `/停止`
- `/離開`

## 備註

- Spotify 不提供公開直接串流，機器人會用 Spotify 的歌曲資訊去解析可播放來源。
- 若你發現 Slash 指令出現較慢，可設定 `SYNC_GUILD_ID` 為測試伺服器 ID 加速同步。
- 若你看到 `No supported JavaScript runtime`，請安裝 Node.js，並確認 `YTDLP_JS_RUNTIMES` 包含 `node`。
