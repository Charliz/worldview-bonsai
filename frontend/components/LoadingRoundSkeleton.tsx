export function LoadingRoundSkeleton({ label }: { label: string }) {
  return (
    <section className="rounded-[2rem] border border-black/10 bg-white/55 p-5 shadow-sm shadow-black/5">
      <p className="text-sm font-semibold text-ink">{label}</p>
      <div className="mt-4 grid gap-4 lg:grid-cols-2">
        {["first", "second"].map((item) => (
          <div key={item} className="rounded-3xl border border-black/10 bg-white/70 p-5">
            <div className="h-4 w-24 animate-pulse rounded-full bg-sage/20" />
            <div className="mt-5 space-y-3">
              <div className="h-3 w-full animate-pulse rounded-full bg-ink/10" />
              <div className="h-3 w-11/12 animate-pulse rounded-full bg-ink/10" />
              <div className="h-3 w-4/5 animate-pulse rounded-full bg-ink/10" />
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
