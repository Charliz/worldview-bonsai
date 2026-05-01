# Worldview Lab Frontend

Small Next.js shell for the Worldview Lab UI. This first PR only adds the app scaffold and typed API boundary.

## Local setup

```bash
cd frontend
cp .env.example .env.local
npm install
npm run dev
```

The local-only admin key is read from `NEXT_PUBLIC_ADMIN_KEY` for MVP development. Move it behind a server route before treating this as a deployed public UI.

## Validation

```bash
npm run lint
npm run typecheck
npm run build
```
