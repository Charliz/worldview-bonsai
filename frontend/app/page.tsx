export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-5xl flex-col justify-center px-6 py-16">
      <section className="rounded-[2rem] border border-black/10 bg-white/70 p-8 shadow-2xl shadow-black/10 backdrop-blur md:p-12">
        <p className="mb-4 text-sm font-semibold uppercase tracking-[0.3em] text-clay">Worldview Lab</p>
        <h1 className="max-w-3xl font-display text-5xl leading-tight text-ink md:text-7xl">
          Same artifact. Two historical minds.
        </h1>
        <p className="mt-6 max-w-2xl text-lg leading-8 text-ink/75">
          A local-first MVP for historically grounded debate between exactly two NPCs. The frontend shell is ready;
          the next PR will connect the core debate loop.
        </p>
        <div className="mt-10 grid gap-4 md:grid-cols-3">
          <div className="rounded-2xl border border-black/10 bg-parchment/80 p-5">
            <h2 className="font-semibold text-ink">Typed API boundary</h2>
            <p className="mt-2 text-sm leading-6 text-ink/70">Zod schemas mirror the current gateway contracts.</p>
          </div>
          <div className="rounded-2xl border border-black/10 bg-parchment/80 p-5">
            <h2 className="font-semibold text-ink">Local-first setup</h2>
            <p className="mt-2 text-sm leading-6 text-ink/70">The UI points at the local gateway by default.</p>
          </div>
          <div className="rounded-2xl border border-black/10 bg-parchment/80 p-5">
            <h2 className="font-semibold text-ink">Product shell</h2>
            <p className="mt-2 text-sm leading-6 text-ink/70">No raw JSON, no backend changes, no extra product surface yet.</p>
          </div>
        </div>
      </section>
    </main>
  );
}
