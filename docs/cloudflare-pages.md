# The web version on Cloudflare Pages

The web version lives at **https://fireblade.quantum.observer**, on the
Cloudflare Pages project `fireblade` (fireblade-8zb.pages.dev), with a proxied
CNAME `fireblade` in the quantum.observer zone pointing at it.

## What gets deployed

`.github/workflows/pages.yml` uploads the `fireblade-web.zip` that a GitHub
release carries, so the site always matches a release:

- **Automatically** when a release is published (prereleases are skipped).
- **By hand**: Actions > "Deploy web version to Cloudflare" > Run workflow.
  Leave the tag empty for the newest full release, or give a tag
  (`web-latest` deploys the prerelease built from main).

The build is ready for Pages as it is: every file is under the 25 MiB limit
(the engine ships gzipped as `index.wasm.gz` and the page inflates it), it
needs no special headers (single-threaded build), and `404.html` gives real
404s. The workflow refuses any file over 25 MiB.

## Setup (once)

1. Cloudflare: [API tokens](https://dash.cloudflare.com/profile/api-tokens) >
   Create Token > Custom token, permission **Account > Cloudflare Pages > Edit**.
2. GitHub: repo Settings > Secrets and variables > Actions, add
   `CLOUDFLARE_API_TOKEN` (the token) and `CLOUDFLARE_ACCOUNT_ID` (the
   Cloudflare account ID).
3. Run the workflow once by hand.

## Without Actions

Download `fireblade-web.zip` from a release, unzip it, then in the Cloudflare
dashboard: Workers & Pages > fireblade > Create deployment > upload the
`fireblade-web` folder.
