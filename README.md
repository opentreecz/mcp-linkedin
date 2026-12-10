# mcp-linkedin

[![CI](https://github.com/opentreecz/mcp-linkedin/actions/workflows/ci.yml/badge.svg)](https://github.com/opentreecz/mcp-linkedin/actions/workflows/ci.yml)

MCP server that lets Claude Desktop, Claude Code and OpenCode read your LinkedIn
profile, plan profile edits and publish posts, using LinkedIn's **official APIs** only.

## What LinkedIn allows

| Capability | LinkedIn product | Scope | Access |
|---|---|---|---|
| Identity (name, photo, email, member id) | Sign In with LinkedIn using OpenID Connect | `openid profile email` | Self-serve |
| Publish posts | Share on LinkedIn | `w_member_social` | Self-serve; 150 requests per member per day |
| Read the full profile (headline, About, positions, education, skills, …) | Member Data Portability API (Member) | `r_dma_portability_self_serve` | Self-serve, members in the EU/EEA/Switzerland |
| Edit profile sections | Profile Edit API | `w_compliance` | Approved partners only |

Profile sections cannot be edited through the API, so `linkedin_plan_profile_changes`
compares the values you want with your live profile and returns a change plan to apply on
linkedin.com. The server never scrapes LinkedIn or automates its website.

## Tools

| Tool | Purpose | Token |
|---|---|---|
| `linkedin_auth_status` | Configured tokens and read-only mode; `verify=true` checks both tokens against LinkedIn and explains mix-ups | — |
| `linkedin_get_userinfo` | OpenID Connect identity and `person_urn`; email redacted unless `include_private` | member |
| `linkedin_list_snapshot_domains` | Profile and private Member Snapshot domains | — |
| `linkedin_get_profile_snapshot` | Read one domain (PROFILE, POSITIONS, SKILLS, …); contact details redacted unless `include_private` | portability |
| `linkedin_plan_profile_changes` | Compare desired headline, About and skills with the live profile | portability |
| `linkedin_create_post` | Preview by default; publishes only with `confirm=true` | member |

## Quick start

```bash
git clone git@github.com:opentreecz/mcp-linkedin.git
cd mcp-linkedin
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -e .
cp .env.example .env && chmod 600 .env    # then fill in the tokens
.venv/bin/mcp-linkedin --env-file .env    # stdio; MCP clients normally start it
```

Getting both tokens takes about 20 minutes with a free LinkedIn profile:
[docs/linkedin-app-setup.md](docs/linkedin-app-setup.md).

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `LINKEDIN_ACCESS_TOKEN` | — | Member app token (`openid profile email w_member_social`) |
| `LINKEDIN_PORTABILITY_TOKEN` | — | Portability app token (`r_dma_portability_self_serve`) |
| `LINKEDIN_READONLY` | `false` | `true` blocks publishing; `.env.example` starts with `true` |
| `LINKEDIN_TIMEOUT` | `30` | HTTP timeout in seconds |
| `LINKEDIN_API_BASE_URL` | `https://api.linkedin.com` | Override for tests only |

Invalid values stop the server with an error instead of falling back to defaults.

## Client configuration

Replace `/absolute/path/to/mcp-linkedin` with the path of your checkout.

**OpenCode** (`~/.config/opencode/opencode.jsonc`, see [examples/opencode.json](examples/opencode.json)):

```json
{
  "mcp": {
    "linkedin": {
      "type": "local",
      "command": [
        "/absolute/path/to/mcp-linkedin/.venv/bin/mcp-linkedin",
        "--env-file",
        "/absolute/path/to/mcp-linkedin/.env"
      ],
      "enabled": true,
      "timeout": 30000
    }
  }
}
```

**Claude Code:**

```bash
claude mcp add --scope user linkedin -- \
  /absolute/path/to/mcp-linkedin/.venv/bin/mcp-linkedin \
  --env-file /absolute/path/to/mcp-linkedin/.env
```

**Claude Desktop** (`claude_desktop_config.json`, see
[examples/claude_desktop_config.json](examples/claude_desktop_config.json)):

```json
{
  "mcpServers": {
    "linkedin": {
      "command": "/absolute/path/to/mcp-linkedin/.venv/bin/mcp-linkedin",
      "args": ["--env-file", "/absolute/path/to/mcp-linkedin/.env"]
    }
  }
}
```

## Docker

Released images: `ghcr.io/opentreecz/mcp-linkedin` (linux/amd64, linux/arm64).

```bash
# stdio, started by the MCP client
docker run --rm -i --env-file /absolute/path/to/mcp-linkedin/.env ghcr.io/opentreecz/mcp-linkedin:latest

# long-running streamable-http server at http://127.0.0.1:8000/mcp, built locally
docker compose up -d --build
```

The HTTP endpoint has no authentication and can publish posts, so compose binds it to
loopback only.

## Safety and privacy

- `linkedin_create_post` returns a preview unless `confirm=true`;
  `LINKEDIN_READONLY=true` blocks publishing entirely.
- Contact details (email, phone, address, birth date) are redacted unless
  `include_private=true`, which private snapshot domains (inbox, connections, contacts,
  sign-ins, …) also require.
- Tokens never appear in tool results or error messages.

## Development

```bash
.venv/bin/pip install -r requirements-dev.txt -e .
.venv/bin/pytest --cov=mcp_linkedin       # tests with the 90 % coverage gate
.venv/bin/ruff check . && .venv/bin/ruff format --check .
.venv/bin/python scripts/smoke.py --stdio .venv/bin/mcp-linkedin
```

Commits follow [Conventional Commits](https://www.conventionalcommits.org/); their types
decide the next release version.

## CI/CD and releases

GitHub Actions lints, tests, builds and composes every pull request and every push to
`main`. Dependabot proposes dependency updates weekly; patch and minor updates that pass
every check are merged and released automatically (GitHub release with wheel and sdist,
multi-arch image on GHCR). Details: [docs/ci-cd.md](docs/ci-cd.md).

## License

[AGPL-3.0](LICENSE)
