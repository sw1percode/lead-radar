# Deploy

Lead Radar runs as one Docker Compose project (`docker-compose.prod.yml`) on an arm64 Oracle VM with
Ubuntu 24.04. The VM also runs `zarko`: Lead Radar publishes no host ports and has its own tunnel, networks
and volumes, so the two never touch. Background: [ADR 0005](adr/0005-cloudflare-tunnel-deploy.md).

## 1. VM, once

Docker Engine with the Compose plugin, and rsync, must be installed. Add 4 GB of swap unless
`swapon --show` already lists some (n8n and image builds spike memory):

```bash
sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile
sudo mkswap /swapfile && sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
echo 'vm.swappiness=10' | sudo tee /etc/sysctl.d/99-swappiness.conf && sudo sysctl --system
```

## 2. Cloudflare Zero Trust, once

1. **Networks → Tunnels → Create a tunnel**, type Cloudflared, name `lead-radar`. Copy the token into
   `CLOUDFLARE_TUNNEL_TOKEN` in the server's `.env`. Skip the connector install step: the `cloudflared`
   container is the connector.
2. **Public hostnames** of that tunnel:

   | Hostname | Path | Service |
   |---|---|---|
   | `useleadradar.dev` | | `http://dashboard:80` |
   | `n8n.useleadradar.dev` | | `http://n8n:5678` |
   | `hooks.useleadradar.dev` | `^/webhook/` | `http://n8n:5678` |

   The dashboard's nginx proxies `/api/*` to `api:8000`, so the API needs no hostname of its own.
   Requests that match no rule, such as any other path on `hooks.`, get the tunnel's catch-all 404.
3. **Access → Applications → Add → Self-hosted** for `n8n.useleadradar.dev`, with one Allow policy:
   Include → Emails → the owner's email. Leave `useleadradar.dev` and `hooks.useleadradar.dev` outside
   Access: the dashboard is public, and Telegram must reach the webhooks without a login.

## 3. Secrets, once

Copy a filled `.env` to `~/lead-radar/.env` on the VM (`chmod 600`). Use prod values, not the local ones:
new passwords, `API_TOKEN` and `N8N_ENCRYPTION_KEY` (`openssl rand -hex 32`). Delete the inline comment of
every key you leave empty: Compose would read `KEY=   # note` as the value `# note`, and the deploy script
refuses such a file. Back up `N8N_ENCRYPTION_KEY`: without it the stored n8n credentials are lost.

## 4. Deploy

From the repo root, with `DEPLOY_HOST`, `DEPLOY_USER` and `DOMAIN` in the local `.env`:

```bash
make deploy
```

It builds the dashboard locally, rsyncs the repo to `~/lead-radar` (without `.env`, `.git`, `node_modules`,
`.venv` and local-only files), then on the VM runs `docker compose -f docker-compose.prod.yml build` and
`up -d --wait`, which applies migrations through the one-shot `migrate` service. It finishes by checking the
API's `/health` inside the VM and `https://useleadradar.dev/healthz` through the tunnel. Re-running it is safe.

On the VM, the usual commands need the prod file: `docker compose -f docker-compose.prod.yml ps`, `logs --tail
100 api`. Never run `docker system prune` or `down -v` there: they would also hit `zarko`.

## 5. n8n workflows and credentials

Workflows are in the repo (`n8n/workflows/`) and arrive with every deploy. Import them on the VM:

```bash
cd ~/lead-radar && COMPOSE_FILE=docker-compose.prod.yml ./scripts/n8n-import.sh
```

Credentials are not in the repo and are encrypted with each instance's own key, so create them by hand in
the prod editor (`https://n8n.useleadradar.dev`) under the same names as locally; imported workflows relink
by name. Telegram triggers register their webhook on activation, so activate the workflows only after
`hooks.useleadradar.dev` answers.
