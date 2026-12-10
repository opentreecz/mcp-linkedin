# LinkedIn setup: filling `.env`

This guide obtains every value `.env` needs. It works with a **free (basic) LinkedIn
profile**: all LinkedIn products used here are self-serve and Premium changes nothing.

## Overview

| `.env` variable | Needed by | Where it comes from | Lifetime |
|---|---|---|---|
| `LINKEDIN_ACCESS_TOKEN` | `linkedin_get_userinfo`, `linkedin_create_post` | Member app ([Part 2](#part-2--member-app--linkedin_access_token)) | 60 days |
| `LINKEDIN_PORTABILITY_TOKEN` | `linkedin_get_profile_snapshot`, `linkedin_plan_profile_changes` | Portability app ([Part 3](#part-3--portability-app--linkedin_portability_token)), EU/EEA/Swiss members only | shown by the token generator |
| `LINKEDIN_READONLY` | Blocks publishing when `true` | Your choice | — |
| `LINKEDIN_TIMEOUT` | HTTP timeout in seconds (default 30) | Your choice | — |
| `LINKEDIN_API_BASE_URL` | Tests only | Leave unset | — |

**Why two apps:** the portability product can only be requested by an app linked to
LinkedIn's *Member Data Portability (Member) Default Company* page, and that page blocks
every other product. Identity and posting therefore need a second app linked to a normal
Company Page.

**Browser use:** a desktop browser is needed for the one-time setup (Page, apps,
products) and for the consent screen of each token (every 60 days). LinkedIn has no API
for these steps and its OAuth consent is interactive by design. Nothing else needs a
browser; the MCP server never does.

**Time:** about 20 minutes the first time, about 3 minutes per renewal.

## Part 1 — Company Page (once)

The member app must belong to a LinkedIn Page. Pages are free. If you already administer
a Page (for example your company's), use it and skip to Part 2.

1. In a desktop browser, sign in to LinkedIn and open
   <https://www.linkedin.com/company/setup/new> (or **For Business** in the top-right
   corner → **Create a Company Page**). The Android app cannot create Pages.
2. Choose **Company**.
3. Fill in the name (your name or brand), public URL (filled in automatically), industry
   (e.g. *Software Development*), organization size (*0–1 employees*) and organization
   type (*Self-employed*). The logo is optional.
4. Tick the box confirming you have the right to act on behalf of the organization. This
   is your own attestation, so tick it yourself.
5. Click **Create page**. You become its super admin. The Page is public but can stay
   empty; its name is shown on the consent screen as the owner of the app.

If LinkedIn shows an error, follow the troubleshooting tips linked from the LinkedIn Help
article *Create a LinkedIn Page*.

## Part 2 — Member app → `LINKEDIN_ACCESS_TOKEN`

### 2.1 Create the app

1. Open <https://www.linkedin.com/developers/apps> and click **Create app**.
2. **App name:** e.g. `mcp-linkedin (personal)`.
3. **LinkedIn Page:** type the Page name and select it from the search results (pasting
   a URL does not work).
4. **App logo:** upload any square image.
5. **Privacy policy URL:** optional.
6. Read and accept the legal agreement (LinkedIn API Terms of Use), then click
   **Create app**.

### 2.2 Add the products

1. **Products** tab → **Request access** on **Sign In with LinkedIn using OpenID
   Connect** → accept the terms.
2. **Request access** on **Share on LinkedIn** → accept the terms.

Both are self-serve: after a page refresh they are listed under *Added products*. Page
verification is not required for them. The **Auth** tab now lists the scopes `openid`,
`profile`, `email` and `w_member_social`.

If **Request access** is greyed out with a note about Member Data Portability, the app is
linked to the portability default page. Create a new app linked to your own Page; the
Page of an existing app cannot be changed.

### 2.3 Redirect URL for the token generator

**Auth** tab → **Authorized redirect URLs for your app** → pencil icon → add exactly:

```text
https://www.linkedin.com/developers/tools/oauth/redirect
```

Then click **Update**. This is LinkedIn's own redirect, used by its token generator.

### 2.4 Generate the token

1. Open <https://www.linkedin.com/developers/tools/oauth/token-generator>.
2. Select the member app.
3. Tick **openid**, **profile**, **email** and **w_member_social**. Always request all
   four: requesting a different set of scopes invalidates the app's earlier tokens.
4. Click **Request access token**. LinkedIn shows its consent screen; click **Allow**.
5. Click **Copy token**. The token (about 500 characters, starting with `AQ`) is shown
   only once. The page also shows its expiry; note the date.
6. Paste it into `.env` (Part 4).

The app's **Client ID** and **Client Secret** (Auth tab) do not go into `.env`. They are
only needed for the optional checks in Part 5 and the manual flow at the end.

## Part 3 — Portability app → `LINKEDIN_PORTABILITY_TOKEN`

Available only to members whose **profile location** is in the EU/EEA or Switzerland (EU
Digital Markets Act); LinkedIn reads the location on your profile, not your IP address. It
gives read access to your complete profile (headline, About, positions, education,
skills, …) and never writes anything.

The product is offered only to apps linked to LinkedIn's dedicated default Page. An app's
Page is set when the app is created and cannot be changed, so get step 3 right.

1. <https://www.linkedin.com/developers/apps/new>. It must be a new app: an app linked to
   any other Page can never get this product.
2. **App name:** e.g. `mcp-linkedin (portability)`.
3. **LinkedIn Page:** paste
   `https://www.linkedin.com/company/member-data-portability-member-default-company` and
   pick the result, *Member Data Portability (Member) Default Company* (also shown as
   *Member-Only Default Company Page*). Searching by name returns look-alike Pages; the
   URL avoids them. Do not create a Page.
4. Upload a logo, accept the legal agreement, click **Create app**.
5. **Products** tab: **Member Data Portability API (Member)** must be listed with an
   active **Request access** button. Click it and accept the terms; access is granted
   immediately. If the product is missing or its button is disabled, the app is linked to
   another Page: delete the app and start again at step 1. If LinkedIn asks for a privacy
   policy URL, add it in the **Settings** tab (any page you control).
6. **Auth** tab → add the same redirect URL as in 2.3.
7. Token generator → select this app. The only scope offered is
   **r_dma_portability_self_serve**; if you see `openid`, `profile` or others, the wrong
   app is selected. **Request access token** → read the consent text → **Allow** →
   **Copy token**. A consent error means your profile location is outside the
   EU/EEA/Switzerland.

After your first consent LinkedIn starts building a snapshot of your data. Some sections
can take a while to appear; until then the server returns an empty result with a note.

## Part 4 — Write `.env`

```bash
cd ~/git/mcp-linkedin
cp .env.example .env
chmod 600 .env
${EDITOR:-vim} .env
```

Set the values, one per line, without quotes or spaces around `=`:

```dotenv
LINKEDIN_ACCESS_TOKEN=AQ...
LINKEDIN_PORTABILITY_TOKEN=AQ...
# true blocks publishing; set false when linkedin_create_post should post
LINKEDIN_READONLY=true
LINKEDIN_TIMEOUT=30
```

- Paste tokens in the editor, not on the command line (shell history) and not into an AI
  chat (transcripts are stored).
- `.env` is listed in `.gitignore`; never commit it.

## Part 5 — Verify

The quickest check runs from any configured MCP client: ask it to call
`linkedin_auth_status` with `verify=true`. It sends one request per token and reports
`valid`, or an error that names the problem (expired token, the same token in both
variables, a portability token from the wrong app).

Without an MCP client, load the variables into the current shell (the commands print your
identity and headline, not the tokens):

```bash
set -a; . ./.env; set +a

curl -sS -w '\nHTTP %{http_code}\n' \
  -H "Authorization: Bearer $LINKEDIN_ACCESS_TOKEN" \
  https://api.linkedin.com/v2/userinfo

curl -sS -w '\nHTTP %{http_code}\n' \
  -H "Authorization: Bearer $LINKEDIN_PORTABILITY_TOKEN" \
  -H "Linkedin-Version: 202312" \
  "https://api.linkedin.com/rest/memberSnapshotData?q=criteria&domain=PROFILE"
```

Expected: HTTP 200 with your name and email, then HTTP 200 with your profile fields
(`Headline`, `Summary`, …). See [Troubleshooting](#troubleshooting) for other results.

The same check through the server's own client:

```bash
.venv/bin/python - <<'EOF'
from dotenv import load_dotenv

load_dotenv()
from mcp_linkedin.api_client import LinkedInAPIClient
from mcp_linkedin.config import Config

client = LinkedInAPIClient(Config.from_env())
print("member token:", client.get_userinfo().get("name"))
records = client.get_snapshot("PROFILE", max_pages=2)["records"]
print("portability token:", records[0].get("Headline") if records else "snapshot not ready yet")
EOF
```

Optional expiry check: paste the token into the
[Token Inspector](https://www.linkedin.com/developers/tools/oauth/token-inspector), or call
the introspection endpoint with the app's Client ID and Client Secret:

```bash
read -rp "Client ID: " CLIENT_ID; read -rsp "Client secret: " CLIENT_SECRET; echo
curl -sS -X POST https://www.linkedin.com/oauth/v2/introspectToken \
  --data-urlencode "client_id=$CLIENT_ID" \
  --data-urlencode "client_secret=$CLIENT_SECRET" \
  --data-urlencode "token=$LINKEDIN_ACCESS_TOKEN"
```

The response contains `active`, `status`, `scope` and `expires_at` (Unix time; convert
with `date -d @<expires_at>`).

## Part 6 — Use it from the MCP clients

Start the server with `--env-file /absolute/path/to/mcp-linkedin/.env` (see the client
configuration in the README and `examples/`). In the client, call `linkedin_auth_status`:
both tokens should report `"configured": true`.

## Renewal (every 60 days)

Self-serve apps cannot refresh tokens programmatically (refresh tokens are partner-only).
Before a token expires:

1. Token generator → member app → the same four scopes → **Allow** → copy → replace
   `LINKEDIN_ACCESS_TOKEN` in `.env`.
2. Do the same for the portability app when its token expires.
3. Restart the MCP client (or the container) so the server rereads `.env`.

## Alternative: manual OAuth flow

Use this only if the token generator is unavailable. It still needs the browser for the
consent screen.

1. Add an absolute HTTPS redirect URL you control to the app's **Auth** tab, e.g.
   `https://opentree.cz/oauth/linkedin`. The page does not need to exist; you only read
   the address bar.
2. Open in the browser (one line; replace `<CLIENT_ID>` and `<RANDOM>`):

   ```text
   https://www.linkedin.com/oauth/v2/authorization?response_type=code&client_id=<CLIENT_ID>&redirect_uri=https%3A%2F%2Fopentree.cz%2Foauth%2Flinkedin&state=<RANDOM>&scope=openid%20profile%20email%20w_member_social
   ```

3. Click **Allow**. The browser opens `https://opentree.cz/oauth/linkedin?code=…&state=…`.
   Check that `state` matches `<RANDOM>` and copy `code` (valid for 30 minutes).
4. Exchange the code for a token:

   ```bash
   read -rsp "Client secret: " CLIENT_SECRET; echo
   curl -sS -X POST https://www.linkedin.com/oauth/v2/accessToken \
     --data-urlencode grant_type=authorization_code \
     --data-urlencode "code=<CODE>" \
     --data-urlencode "client_id=<CLIENT_ID>" \
     --data-urlencode "client_secret=$CLIENT_SECRET" \
     --data-urlencode "redirect_uri=https://opentree.cz/oauth/linkedin"
   ```

   The response contains `access_token` and `expires_in` (5184000 seconds = 60 days).

## Browser agents (Claude in Chrome and similar)

A browser agent such as the Claude in Chrome extension can open these pages and fill in
the forms in your signed-in Chrome, but this guide keeps the steps manual:

- The legal confirmations (Page authority, API Terms of Use, product terms) and the OAuth
  **Allow** are your decisions; do them yourself.
- A token read by an agent ends up in the AI transcript. It is a credential that can post
  as you, so it should go straight from LinkedIn's **Copy token** button into `.env`.
- The LinkedIn User Agreement (section 8.2) prohibits bots and other unauthorized
  automated access to LinkedIn. That is why this project avoids browser automation.
- Claude in Chrome works with Claude's own apps (Claude Code, claude.ai). It is not
  available in OpenCode sessions.

Automation fits after the browser steps: the checks in Part 5 and a reminder before the
tokens expire.

## Revoke access

LinkedIn → **Me** → **Settings & Privacy** → **Data privacy** → *Other applications* →
**Permitted services** → **Remove** next to the app. Deleting the app in the Developer
Portal also ends its access.

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| **Request access** greyed out, mentions Member Data Portability | App linked to the portability default page | Create a new app linked to your own Page |
| **Member Data Portability API (Member)** missing, or its **Request access** disabled | App linked to a Page other than the portability default Page (often a look-alike picked by name) | Create a new app and paste the Page URL from Part 3, step 3 |
| Consent screen fails for the portability app | Profile location outside the EU/EEA/Switzerland | Set the location on your LinkedIn profile, then generate the token again |
| Token generator reports a redirect URI error | Redirect URL missing on the app | Add `https://www.linkedin.com/developers/tools/oauth/redirect` (Auth tab) |
| HTTP 401 | Token expired or revoked, or replaced by a token with different scopes | Generate a new token with the full scope set |
| HTTP 403 on `/v2/userinfo` or posting | Product missing on the member app | Products tab → add it, then generate a new token |
| HTTP 403 on `memberSnapshotData` | Token from the wrong app, or member outside the EU/EEA/Switzerland | Use the portability app's token |
| Both variables hold the same token | The member token was pasted twice | Generate the portability token from the portability app |
| The portability token can read `/v2/userinfo`, but snapshot calls return 403 | It was generated from an app without *Member Data Portability API (Member)*, e.g. an app linked to your own Page; the token generator then offers `openid`, `profile`, … instead of only `r_dma_portability_self_serve` | Create a new app linked to *Member Data Portability (Member) Default Company* (an app's Page cannot be changed) |
| HTTP 426 | Unsupported `Linkedin-Version` | Must be `202312` (the server sends it) |
| `No data found for this memberId` | Snapshot not built yet, or the section is empty | Wait and retry |
