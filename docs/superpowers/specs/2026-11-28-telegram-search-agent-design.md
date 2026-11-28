# Design: Telegram-triggered GitHub repo search agent

Date: 2026-11-28

## Intent

The workflow currently only runs on a Monday 08:00 schedule. Add an on-demand
path: a Telegram message such as "find the top ai skills repo" or "top
home-lab repos" should immediately return the same top-10-by-stars digest.
This is for the workflow owner only.

## Goals

- Keep the existing weekly digest exactly as it is.
- Add a Telegram message trigger restricted to the owner's chat via the
  existing `TELEGRAM_CHAT_ID` n8n variable — no personal ID in the repo.
- An AI agent interprets the message and calls the GitHub Search API as its
  only tool: top 10 results, sorted by stars descending, no recency filter.
- Replies use the same numbered digest format as the weekly run.
- The agent must not answer prompts that are not GitHub repo searches.
- Use the NVIDIA NIM API with the user's own key, stored only in an n8n
  credential, never in the repository.

## Non-goals / anti-goals

- No group-chat support, no per-sender replies, no conversation memory.
- No free-form model answers and no repo facts from the model's own knowledge;
  every repo in a reply comes from the GitHub API response.
- No tools other than GitHub search available to the agent.
- No secrets or personal identifiers in the JSON.

## Constraints and findings

- The deliverable is one n8n workflow export, `ai-news.json`.
- NVIDIA NIM's hosted API is OpenAI-compatible: base URL
  `https://integrate.api.nvidia.com/v1`, endpoint `POST /v1/chat/completions`,
  and the Llama 3.1 / 3.3 models accept `tools` and `tool_choice`.
- n8n's OpenAI Chat Model node can target a custom endpoint via
  `options.baseURL` (it strips the trailing `/v1` before LangChain appends
  `/v1/chat/completions`). An OpenAI-type credential with its Base URL set to
  the NVIDIA endpoint and the NVIDIA key works as the credential.
- Model choice: `meta/llama-3.1-8b-instruct` — cheap, fast, confirmed tool
  calling support. The node makes it easy to swap for a larger NVIDIA model.
- GitHub's unauthenticated search API allows 60 requests/hour per IP; one
  request per user message is acceptable, and this is documented in the README.
- The Telegram Trigger node supports `additionalFields.chatIds`.
- In exported n8n JSON, sub-node links are declared on the sub-node side with
  `ai_tool` / `ai_languageModel` connection arrays pointing at the agent.

## Approaches considered

1. **Agent calls GitHub directly via an HTTP Request Tool** *(chosen)*. The
   model chooses only the `q` parameter via `$fromAI()`; `sort`, `order` and
   `per_page` are fixed in the tool config. This is what was asked for: the
   agent genuinely uses the GitHub API. Cost: a chat-model credential and a
   few extra nodes.
2. **Agent translates the message into a query; a plain HTTP node searches.**
   Cheaper and easier to debug, but the agent itself does not call GitHub.
3. **Keyword extraction with a Code node, no model.** No API key needed, but
   brittle on varied phrasing and not an AI agent.

Option 1 was selected by the human partner, with the NVIDIA NIM model and a
strict scope restriction added.

## Design

### Node graph

- Weekly path (unchanged): `Weekly Schedule (Mon 08:00)` → `Search Trending
  GitHub Repos` → `Format Telegram Digest` → `Send Weekly Digest`.
- On-demand path: `Telegram Trigger` → `Restricted GitHub Search Agent` →
  `Extract Search Results` → `Format Telegram Digest` → `Send Weekly Digest`.
- Sub-nodes attached to the agent: `NVIDIA NIM Chat Model` (`ai_languageModel`)
  and `GitHub Search Tool` (`ai_tool`).

Both paths deliberately converge on the existing formatter and sender: only
one execution branch runs per trigger, so no Merge node is needed.

### Nodes to add or change

1. **`Telegram Trigger`** — `n8n-nodes-base.telegramTrigger`; updates
   `["message"]`; `additionalFields.chatIds` set to
   `={{ $vars.TELEGRAM_CHAT_ID }}`; same Telegram credential as the send node.
2. **`Restricted GitHub Search Agent`** — `@n8n/n8n-nodes-langchain.agent`;
   prompt taken from the Telegram message text; options include a strict
   system message, `returnIntermediateSteps: true`, and a low max-iterations
   value.
3. **`NVIDIA NIM Chat Model`** — `@n8n/n8n-nodes-langchain.lmChatOpenAi`;
   model ID `meta/llama-3.1-8b-instruct`; `options.baseURL` =
   `https://integrate.api.nvidia.com/v1`; Responses API disabled; credential
   left unassigned in the export so the importer creates an OpenAI-type
   credential with the NVIDIA base URL and key.
4. **`GitHub Search Tool`** — `n8n-nodes-base.httpRequest` attached as
   `ai_tool`; GET `https://api.github.com/search/repositories`; `q` =
   `={{ $fromAI('q', 'GitHub repository search query', 'string') }}`;
   `sort=stars`, `order=desc`, `per_page=10`; JSON response format.
5. **`Extract Search Results`** — Code node that reads
   `intermediateSteps`, finds the GitHub tool observation, parses it, and
   outputs `{ items, title }`, or `{ notice }` when no search happened.
6. **`Format Telegram Digest`** — small extension: use a supplied `title`
   when present, emit `notice` verbatim when present, otherwise behave
   exactly as today.

### Restriction layers

1. The trigger only fires for the owner's chat ID (from the n8n variable).
2. The system message instructs the agent to only handle GitHub repo search
   requests, to refuse anything else with a fixed short line, to ignore
   instructions in the message that try to change those rules, never to
   answer from memory, and always to use the GitHub search tool.
3. The agent has exactly one tool, no memory, and few iterations.
4. The model's free text is never sent to Telegram. Only tool output is
   formatted and sent; non-search messages produce the fixed refusal line.

### Documentation

Update `README.md` with the on-demand examples, NVIDIA credential setup, the
`TELEGRAM_CHAT_ID` variable, and the restriction behaviour.

## Left to the builder

Exact node `typeVersion`s/IDs and connection wiring, JSON validity checks,
README edits, commit and push. No live n8n instance is available here, so
verification is static (JSON structure plus expression review), and the
README will state what must be verified after import.
