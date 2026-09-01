"use client";

import { seedThesisPresets } from "@/lib/seedTheses";

type SeedThesisPickerProps = {
  value: string;
  disabled?: boolean;
  onSelect: (thesis: string) => void;
};

export function SeedThesisPicker({ value, disabled = false, onSelect }: SeedThesisPickerProps) {
  const selectedPreset = seedThesisPresets.find((preset) => preset.thesis === value);
  const topics = Array.from(new Set(seedThesisPresets.map((preset) => preset.topic)));

  return (
    <select
      aria-label="Choose a ready-made seed thesis"
      value={selectedPreset?.id ?? ""}
      disabled={disabled}
      onChange={(event) => {
        const preset = seedThesisPresets.find((item) => item.id === event.target.value);
        if (preset) {
          onSelect(preset.thesis);
        }
      }}
      className="h-8 w-full min-w-0 rounded-sm border border-black/15 bg-white px-2 text-xs font-semibold text-ink/65 outline-none transition hover:border-ink/40 focus:border-emerald-700 disabled:cursor-not-allowed disabled:bg-black/5 disabled:opacity-50 sm:w-auto sm:max-w-full"
    >
      <option value="">Choose a ready-made seed</option>
      {topics.map((topic) => (
        <optgroup key={topic} label={topic}>
          {seedThesisPresets
            .filter((preset) => preset.topic === topic)
            .map((preset) => (
              <option key={preset.id} value={preset.id}>
                {preset.label}
              </option>
            ))}
        </optgroup>
      ))}
    </select>
  );
}
