# Oracle Always Free deployment target

This directory contains an optional production overlay for an ARM64 Oracle VM. It is not a deployed environment. It keeps the current FastAPI API, database-backed worker, PostgreSQL, n8n and Gotenberg Compose services, while Cloudflare Pages continues to serve the frontend.

## Why this topology

The worker is a long-running database poller. It should not be placed on a scale-to-zero web service or a run-to-completion job. A single always-on VM can run the API, database, worker, n8n and Gotenberg together. Uploaded assets live in a private R2 bucket, not on the VM's container filesystem.

Oracle's published Always Free allowance currently includes an Ampere A1 VM allocation equivalent to 2 OCPUs and 12 GB RAM, plus 200 GB of combined boot/block volume capacity and up to 10 TB/month outbound transfer. These resources must be created in the tenancy's home region. Capacity is not guaranteed; OCI may report "out of host capacity". OCI also reserves the right to reclaim an Always Free compute instance it considers idle if CPU, network and (for A1) memory utilization stay below its published thresholds over a seven-day period. This is suitable for a low-volume demo, not a production availability guarantee.

Do not create paid shapes, paid storage, managed load balancers or paid services accidentally. Verify that the Console marks each chosen resource as Always Free and inspect the cost estimate before creating it. Account verification may require a payment card; Always Free usage itself is not the same as a guarantee that every network/storage item will be free in every account.

## 1. Create the VM

In OCI Console:

1. Create an account and select the intended home region carefully. Always Free compute/storage must be provisioned in that region.
2. Create a VM instance using **VM.Standard.A1.Flex**, an Always Free-eligible Ubuntu ARM64 image, and no more than **2 OCPUs / 12 GB RAM** in total. A single VM with 2 OCPUs and 12 GB is the simplest layout.
3. Use a boot volume of around 100 GB (or smaller if desired) and keep total boot + block volumes within the Always Free 200 GB allowance.
4. Assign a public IPv4 address and configure an internet gateway/public subnet. Review any public-IP/network line items in the Console before confirming.
5. In the VCN security list or network security group, allow inbound TCP 22 only from your own IP, and TCP 80/443 for the HTTPS API origin. Do not open 5432, 8000, 5678 or 3000 to the Internet.
6. Save the VM's public IP and SSH private key securely.

If A1 capacity is unavailable in your home region, do not switch to a paid shape without checking pricing. Retry later or use a low-cost paid VM instead.

## 2. Prepare DNS and HTTPS

Create two DNS A records pointing to the VM's public IPv4 address: `api-origin.your-domain.example` and `n8n.your-domain.example`. For the simplest Caddy ACME setup, use DNS-only while Caddy obtains and renews both certificates; ensure ports 80 and 443 reach the VM. Both hostnames must resolve publicly before starting Caddy.

Set `ADPULSE_API_HOST` and `N8N_PUBLIC_HOST` in the VM's `.env` to these exact hostnames. Caddy terminates HTTPS and forwards the API host privately to FastAPI and the n8n host privately to n8n. The browser frontend reaches FastAPI only through the Cloudflare Pages Function. External automation clients call the n8n webhook using the public n8n HTTPS hostname.

## 3. Install Docker Engine on Ubuntu ARM64

Connect over SSH, then run:

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"
```

Sign out and reconnect so the Docker group membership takes effect. Confirm:

```bash
docker version
docker compose version
uname -m
```

The architecture should report `aarch64` or `arm64`.

## 4. Configure the ADPULSE environment

Clone the isolated deployment branch:

```bash
git clone --branch deployment https://github.com/atharvbhale/ADPULSE.git
cd ADPULSE
cp .env.oracle.example .env
nano .env
```

Replace every placeholder in `.env`. Generate independent long random values for `POSTGRES_PASSWORD`, `PROXY_SHARED_SECRET` and `N8N_ENCRYPTION_KEY` (for example, use `openssl rand -hex 32` three separate times). Keep the real `.env` only on the VM; never commit or share it.

Required values:

- `ADPULSE_API_HOST`: the API DNS hostname from step 2.
- `N8N_PUBLIC_HOST`: the n8n DNS hostname from step 2.
- `ALLOWED_ORIGINS`: the exact Cloudflare Pages HTTPS origin, with no trailing slash.
- `PROXY_SHARED_SECRET`: random value of at least 32 characters; this must match the Cloudflare Pages secret below.
- `MEDIA_STORAGE_BACKEND=s3` and the private Cloudflare R2 endpoint, bucket and credentials.
- `GEMINI_API_KEY`: needed for AI analysis.
- `ENVIRONMENT=production`, `SESSION_COOKIE_SECURE=true` and `SESSION_COOKIE_SAMESITE=lax`.

Keep the R2 bucket private. Do not use an R2 public bucket or place any credentials in `VITE_*` variables.

## 5. Configure Cloudflare Pages

The Pages project needs Git integration because Pages Functions are not supported by Direct Upload. Configure:

- Project root directory: `frontend`
- Build command: `npm run build`
- Build output directory: `dist`
- Build variable: `VITE_API_URL=/api/v1`

In **Settings → Variables and Secrets**, add the Production bindings:

- `ADPULSE_API_ORIGIN` = `https://` followed by the exact `ADPULSE_API_HOST` value.
- `ADPULSE_PROXY_SECRET` = the same random value as `PROXY_SHARED_SECRET` in the VM's `.env`. Store this as a secret, not a public build variable.

The functions in `frontend/functions` route `/api/*`, `/health` and `/ready` to the API origin. The proxy preserves cookies, CSRF headers, upload streams, byte-range video playback and upstream response headers. The backend rejects production application requests that do not include the proxy-injected secret header. This makes browser authentication same-origin and avoids third-party cookie blocking on mobile browsers.

Set Pages Functions quota exhaustion behavior to **fail closed**. The Free plan's Functions requests share the Workers Free quota (currently 100,000 requests/day). Cloudflare Free also enforces a 100 MB incoming request-body limit; ADPULSE caps video files at 90 MiB to leave multipart overhead. Monitor function request usage if multiple users or frequent analysis polling are expected.

## 6. Start the production stack

Validate the Compose files before starting:

```bash
docker compose --file docker-compose.yml --file docker-compose.oracle.yml config --quiet
```

Start the API/database/worker/automation stack and Caddy:

```bash
docker compose --file docker-compose.yml --file docker-compose.oracle.yml up --build -d
docker compose --file docker-compose.yml --file docker-compose.oracle.yml ps
docker compose --file docker-compose.yml --file docker-compose.oracle.yml logs -f migrate api worker caddy
```

The one-off `migrate` service upgrades the database first; the API waits for successful migration and the worker waits for API health. The frontend container is disabled by the Oracle overlay because Cloudflare Pages serves the UI. PostgreSQL, API port 8000 and n8n's raw port 5678 remain bound to localhost/private Compose networking; Caddy exposes only ports 80/443. The Caddy overlay serves both `https://ADPULSE_API_HOST` and `https://N8N_PUBLIC_HOST`.

The n8n editor and webhook endpoints are available through `https://N8N_PUBLIC_HOST`. n8n has its own owner login; create a strong owner account during the initial setup and do not disable authentication. The existing workflow uses the `adpulse-creative-intelligence` POST webhook, so its production URL is `https://N8N_PUBLIC_HOST/webhook/adpulse-creative-intelligence` after the workflow is imported and activated. Test the webhook with the expected JSON payload; the test URL shown in the editor is different and is only for manual listening mode. Keep the n8n editor credentials private and enable 2FA if available. Run `docker compose --file docker-compose.yml --file docker-compose.oracle.yml exec n8n n8n audit` after setup and remediate exposed/unprotected webhooks and risky nodes before wider use. Gotenberg remains private to the Docker network and is reached by n8n at `http://gotenberg:3000`.

Before activating the imported ADPULSE workflow, protect its public Webhook trigger. In n8n, create a dedicated **Header Auth** credential with a long random header value (use a header name such as `X-ADPULSE-Webhook-Secret`), open the `ADPULSE Intake` Webhook node, set **Authentication → Header Auth**, and select that credential. Configure the external caller to send the same header. Keep this secret separate from `PROXY_SHARED_SECRET` and do not put it in the workflow JSON or Git. Do not activate the webhook while its Authentication setting is `None`; otherwise anyone who discovers the URL could trigger Apify/Gemini usage. After saving, activate the workflow and test one authenticated request and one request without the header (the latter must be rejected).

The n8n process also keeps its host-loopback binding for emergency administration. To reach it without using the public hostname, open an SSH tunnel:

```bash
ssh -L 5678:127.0.0.1:5678 ubuntu@YOUR_VM_PUBLIC_IP
```

Then browse to `http://localhost:5678`.

Check locally on the VM:

```bash
curl -fsS http://127.0.0.1:8000/health
curl -fsS http://127.0.0.1:8000/ready
curl -fsS https://$ADPULSE_API_HOST/health
```

Then open the Cloudflare Pages URL and test registration/login, refresh, CSRF-protected writes, uploads, video seeking, analysis completion, historical media and mobile Safari/Chrome.

## 7. Existing local data

For a brand-new install, start at step 6. If the existing local ADPULSE database contains user data, back it up before deployment and restore it into the VM's PostgreSQL before running the migration service. If local media exists, retain a copy of the old `MEDIA_DIR`/Docker media volume and run `backend/scripts/migrate_media_to_s3.py` against the restored database and R2 before switching traffic. The script checks each asset's stored byte size and SHA-256, copies to the same storage key, verifies the object and never deletes the source files. Follow the media migration section in `DEPLOYMENT.md`; do not delete old volumes until the deployed app has passed verification.

## Operations and limitations

- Update the app by pulling the `deployment` branch and rebuilding with the same two Compose files. Back up PostgreSQL and R2 data first.
- Do not run `docker compose down -v`; it deletes database, n8n and Caddy volumes.
- Review `docker compose logs`, disk, memory, Docker image growth and Oracle usage periodically. Configure budget alerts where available.
- The VM is a single point of failure. The free tier has no high-availability or support SLA. Oracle may reclaim an idle Always Free VM under its published utilization rules, and A1 capacity may be unavailable.
- Keep the host patched, restrict SSH to your IP, keep 5432/8000/5678 private, and rotate the shared proxy secret together in Cloudflare Pages and the API/worker environment. The public n8n hostname is deliberately exposed for webhook delivery, so retain n8n authentication and run its security audit after importing workflows.
- This deployment guide does not provision an OCI account, VM, R2 bucket, DNS records or Cloudflare settings. Those steps require access to the user's own accounts and explicit setup.
