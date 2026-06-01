# OPA Backend Caching Pitfall

## Problem

OPA (odin-ai) can return stale work-order data — e.g. showing already-completed orders (status "已完成") in the pending-approval list. This was observed 2026-05-28 when CM26728115 appeared in the "待审批" response despite having been fully approved and closed 2+ hours prior.

## Root Cause

Two potential layers:
1. **HTTP/proxy caching** — CGW gateway or intermediate proxy serving cached SSE responses for identical request bodies.
2. **OPA agent session context** — sticky session (`sessionId`) causes the OPA agent to reuse prior tool-call results from conversation memory instead of re-querying the Odin API fresh.

## Fix Applied (opa-client plugin)

File: `~/.hermes/plugins/opa-client/tools.py`

1. **Request body timestamp** — every request includes `"timestamp": int(time.time() * 1000)` to make the body unique, defeating proxy-level response caching.
2. **No-cache headers** — `Cache-Control: no-cache, no-store` + `Pragma: no-cache` added to all requests.

## If Stale Data Persists

If the above doesn't solve it, the issue is OPA's agent-level caching (it remembers prior answers in the session). Mitigation:
- Pass `new_session=true` to force a fresh OPA session when querying work-order lists.
- Alternatively, phrase queries differently each time (the timestamp in body helps but OPA's agent may still use its conversation context).

## Verification

After querying the list, if any order looks suspicious (e.g. user says "that one is already done"), query that specific order's detail (`查看工单 CM... 的详情`) — the detail endpoint is more authoritative and will show the actual current status.

## Field Accuracy Issues

Beyond stale list data, OPA can misinterpret specific work-order fields:

- **Odin权限申请 有效期**：OPA has been observed reporting "永久有效" for a permission request that was actually set to 1天 on the Odin UI. The "有效期类型" field returned by OPA may not accurately reflect the source-of-truth in Odin's database. When rule 5 (有效时长<=1周) encounters ambiguous or "永久" results, err on the side of skipping rather than auto-approving.
