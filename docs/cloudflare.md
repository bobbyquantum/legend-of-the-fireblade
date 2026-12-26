# The web version on Cloudflare

The web version lives at **https://fireblade.quantum.observer**. It's a
Cloudflare Worker called `fireblade` that only serves static assets (the
unzipped `fireblade-web.zip` from a release), set up as in
`web/cloudflare/wrangler.jsonc`: custom domain fireblade.quantum.observer,
`404.html` for missing files.

The build is ready for Cloudflare as it is: every file is under the 25 MiB
per-file limit (the engine ships gzipped as `index.wasm.gz` and the page
inflates it), and it needs no special headers (single-threaded build).

## Updating it for a new release

`.github/workflows/deploy-web.yml` downloads the release's `fireblade-web.zip`
and runs `wrangler deploy` in `web/cloudflare`:

- **Automatically** when a release is published (prereleases are skipped).
- **By hand**: Actions > "Deploy web version to Cloudflare" > Run workflow.
  Leave the tag empty for the newest full release, or name a tag
  (`web-latest` deploys the prerelease built from main).

It needs two repository secrets, added once:

1. Cloudflare dashboard > Manage account > Account API tokens > Create token,
   using the "Edit Cloudflare Workers" template (or a policy that can edit
   Workers scripts and routes for the account and the quantum.observer zone).
2. GitHub: repo Settings > Secrets and variables > Actions: add
   `CLOUDFLARE_API_TOKEN` (the token) and `CLOUDFLARE_ACCOUNT_ID` (the
   Cloudflare account ID).

Without the secrets the workflow stops with a message and the site keeps the
last version.

## Without GitHub Actions

Unzip `fireblade-web.zip` into `web/cloudflare/site` and run
`npx wrangler deploy` in `web/cloudflare` while logged in to Cloudflare
(`npx wrangler login`).
