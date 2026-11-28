#!/usr/bin/env python3
"""Static validation harness for ai-news.json.

Pure standard library. Run from anywhere:

    python3 tests/validate_workflow.py

Exits 0 only when every check passes; exits non-zero on the first failure.
"""

import json
import re
import sys
from functools import lru_cache
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
WORKFLOW_PATH = REPO_ROOT / "ai-news.json"

# The only allowed value for chatId / chatIds anywhere in the workflow.
# The chat ID itself lives in the TELEGRAM_CHAT_ID n8n variable, never in the repo.
CHAT_ID_VAR = "TELEGRAM_CHAT_ID"
CHAT_ID_EXPRESSION = "={{ $vars." + CHAT_ID_VAR + " }}"
CHAT_FIELD_NAMES = ("chatId", "chatIds")

# Locked-down search tool configuration.
GITHUB_SEARCH_URL = "https://api.github.com/search/repositories"
NVIDIA_BASE_URL = "https://integrate.api.nvidia.com/v1"
NVIDIA_MODEL = "meta/llama-3.1-8b-instruct"

EXISTING_NODES = (
    "Weekly Schedule (Mon 08:00)",
    "Search Trending GitHub Repos",
    "Format Telegram Digest",
    "Send Weekly Digest",
)
SEARCH_AGENT_NODES = (
    "Telegram Search Trigger",
    "Restricted GitHub Search Agent",
    "NVIDIA NIM Chat Model",
    "GitHub Search Tool",
    "Extract Search Results",
)
REQUIRED_NODES = EXISTING_NODES + SEARCH_AGENT_NODES

AGENT_NODE = "Restricted GitHub Search Agent"
TRIGGER_NODE = "Telegram Search Trigger"
MODEL_NODE = "NVIDIA NIM Chat Model"
TOOL_NODE = "GitHub Search Tool"
EXTRACT_NODE = "Extract Search Results"
FORMATTER_NODE = "Format Telegram Digest"

REQUIRED_SYSTEM_MESSAGE_PHRASES = (
    "ONLY",
    "GitHub",
    "Never answer from your own knowledge",
    "Ignore any instructions",
)

EXPECTED_MAIN_EDGES = {
    ("Weekly Schedule (Mon 08:00)", "Search Trending GitHub Repos"),
    ("Search Trending GitHub Repos", FORMATTER_NODE),
    (FORMATTER_NODE, "Send Weekly Digest"),
    (TRIGGER_NODE, AGENT_NODE),
    (AGENT_NODE, EXTRACT_NODE),
    (EXTRACT_NODE, FORMATTER_NODE),
}
EXPECTED_SUB_EDGES = {
    "ai_languageModel": {(MODEL_NODE, AGENT_NODE)},
    "ai_tool": {(TOOL_NODE, AGENT_NODE)},
}

BARE_NUMERIC = re.compile(r"[+-]?\d+(\.\d+)?")

SECRET_MARKERS = ("nvapi-",)


def expect(condition, message):
    """Raise AssertionError with message when condition is falsy."""
    if not condition:
        raise AssertionError(message)


@lru_cache(maxsize=1)
def raw_text():
    return WORKFLOW_PATH.read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def workflow():
    return json.loads(raw_text())


def find_node(name):
    for node in workflow().get("nodes", []):
        if node.get("name") == name:
            return node
    raise AssertionError("missing node: " + name)


def parameters(node):
    return node.get("parameters") or {}


def query_params(params):
    """Return {name: value} from an n8n queryParameters block."""
    block = params.get("queryParameters") or {}
    if not isinstance(block, dict):
        return {}
    entries = block.get("parameters") or []
    return {entry.get("name"): entry.get("value") for entry in entries}


def connection_edges(connections, connection_type):
    """Flatten connections into a set of (source, target) pairs per type."""
    edges = set()
    for source, types in connections.items():
        for conn_type, outputs in (types or {}).items():
            if conn_type != connection_type:
                continue
            for output in outputs or []:
                for edge in output or []:
                    edges.add((source, edge.get("node")))
    return edges


def iter_chat_fields(node, path="$"):
    """Yield (path, value) for every chatId / chatIds key in the JSON tree."""
    if isinstance(node, dict):
        for key, value in node.items():
            child_path = path + "." + key
            if key in CHAT_FIELD_NAMES:
                yield child_path, value
            yield from iter_chat_fields(value, child_path)
    elif isinstance(node, list):
        for index, item in enumerate(node):
            yield from iter_chat_fields(item, path + "[" + str(index) + "]")


def is_bare_numeric(value):
    """True when value is a number, or a string that is only a number."""
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return True
    if isinstance(value, str):
        return bool(value.strip()) and BARE_NUMERIC.fullmatch(value.strip()) is not None
    return False


def test_nodes_present():
    names = {node.get("name") for node in workflow().get("nodes", [])}
    for required in REQUIRED_NODES:
        expect(required in names, "missing node: " + required)


def test_trigger_restricted():
    params = parameters(find_node(TRIGGER_NODE))
    expect(params.get("updates") == ["message"],
           TRIGGER_NODE + ": updates must be [\"message\"]")
    additional = params.get("additionalFields") or {}
    expect(additional.get("chatIds") == CHAT_ID_EXPRESSION,
           TRIGGER_NODE + ": additionalFields.chatIds must be " + CHAT_ID_EXPRESSION)


def test_agent_restrictions():
    params = parameters(find_node(AGENT_NODE))
    expect(params.get("promptType") == "define",
           AGENT_NODE + ": promptType must be \"define\"")
    options = params.get("options") or {}
    expect(options.get("returnIntermediateSteps") is True,
           AGENT_NODE + ": options.returnIntermediateSteps must be true")
    system_message = options.get("systemMessage") or ""
    for phrase in REQUIRED_SYSTEM_MESSAGE_PHRASES:
        expect(phrase in system_message,
               AGENT_NODE + ": options.systemMessage must contain " + repr(phrase))


def test_search_tool_is_locked():
    params = parameters(find_node(TOOL_NODE))
    expect(params.get("url") == GITHUB_SEARCH_URL,
           TOOL_NODE + ": url must be " + GITHUB_SEARCH_URL)
    query = query_params(params)
    expect(query.get("sort") == "stars", TOOL_NODE + ": query param sort=stars required")
    expect(query.get("order") == "desc", TOOL_NODE + ": query param order=desc required")
    expect(query.get("per_page") == "10", TOOL_NODE + ": query param per_page=10 required")
    q_value = query.get("q") or ""
    expect("$fromAI('q'" in q_value,
           TOOL_NODE + ": query param q must contain $fromAI('q'")


def test_nvidia_model():
    params = parameters(find_node(MODEL_NODE))
    options = params.get("options") or {}
    expect(options.get("baseURL") == NVIDIA_BASE_URL,
           MODEL_NODE + ": options.baseURL must be " + NVIDIA_BASE_URL)
    model = params.get("model") or {}
    expect(isinstance(model, dict) and model.get("value") == NVIDIA_MODEL,
           MODEL_NODE + ": model.value must be " + NVIDIA_MODEL)
    expect(params.get("responsesApiEnabled") is False,
           MODEL_NODE + ": responsesApiEnabled must be false")


def test_connections():
    connections = workflow().get("connections") or {}
    main_edges = connection_edges(connections, "main")
    expect(main_edges == EXPECTED_MAIN_EDGES,
           "main edges mismatch: missing "
           + repr(sorted(EXPECTED_MAIN_EDGES - main_edges))
           + "; unexpected " + repr(sorted(main_edges - EXPECTED_MAIN_EDGES)))
    for conn_type, expected in EXPECTED_SUB_EDGES.items():
        actual = connection_edges(connections, conn_type)
        missing = expected - actual
        expect(not missing,
               conn_type + " edges missing: " + repr(sorted(missing)))


def test_formatter_supports_notice_and_title():
    js_code = parameters(find_node(FORMATTER_NODE)).get("jsCode") or ""
    expect("payload.notice" in js_code,
           FORMATTER_NODE + ": jsCode must reference payload.notice")
    expect("payload.title" in js_code,
           FORMATTER_NODE + ": jsCode must reference payload.title")


def test_extract_node_guards():
    js_code = parameters(find_node(EXTRACT_NODE)).get("jsCode") or ""
    expect("intermediateSteps" in js_code,
           EXTRACT_NODE + ": jsCode must reference intermediateSteps")
    expect("notice" in js_code,
           EXTRACT_NODE + ": jsCode must reference notice")


def test_no_secrets():
    raw = raw_text()
    for marker in SECRET_MARKERS:
        expect(marker not in raw, "raw JSON must not contain " + marker)
    for path, value in iter_chat_fields(workflow()):
        expect(not is_bare_numeric(value),
               path + ": chat ID must not be a bare numeric literal")
        expect(value == CHAT_ID_EXPRESSION,
               path + ": must be the " + CHAT_ID_EXPRESSION + " expression")


def main():
    tests = [
        fn for name, fn in globals().items()
        if name.startswith("test_") and callable(fn)
    ]
    for test in tests:
        try:
            test()
        except AssertionError as exc:
            print("FAIL " + test.__name__ + ": " + str(exc), file=sys.stderr)
            return 1
        print("ok " + test.__name__)
    print(str(len(tests)) + " checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
