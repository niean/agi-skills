# OPA (OP Agent) HTTP Communication Protocol

Hermes communicates with OPA through odin-ai's HTTP proxy layer.

## Architecture

```
Hermes (local) → CGW → odin-ai (proxy) → op-agent (backend Agent runtime)
```

## Endpoints

| Environment | Base URL |
|-------------|----------|
| Test | `https://test353.zuoyebang.cc/agi/api/v1/op/chat` |
| Production | `https://cgw.op.zuoyebang.cc/agi/api/v1/op/chat` |

Key: the `/agi` prefix is the CGW route namespace (discovered from odin-fe `baseUrl.js`).

## Authentication

- Header: `X-Ips-Token: <IPS_SESSION_VALUE>`
- Token stored at: `~/.claude/settings.json` → `env.ANTHROPIC_AUTH_TOKEN`
- Token prefixes: `zyb-` (old) or `IPS_` (new)
- Validity: ~7 days

### Token Refresh

Two methods:
1. `zcode login --force` (simplest)
2. IPS OAuth2 flow:
   - client_id: `inf-claudecode`
   - redirect_uri: `https://ccproxy.zuoyebang.cc/zcode-auth/api/callback`
   - Authorize: `https://ips.zuoyebang.cc/api/oauth2/authorize?client_id=inf-claudecode&response_type=code&redirect_uri=...&state=STATE`
   - Poll: `https://ccproxy.zuoyebang.cc/zcode-auth/api/poll?state=STATE`
   - Poll returns JSON with `sessionId` field once user authorizes in browser

## Request Format

```http
POST /agi/api/v1/op/chat
Content-Type: application/json
X-Ips-Token: IPS_xxx...
X-Chat-Channel: hermes-agent

{
  "question": "用户的问题",
  "stream": true,
  "newSession": false,
  "sessionId": "optional-previous-session-id"
}
```

- `newSession: true` starts fresh context
- `sessionId` continues a previous conversation (returned in first SSE frame)

## SSE Response Protocol

Response is `text/event-stream`:

```
data: {"sessionId":"abc123"}       ← first frame: session identifier
data: {"content":"部分回答"}        ← content frames (many)
data: {"content":"继续"}
data: [DONE]                       ← terminator
```

Parse rules:
- Lines starting with `data: ` carry payload
- First JSON frame with `sessionId` → save for session continuity
- Frames with `content` → concatenate for full answer
- `data: [DONE]` → stream complete
- Empty lines between frames (SSE spec)

## Hermes Plugin Location

`~/.hermes/plugins/opa-client/` with files:
- `plugin.yaml` — metadata
- `__init__.py` — registers toolset "opa" with tool "ask_opa"
- `schemas.py` — tool parameter schema
- `tools.py` — HTTP+SSE logic, token discovery, session persistence
- `state.json` — runtime session_id storage

## Pitfalls

1. **CGW prefix** — Without `/agi` prefix you get 404. Frontend code (`baseUrl.js`) is the source of truth.
2. **Token expiry** — 401/403 means token expired. Run `zcode login --force` to refresh.
3. **SSE parsing** — Don't use `requests` stream naively; parse line-by-line, handle `data: ` prefix stripping.
4. **Session state** — OPA maintains conversation context via sessionId. Losing it means losing context.
5. **Timeout** — OPA can take 30-60s for complex queries. Set HTTP timeout ≥ 120s.
6. **odin-ai permission** — `X-Chat-Channel` must be in odin-ai's allowed list (see `permission.go`). "hermes-agent" was added.
