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
