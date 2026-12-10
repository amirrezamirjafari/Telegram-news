# Telegram News Analysis Bot

A private Telegram news collector that filters configured channels for financial
news, removes repeat stories, and delivers raw news followed by a separate
Qwen analysis.

## How it works

- `collector.py` uses a Telegram user-account session (Telethon) to read channel
  posts. Telegram Bot API alone cannot read arbitrary channels.
- `/start` subscribes the owner to automatic delivery and displays the command
  menu. Use `/latest` for important news from the last 48 hours by default,
  `/channels` to list sources, `/addchannel @name` to add a source,
  `/removechannel @name` (or its menu) to remove one, and `/unsubscribe` to
  stop automatic delivery.
- All collected posts are archived in SQLite. Financial relevance is tagged;
  near-identical financial posts are linked to the earlier story and not sent
  for repeat analysis. Similarity matching also compares all digit runs, so
  otherwise similar stories with different prices, percentages, or quantities
  are not incorrectly treated as duplicates.
- Financially relevant posts are checked by Qwen for channel promotions before
  delivery. Promotional posts are archived but not sent or listed by `/latest`.
  Persian posts are delivered without analysis; other relevant posts are sent
  raw first, followed by Qwen's impact ranking and market analysis.
- `MIN_IMPACT_SCORE` controls the minimum score for analysis delivery and
  `/latest`. Gemini is used as a fallback if Qwen fails; when Qwen's score is
  near the threshold, Gemini cross-checks it and both scores are averaged.
  Temporary rate-limit and network errors are retried with exponential
  backoff; long waits are scheduled without blocking collection. Failed
  analyses are retried up to five times, including across collector restarts.
- On startup, the collector catches up on posts from previously populated
  channels from the last `CATCHUP_MINUTES` (60 by default). A fresh database or
  a channel with no archived posts is kept quiet on its first pass.
- `/latest` uses `LATEST_WINDOW_HOURS` (48 by default). `RETENTION_DAYS`
  controls SQLite cleanup (30 by default; values below 14 are raised to 14).
- One user session can read public channels it has subscribed to, and private
  channels it is allowed to join.

## Setup

1. Create a Telegram application at https://my.telegram.org/apps.
2. Copy `.env.example` to `.env`.
3. Set `BOT_TOKEN`, `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`,
   `TELEGRAM_PHONE`, `OWNER_ID`, and `CHANNELS`.
4. Set `MODEL_API_KEY` to your ManageIT API key in `.env`. The default endpoint
   is `https://ai.manageit.dev/api/v1` and the default model is
   `manageit/qwen3.8-27b`; override them with `MODEL_API_BASE_URL` and
   `MODEL_NAME` if needed. The collector still archives and delivers relevant
   raw posts when the key is absent; it records and reports that analysis
   could not be completed.
5. Install dependencies:

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

6. Generate a Telethon StringSession with `python login.py`. The command prints
   a `TELEGRAM_SESSION=...` value; copy it to `.env` locally or to Railway's
   environment variables. The session string is a secret and must not be
   committed. `login.py` does not create a `.session` file.

7. Run the bot and collector in separate terminals:

   ```bash
   python bot.py
   python collector.py
   ```

The default channels are `@forexnews`, `@bloomberg`, `@fundcho`, `@Utofx`,
and `@iamusd`. Override them with a comma-separated `CHANNELS` value.

By default, the SQLite database is `news.db` beside the application. Set
`DB_PATH` to an appropriate persistent location. On Railway, attach a Volume
and point `DB_PATH` to its mount path; without this, the database is lost on
redeploy. The bot and collector log the resolved database path and warn when
Railway is detected without an explicit `DB_PATH`.

Keep `.env`, `*.session`, and `news.db` private and untracked.

Qwen analysis is informational and probabilistic, not a guaranteed market
prediction or personalized investment advice. API errors are recorded against
the post and do not stop collection.

## Configuration

The `.env.example` file lists all supported settings. In particular,
`GEMINI_MIN_INTERVAL_SECONDS` sets the minimum interval between Gemini
requests, `GEMINI_BORDERLINE_RANGE` sets the score distance around
`MIN_IMPACT_SCORE` that triggers a cross-check, `CATCHUP_MINUTES` controls
startup delivery, `LATEST_WINDOW_HOURS` controls `/latest`, and
`RETENTION_DAYS` controls post retention.

## Tests

Run the unit tests from the repository root:

```bash
PYTHONPATH=. python -m unittest discover -s tests
```
