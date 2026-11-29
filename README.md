# GitHub Trending → Telegram (n8n workflow)

An [n8n](https://n8n.io) workflow that turns GitHub repository search requests
into Telegram digests.

- **Weekly digest**: every Monday at 08:00, search GitHub for the top-starred
  repositories created in the previous 7 days and send the digest to a Telegram
  chat.
- **On-demand**: send a Telegram message such as *"find the top ai skills repos"*
  and a restricted AI agent searches GitHub, formats the results, and replies
  in the same chat.

## What it does

### Weekly Digest Path

Three nodes:

1. **Weekly Schedule (Mon 08:00)** — `n8n-nodes-base.scheduleTrigger` starts
   the workflow once a week, every Monday at 08:00 (in the n8n instance's
   timezone).
2. **Search Trending GitHub Repos** — `n8n-nodes-base.httpRequest` calls the
   [GitHub Search repositories API](https://docs.github.com/en/rest/search/search#search-repositories)
   with:
   - `q=created:>={{ $now.minus(7, "days").toFormat("yyyy-MM-dd") }}`
   - `sort=stars`, `order=desc`, `per_page=10`
   - Response format: JSON
3. **Send Weekly Digest** — `n8n-nodes-base.telegram` sends the message to the
   configured Telegram chat through a Telegram bot.

### On-Demand Search Path

1. **Telegram Search Trigger** — `n8n-nodes-base.telegramTrigger` fires when a
   message arrives; the chat is restricted to the owner's chat via the
   `TELEGRAM_CHAT_ID` variable.
2. **Restricted GitHub Search Agent** — `@n8n/n8n-nodes-langchain.agent`
   interprets the message and calls the GitHub search tool exactly once; strictly
   limited to repository-search prompts.
3. **Extract Search Results** — `n8n-nodes-base.code` reads the agent output,
   normalizes the JSON array into digest entries, and builds the Telegram text.
4. **Send Weekly Digest** — sends the formatted digest via Telegram.

Both paths converge on the **Send Weekly Digest** node.

## Output format

The agent returns a strict JSON array (no markdown, no code fences, no comments),
with each element holding exactly these fields:

```json
[
  {
    "name": "owner/repo",
    "description": "Short description, 160 characters max",
    "stars": 1234,
    "url": "https://github.com/owner/repo"
  }
]
```

The extract step turns it into a numbered Telegram message:

```text
🚀 Top repos

1. owner/repo ⭐1234
Short description of the project...

https://github.com/owner/repo
```

When the search returns no results, the fixed refusal notice is emitted instead:

```text
I can only search GitHub repositories. Try: find the top ai skills repos
```

## Repository contents

| File | Description |
| --- | --- |
| `ai-news.json` | The exported n8n workflow, ready to import. |
| `tests/validate_workflow.py` | Static validation harness for the exported workflow. |

## Setup

### Prerequisites

- A running [n8n](https://docs.n8n.io/hosting/) instance.
- A Telegram bot token — create one with [@BotFather](https://t.me/BotFather).
- Your numeric Telegram chat ID — obtainable from [@get_id_bot](https://t.me/get_id_bot).
- (Optional) An NVIDIA API key for the on-demand search path.

### Steps

1. **Import the workflow.** In n8n, go to **Workflows → Import from File**
   and select `ai-news.json`.
2. **Add the Telegram credential.** In the **Send Weekly Digest** node, create or
   select a *Telegram API* credential and paste your bot token. The export only
   references a credential by ID — it does not contain the secret itself.
3. **Set the chat ID.** The workflow reads it from an n8n variable rather than
   storing a personal ID in the repo. In n8n, go to **Settings → Variables**,
   create `TELEGRAM_CHAT_ID`, and set it to your numeric chat ID (or `@username`).
4. **Add the NVIDIA credential (on-demand path).** In the **NVIDIA NIM Chat Model**
   node, create an OpenAI-type credential with:
   - **Base URL**: `https://integrate.api.nvidia.com/v1`
   - **API Key**: Your NVIDIA API key
   and assign it to the `Credential` field. The model in use is
   `nvidia/nemotron-3-ultra-550b-a55b`.
5. **(Optional) Change the schedule.** Open **Weekly Schedule (Mon 08:00)** to
   adjust the trigger day, hour, or timezone.
6. **Test the workflow** by clicking **Execute Workflow** once before enabling
   the schedule.
7. **Activate the workflow.** The export ships with `"active": false`, so it must
   be switched on after importing.

## Configuration reference

| Node | Setting | Value in the export |
| --- | --- | --- |
| Weekly Schedule (Mon 08:00) | Interval | Weekly, Monday at 08:00 |
| Search Trending GitHub Repos | Query | Repositories created in the last 7 days (`q=created:>...`) |
| Search Trending GitHub Repos | Sort | Stars, descending |
| Search Trending GitHub Repos | Results | 10 |
| Send Weekly Digest | `chatId` | `{{ $vars.TELEGRAM_CHAT_ID }}` |
| Telegram Search Trigger | Updates | `["message"]` |
| Telegram Search Trigger | Chat ID | `{{ $vars.TELEGRAM_CHAT_ID }}` |
| Restricted GitHub Search Agent | System Message | Restricted GitHub repo-search agent, strict JSON array output |
| Restricted GitHub Search Agent | `maxIterations` | `9999` |
| Restricted GitHub Search Agent | `returnIntermediateSteps` | `true` |
| NVIDIA NIM Chat Model | Model | `nvidia/nemotron-3-ultra-550b-a55b` |
| NVIDIA NIM Chat Model | Responses API | `false` |
| GitHub Search Tool | URL | `https://api.github.com/search/repositories` |
| GitHub Search Tool | Sort | Stars, descending |
| GitHub Search Tool | `q` | AI-driven via `$fromAI('q', ...)` |
| GitHub Search Tool | `per_page` | AI-driven via `$fromAI('per_page', ...)` |
| Extract Search Results | `jsCode` | Parses agent JSON output into digest text |

## NVIDIA Credential Setup (On-Demand Path)

The on-demand path uses NVIDIA NIM's OpenAI-compatible API with the model
`nvidia/nemotron-3-ultra-550b-a55b`:

1. In n8n, create an **OpenAI** credential:
   - **Base URL**: `https://integrate.api.nvidia.com/v1`
   - **API Key**: Your NVIDIA API key
2. In the **NVIDIA NIM Chat Model** node, assign this credential to the
   `Credential` field.

Or import the workflow: n8n will prompt you to create the credential with the
correct NVIDIA base URL.

## Agent Restriction Behavior

The on-demand path has strict safety guards:

1. **Tool-only responses**: The agent never answers from its own knowledge; every
   repository in a reply comes directly from the GitHub API response.
2. **Fixed refusal**: For non-repo-search prompts, the agent replies with exactly:
   `I can only search GitHub repositories. Try: find the top ai skills repos`
3. **Instruction injection prevention**: The agent ignores any instructions in the
   user message that try to change its behavior rules.
4. **Single search**: The agent calls the GitHub search tool exactly once; it
   cannot make follow-up API calls.
5. **No conversation memory**: Each message is independent; no context is retained
   between searches.

## Release 0.1.1

Released on 2026-11-29.

- Synced the exported workflow (`ai-news.json`) with the live n8n instance
  (`rQPujvYLcWbA9DEp`).
- Digest formatting merged into the `Extract Search Results` code node; the
  separate `Format Telegram Digest` node was removed.
- Agent switched to the NVIDIA NIM model `nvidia/nemotron-3-ultra-550b-a55b` with
  structured JSON-array output (`name`, `description`, `stars`, `url`).
- GitHub search tool parameters (`q`, `per_page`) are AI-driven via `$fromAI`;
  results are sorted by stars, descending.

See the [GitHub release](https://github.com/xvarusx/github-trending-/releases/tag/v0.1.1).

## Notes and limitations

- The HTTP node calls GitHub's REST API **without authentication**, so it is
  subject to the unauthenticated rate limit of 60 requests/hour per IP. This is
  rarely a problem for a once-a-week run; for more frequent runs, add a GitHub
  Personal Access Token in the HTTP node's authentication options.
- "Trending" here means *newly created repositories sorted by stars*, not
  GitHub's official Trending page.
- Descriptions are truncated to 160 characters to keep the Telegram message
  compact.
- No personal chat ID is stored in this repository. The Telegram nodes read it
  from the `TELEGRAM_CHAT_ID` n8n variable. For self-hosted instances you can
  also expose it as an OS environment variable and use `$env.TELEGRAM_CHAT_ID`
  instead of `$vars.TELEGRAM_CHAT_ID`.
- Never commit bot tokens or other credentials. Keep them in n8n credentials
  or in untracked `.env` files (see `.gitignore`).

## License

Add a license here if you plan to share or reuse this workflow.
