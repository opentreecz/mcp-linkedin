# mcp-linkedin — notes for AI agents

MCP server (Python ≥3.10, `MCPServer` from the `mcp` SDK v2) that reads a LinkedIn member's data
and publishes posts through LinkedIn's official APIs.

## Layout

| Path | Purpose |
|---|---|
| `src/mcp_linkedin/config.py` | `LINKEDIN_*` environment config; malformed values raise |
| `src/mcp_linkedin/api_client.py` | Every LinkedIn endpoint; errors scrubbed of tokens |
| `src/mcp_linkedin/domains.py` | Member Snapshot domains and the private-data gate |
| `src/mcp_linkedin/profile_plan.py` | Desired-vs-live diff for manual profile edits |
| `src/mcp_linkedin/redaction.py` | PII masking and token scrubbing |
| `src/mcp_linkedin/tools/` | `register_*_tools(mcp, client)`; tool names start with `linkedin_` |
| `scripts/` | `next_version.py` (release version), `smoke.py` (MCP smoke test) |
| `tests/` | Offline tests with a fake `requests` session |

## Commands

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements-dev.txt -e .
.venv/bin/pytest --cov=mcp_linkedin
.venv/bin/ruff check . && .venv/bin/ruff format --check .
```

## Rules

- Official LinkedIn APIs only. Profile sections cannot be edited through the API (the
  Profile Edit API needs the partner-only `w_compliance`), so profile changes are returned
  as change plans. Do not add scraping, browser automation or LinkedIn's private Voyager
  API without the owner's explicit approval (LinkedIn User Agreement §8.2).
- Writes call `client.check_writable()` and need `confirm=true`; previews make no HTTP
  calls.
- Private data is redacted unless `include_private=true`; tokens never appear in tool
  results or errors.
- The Member Snapshot API accepts only `Linkedin-Version: 202312`.
- Tools return `dict[str, Any]` (builtin generics); `typing.Dict` makes `MCPServer` wrap
  results in `{"result": …}`.
- Conventional Commits (`type(scope): description`); they drive the release version, see
  `docs/ci-cd.md`.
- The repository uses SHA-256 git objects: workflows need `actions/checkout` v7 or later.
