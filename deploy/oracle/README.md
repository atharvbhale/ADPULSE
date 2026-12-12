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

Create two DNS A records pointing to the VM's public IPv4 address: `api-origin.your-domain.example` and `hooks.your-domain.example`. For the simplest Caddy ACME setup, use DNS-only while Caddy obtains and renews both certificates; ensure ports 80 and 443 reach the VM. Both hostnames must resolve publicly before starting Caddy.

Set `ADPULSE_API_HOST` and `N8N_WEBHOOK_HOST` in the VM's `.env` to these exact hostnames. Caddy terminates HTTPS for both. It forwards the API host to FastAPI, but forwards only the `POST /webhook/adpulse-creative-intelligence` path on the n8n webhook hostname; all other paths and methods on that host return 404. The n8n editor and REST API are not publicly exposed. The browser frontend reaches FastAPI only through the Cloudflare Pages Function.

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
- `N8N_WEBHOOK_HOST`: the n8n DNS hostname from step 2.
- `ALLOWED_ORIGINS`: the exact Cloudflare Pages HTTPS origin, with no trailing slash.
- `PROXY_SHARED_SECRET`: random value of at least 32 characters; this must match the Cloudflare Pages secret below.
- `MEDIA_STORAGE_BACKEND=s3` and the private Cloudflare R2 endpoint, bucket and credentials.
- `GEMINI_API_KEY`: needed for AI analysis.
- `ENVIRONMENT=production`, `SESSION_COOKIE_SECURE=true` and `SESSION_COOKIE_SAMESITE=lax`.

Keep the R2 bucket private. Do not use an R2 public bucket or place any credentials in `VITE_*` variables.

## 5. Configure Cloudflare Pages

The Pages Functions proxy must be deployed with the frontend. Choose the deployment path that matches how your existing Pages project was created:

**Option A — existing Git-integrated Pages project**

- Keep the current GitHub integration and production branch unchanged for now.
- Set project root directory to `frontend`.
- Build command: `npm run build`.
- Build output directory: `dist`.
- Build variable: `VITE_API_URL=/api/v1`.
- Pushes to `deployment` should create a Preview deployment. Use that preview to test the changes before merging anything into `main`.

**Option B — existing Direct Upload Pages project**

Cloudflare does not let an existing Direct Upload project switch to Git integration. Dashboard drag-and-drop uploads do not compile a `functions/` directory, but Wrangler Direct Upload does. Run the deploy from the `frontend` directory so Wrangler can see the `functions/` folder:

PowerShell on Windows:

```powershell
cd frontend
npm ci
$env:VITE_API_URL = "/api/v1"
npm run build
npx wrangler login
npx wrangler pages deploy dist --project-name YOUR_EXISTING_PAGES_PROJECT --branch deployment
```

This creates a branch Preview deployment on the existing Pages project. Keep using your existing production build until the Preview is tested. Alternatively, create a separate Git-integrated Pages project if you prefer automatic branch builds; you would then need to attach the intended domain to that project during cutover.

**Configure Function variables and secrets**

In **Settings → Variables and Secrets**, configure both **Preview** and **Production** environments:

- `ADPULSE_API_ORIGIN` = `https://` followed by the exact `ADPULSE_API_HOST` value.
- `ADPULSE_PROXY_SECRET` = the same random value as backend `PROXY_SHARED_SECRET`. Store it as a secret, not a public build variable.

The Preview and Production values can use the same API origin and secret. Never put the secret in a `VITE_*` variable.

The Functions in `frontend/functions` route `/api/*`, `/health` and `/ready` to the API origin. The proxy preserves cookies, CSRF headers, upload streams, byte-range video playback and upstream response headers. The backend rejects production application requests that do not include the proxy-injected secret header. This makes browser authentication same-origin and avoids third-party-cookie blocking on mobile browsers.

For the first Preview test, add the exact generated Preview URL to backend `ALLOWED_ORIGINS`. For final production, add the exact production Pages origin too. Separate them with commas, with no trailing slashes, for example:

```dotenv
ALLOWED_ORIGINS=https://deployment.YOUR-PROJECT.pages.dev,https://YOUR-PROJECT.pages.dev
```

Use the actual URLs shown in Cloudflare; do not assume the preview hostname.

Set Pages Functions quota exhaustion behavior to **fail closed**. Pages Functions count toward the Workers Free quota (currently 100,000 requests/day). Cloudflare Free also enforces a 100 MB incoming request-body limit; ADPULSE caps video files at 90 MiB to leave multipart overhead. Monitor function request usage if multiple users or frequent analysis polling are expected.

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

The one-off `migrate` service upgrades the database first; the API waits for successful migration and the worker waits for API health. The frontend container is disabled by the Oracle overlay because Cloudflare Pages serves the UI. PostgreSQL, API port 8000 and n8n's raw port 5678 remain bound to localhost/private Compose networking; Caddy exposes only ports 80/443. The Caddy overlay serves both `https://ADPULSE_API_HOST` and `https://N8N_WEBHOOK_HOST`.

The public hostname serves only n8n webhook routes. The existing workflow uses the `adpulse-creative-intelligence` POST webhook, so its production URL is `https://hooks.your-domain.example/webhook/adpulse-creative-intelligence` after the workflow is imported and activated. The editor and REST API are private on the VM; administer n8n with the SSH tunnel below. Gotenberg remains private to the Docker network and is reached by n8n at `http://gotenberg:3000`.

On first login to the n8n editor, create the owner account and secure it with a strong unique password. Import `n8n/workflows/adpulse-apify-gemini-report.json` from this repository. Create and assign the required credentials to the nodes according to the workflow notes:

- **Apify Header Auth:** header name `Authorization`, value `Bearer YOUR_APIFY_TOKEN`; assign to the Apify actor start, run-status and dataset HTTP nodes.
- **Gemini Header Auth:** header name `x-goog-api-key`, value your Gemini API key; assign to the Gemini generation HTTP node.
- **ADPULSE Webhook Header Auth:** a separate, long random secret with a header name such as `X-ADPULSE-Webhook-Secret`; set this on the `ADPULSE Intake` Webhook trigger before activation and require callers to send it. Do not reuse the Pages proxy secret or put any credential in the exported workflow file.

Confirm the workflow's Gotenberg node still points to `http://gotenberg:3000/forms/chromium/convert/html`. Save the workflow, activate it only after all three credential assignments are complete, and test the live URL with one authenticated request and one request without the webhook header (the latter must be rejected). Test one full run and verify the PDF response before giving the webhook URL to other callers. Run `docker compose --file docker-compose.yml --file docker-compose.oracle.yml exec n8n n8n audit` after setup and remediate unprotected webhooks and risky nodes before wider use.

Before activating the imported ADPULSE workflow, protect its public Webhook trigger. In n8n, create a dedicated **Header Auth** credential with a long random header value (use a header name such as `X-ADPULSE-Webhook-Secret`), open the `ADPULSE Intake` Webhook node, set **Authentication → Header Auth**, and select that credential. Configure the external caller to send the same header. Keep this secret separate from `PROXY_SHARED_SECRET` and do not put it in the workflow JSON or Git. Do not activate the webhook while its Authentication setting is `None`; otherwise anyone who discovers the URL could trigger Apify/Gemini usage. After saving, activate the workflow and test one authenticated request and one request without the header (the latter must be rejected).

The n8n editor stays bound to host loopback only. To administer n8n, open an SSH tunnel:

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
- Keep the host patched, restrict SSH to your IP, keep 5432/8000/5678 private, and rotate the shared proxy secret together in Cloudflare Pages and the API/worker environment. Only the single production ADPULSE POST webhook path is exposed on the public n8n hostname. Keep Header Auth enabled on the workflow trigger and run the n8n security audit after importing workflows.
- This deployment guide does not provision an OCI account, VM, R2 bucket, DNS records or Cloudflare settings. Those steps require access to the user's own accounts and explicit setup.
