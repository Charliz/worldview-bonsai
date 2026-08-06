"use client";

export type BonsaiMode = "cultivate" | "experiment";

type BonsaiModeControlProps = {
  mode: BonsaiMode;
  onChange: (mode: BonsaiMode) => void;
};

const modes: Array<{ value: BonsaiMode; label: string }> = [
  { value: "cultivate", label: "Cultivate" },
  { value: "experiment", label: "Experiment" },
];

export function BonsaiModeControl({ mode, onChange }: BonsaiModeControlProps) {
  return (
    <div
      className="inline-flex h-10 items-center rounded-md border border-black/15 bg-white p-1"
      aria-label="Bonsai mode"
    >
      {modes.map((option) => (
        <button
          key={option.value}
          type="button"
          aria-pressed={mode === option.value}
          onClick={() => onChange(option.value)}
          className={[
            "h-8 rounded-sm px-4 text-sm font-semibold transition",
            mode === option.value
              ? "bg-ink text-white"
              : "text-ink/60 hover:bg-black/5 hover:text-ink",
          ].join(" ")}
        >
          {option.label}
        </button>
      ))}
    </div>
  );
}
