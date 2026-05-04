export function EmptyState() {
  return (
    <section className="mt-8 grid gap-4 md:grid-cols-3">
      <div className="rounded-3xl border border-black/10 bg-white/65 p-5">
        <h2 className="font-semibold text-ink">One topic</h2>
        <p className="mt-2 text-sm leading-6 text-ink/65">Start from natural language. No raw API fields required.</p>
      </div>
      <div className="rounded-3xl border border-black/10 bg-white/65 p-5">
        <h2 className="font-semibold text-ink">Two voices</h2>
        <p className="mt-2 text-sm leading-6 text-ink/65">Each round renders one turn from each configured NPC.</p>
      </div>
      <div className="rounded-3xl border border-black/10 bg-white/65 p-5">
        <h2 className="font-semibold text-ink">Clear progress</h2>
        <p className="mt-2 text-sm leading-6 text-ink/65">The UI tracks round state and lets you continue the debate.</p>
      </div>
    </section>
  );
}
