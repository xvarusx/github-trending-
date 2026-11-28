# GitHub Trending → Telegram (n8n workflow)

An [n8n](https://n8n.io) workflow that runs every Monday at 08:00, finds the
10 most-starred GitHub repositories created during the previous 7 days,
formats them into a short digest, and sends it to a Telegram chat.

## What it does

The workflow is a single straight pipeline of four nodes:

1. **Weekly Schedule (Mon 08:00)** — `n8n-nodes-base.scheduleTrigger` starts
   the workflow once a week, every Monday at 08:00 (in the n8n instance's
   timezone).
2. **Search Trending GitHub Repos** — `n8n-nodes-base.httpRequest` calls the
   [GitHub Search repositories API](https://docs.github.com/en/rest/search/search#search-repositories)
   with:
   - `q=created:>={{ $now.minus(7, "days").toFormat("yyyy-MM-dd") }}`
   - `sort=stars`, `order=desc`, `per_page=10`
   - Response format: JSON
3. **Format Telegram Digest** — `n8n-nodes-base.code` (JavaScript) turns the
   API response into a plain-text message titled `🚀 Top 10 Trending GitHub
   Projects`. Each of the 10 entries contains its rank, `owner/repo`, star
   count, a 160-character description, and the repository URL.
4. **Send Weekly Digest** — `n8n-nodes-base.telegram` sends the message to the
   configured Telegram chat through a Telegram bot.

Example digest:

```text
🚀 Top 10 Trending GitHub Projects

1. owner/repo ⭐1234
A short description of the project...
https://github.com/owner/repo

2. ...
```

## Repository contents

| File | Description |
| --- | --- |
| `ai-news.json` | The exported n8n workflow, ready to import. |

## Setup

### Prerequisites

- A running [n8n](https://docs.n8n.io/hosting/) instance.
- A Telegram bot token — create one with [@BotFather](https://t.me/BotFather).
- Your numeric Telegram chat ID — obtainable from [@get_id_bot](https://t.me/get_id_bot).

### Steps

1. **Import the workflow.** In n8n, go to **Workflows → Import from File**
   and select `ai-news.json`.
2. **Add the Telegram credential.** In the **Send Weekly Digest** node,
   create or select a *Telegram API* credential and paste your bot token.
   The export only references a credential by ID — it does not contain the
   secret itself.
3. **Set the chat ID.** The workflow reads it from an n8n variable rather
   than storing a personal ID in the repo. In n8n, go to **Settings →
   Variables**, create `TELEGRAM_CHAT_ID`, and set it to your numeric chat
   ID (or `@username`). Alternatively, replace the whole expression in the
   **Chat ID** field of **Send Weekly Digest** with your chat ID directly.
   You can find your ID via [@get_id_bot](https://t.me/get_id_bot).
4. **(Optional) Change the schedule.** Open **Weekly Schedule (Mon 08:00)**
   to adjust the trigger day, hour, or timezone.
5. **Test the workflow** by clicking **Execute Workflow** once before
   enabling the schedule.
6. **Activate the workflow.** The export ships with `"active": false`, so it
   must be switched on after importing.

## Configuration reference

| Node | Setting | Value in the export |
| --- | --- | --- |
| Weekly Schedule (Mon 08:00) | Interval | Weekly, Monday at 08:00 |
| Search Trending GitHub Repos | Query | Repositories created in the last 7 days |
| Search Trending GitHub Repos | Sort | Stars, descending |
| Search Trending GitHub Repos | Results | 10 |
| Send Weekly Digest | `chatId` | `{{ $vars.TELEGRAM_CHAT_ID }}` |

## Notes and limitations

- The HTTP node calls GitHub's REST API **without authentication**, so it is
  subject to the unauthenticated rate limit of 60 requests/hour per IP. This
  is rarely a problem for a once-a-week run; for more frequent runs, add a
  GitHub Personal Access Token in the HTTP node's authentication options.
- "Trending" here means *newly created repositories sorted by stars*, not
  GitHub's official Trending page.
- Descriptions are truncated to 160 characters to keep the Telegram message
  compact.
- No personal chat ID is stored in this repository. The Telegram node reads
  it from the `TELEGRAM_CHAT_ID` n8n variable. For self-hosted instances you
  can also expose it as an OS environment variable and use `$env.TELEGRAM_CHAT_ID`
  instead of `$vars.TELEGRAM_CHAT_ID`.
- Never commit bot tokens or other credentials. Keep them in n8n credentials
  or in untracked `.env` files (see `.gitignore`).

## License

Add a license here if you plan to share or reuse this workflow.
