# Deploying Rowhouse on Render

Rowhouse deploys cleanly as two Render services defined in [render.yaml](../render.yaml):

1. **`rowhouse-api`** — Python Web Service running FastAPI, SQLite, and local dataset storage.
2. **`rowhouse-web`** — Static Site serving the built React + Vite frontend with SPA rewrite rules (`/* -> /index.html`).

> **Important:** The backend service must **not** set `rootDir: backend`, because the bundled sample dataset lives at `samples/retail_sales.csv` in the repository root. The Blueprint commands already run from the repo root.

## Persistent Storage & Plan Requirements

SQLite and uploaded CSV/XLSX files require persistent disk storage so data survives restarts and redeployments:

| Plan | Compute | Persistent Disk | Behavior |
| --- | --- | --- | --- |
| **Starter + 1 GB Disk** *(recommended)* | `$7/mo` | `$0.25/GB/mo` (`~$7.25/mo` total) | Always-on; SQLite + uploads persist at `/var/data` |
| **Free tier** | `$0/mo` | Not supported | Sleeps after 15 min idle; **SQLite & uploads reset on restart/redeploy** |

Static Sites are **free** on Render.

## Security Note

Rowhouse is currently a single-user workspace with no authentication layer. Avoid uploading sensitive or private datasets to a publicly reachable URL without adding access control first.

## Deploy via Render Blueprint

1. Sign in to [Render](https://dashboard.render.com) and click **New + → Blueprint**.
2. Connect the GitHub repository `v3ravani/rowhouse` (`main` branch).
3. Render reads `render.yaml` and prompts for the `sync: false` environment variables:
   - On `rowhouse-api`:
     - `ADAPTION_API_KEY`: your Adaption API key (keep secret).
     - `CORS_ORIGINS`: your frontend URL once assigned (e.g., `https://rowhouse-web.onrender.com`).
   - On `rowhouse-web`:
     - `VITE_API_BASE_URL`: your backend URL + `/api/v1` (e.g., `https://rowhouse-api.onrender.com/api/v1`).
4. Click **Apply**.
5. Once both services finish deploying, verify:
   - `GET https://<api-url>/api/v1/health` returns `{"status":"ok","database":"connected","ai_configured":true}`
   - Open `https://<web-url>`, dismiss the welcome modal, load the sample dataset, and run an **Ask Data** query.
6. If Render assigned a randomized suffix to either URL (e.g., `rowhouse-web-xxxx.onrender.com`), update `CORS_ORIGINS` on the API and `VITE_API_BASE_URL` on the Static Site, then trigger a redeploy of the Static Site (Vite embeds `VITE_API_BASE_URL` at build time).
