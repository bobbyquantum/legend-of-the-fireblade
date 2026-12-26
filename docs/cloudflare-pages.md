# The web version on Cloudflare Pages (fireblade.quantum.observer)

The web build (`.github/workflows/web.yml`, the same folder that goes in the
release zips) is ready for Cloudflare Pages as it is:

- Every file is under Pages' 25 MiB limit. The engine (`index.wasm`, ~34 MiB)
  ships gzipped as `index.wasm.gz` (~8 MB) and the page inflates it in the
  browser (`godot/web/shell.html`). web.yml fails if any file is too big.
- It's a single-threaded build, so no special headers (COOP/COEP) are needed.
- `404.html` makes missing files real 404s rather than the game page.
- The same folder still works with `python3 -m http.server`.

## One-off upload (no setup)

1. Download the web zip (the `web-latest` release or the release's web zip) and unzip it.
2. Cloudflare dashboard > Workers & Pages > Create > Pages > Upload assets.
   Name the project `fireblade`, drop the unzipped folder in, Deploy.

## Deploy from GitHub Actions

`.github/workflows/pages.yml` builds the web version and uploads it. It only
runs when started by hand, so nothing goes online by itself.

1. Cloudflare: My Profile > API Tokens > Create Token > Custom token, with
   permission Account > Cloudflare Pages > Edit. Copy the token.
2. Cloudflare: copy your Account ID (Workers & Pages overview, or the account home page).
3. GitHub repo > Settings > Secrets and variables > Actions: add
   `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`.
4. Actions > "Deploy web version to Cloudflare" > Run workflow. The first run
   creates the `fireblade` Pages project (fireblade.pages.dev, or a similar
   name if that one is taken).

## The domain

Pages project > Custom domains > Set up a custom domain > `fireblade.quantum.observer`.

- If `quantum.observer` is already a Cloudflare zone, Cloudflare adds the DNS record itself.
- If not, add a CNAME at your DNS provider: `fireblade` -> `<project>.pages.dev`,
  then finish the custom domain step in Cloudflare.
