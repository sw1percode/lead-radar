# 5. Publish through a dedicated Cloudflare Tunnel

Date: 2026-12-04 · Status: accepted

## Context
The Oracle VM (arm64) already runs another project, `zarko`, with its own Cloudflare Tunnel. Lead Radar must
not touch it and must not open ports 80 or 443. The original plan used Caddy on the VM for HTTPS. The
public domain is `useleadradar.dev`. n8n's editor must not be reachable by everyone, but Telegram has to
reach n8n webhooks without logging in.

## Decision
A separate `cloudflared` container, in Lead Radar's own compose project and network, connects outbound to
its own tunnel (`CLOUDFLARE_TUNNEL_TOKEN`). No service publishes a host port in prod. The tunnel sends the
whole apex host to the dashboard's nginx, which proxies `/api/*` to the API, so the dashboard and its API share
one origin and need no CORS. Ingress:

| Hostname | Path | Service | Access |
|---|---|---|---|
| `useleadradar.dev` | all | `dashboard:80` (nginx) | public |
| ↳ inside nginx | `/api/*` | `api:8000`, path unchanged | public; read endpoints only, writes need `API_TOKEN` |
| ↳ inside nginx | everything else | dashboard static files | public |
| `n8n.useleadradar.dev` | all | `n8n:5678` | Cloudflare Access login |
| `hooks.useleadradar.dev` | `^/webhook/` | `n8n:5678` | public, for Telegram callbacks |
| `hooks.useleadradar.dev` | anything else | `http_status:404` | — |

n8n runs with `N8N_HOST=n8n.useleadradar.dev`, `WEBHOOK_URL=https://hooks.useleadradar.dev/` and secure cookies.

## Alternatives
- **Caddy on the VM.** Needs ports 80/443, which would collide with the existing setup and widen the attack
  surface.
- **Routing through the `zarko` tunnel.** Couples two projects, so a change for one can break the other.
- **One hostname for n8n and its webhooks.** Cloudflare Access would then block Telegram, or the editor
  would be public.

## Consequences
- No open inbound ports and no certificates to renew; TLS ends at Cloudflare.
- The dashboard is public, so the API exposes only read endpoints without a token. Collect, process and
  feedback stay token-protected and are called by n8n over the internal network.
- The prod compose file must not publish ports, so it cannot clash with `zarko` on the host.
- Webhook paths `/webhook-test/` are not routed in prod; test webhooks run locally.
- Cloudflare becomes a dependency: an outage there takes the site down.
