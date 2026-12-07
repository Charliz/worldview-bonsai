# Bonsai Frontend

Follow the [project quickstart](../README.md#quickstart) to configure the gateway and start the UI.

From `frontend/`, after `npm ci`:

```sh
npm run lint
npm run typecheck
npm test
npm run build
```

Use the [local smoke test](../docs/local-smoke-test.md#ui-check) for a browser check against the live backend.

## Recorded experiments

From `frontend/`, run `npm ci` and `npm run demo`, then open
[the demo](http://127.0.0.1:3001/demo). No backend or API key is needed.
Choose a recording to inspect its completed tree, switch to the Worldview map,
or replay its growth. Each non-seed node includes its saved full debate.

### Publish the demo

In your own GitHub repository, select **Settings → Pages → Source → GitHub Actions**.
On the default branch, run **Actions → Publish recorded demo → Run workflow**.
Later pushes that change the frontend on that branch redeploy automatically.
Open the URL in the deployment summary. Use that URL for the demo link in the
root README after the first deployment.

The workflow publishes only the static files in `frontend/out/`. Both the site
root and `/demo/` open the recordings; neither offers live generation. No Docker
services, provider tokens, or repository secrets are needed.

To check the production export locally, run these commands from `frontend/`:

```sh
npm ci
npm run build:pages
python3 -m http.server 4173 --bind 127.0.0.1 --directory out
```

Open [the static preview](http://127.0.0.1:4173/). The Pages workflow sets
`PAGES_BASE_PATH` from the actual site configuration so scripts and styles load
under the repository URL as well as on a custom domain.
