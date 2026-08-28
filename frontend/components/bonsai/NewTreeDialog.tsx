"use client";

import { useEffect } from "react";
import { X } from "lucide-react";

type NewTreeDialogProps = {
  open: boolean;
  onCancel: () => void;
  onConfirm: () => void;
};

export function NewTreeDialog({ open, onCancel, onConfirm }: NewTreeDialogProps) {
  useEffect(() => {
    if (!open) {
      return;
    }
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        onCancel();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onCancel, open]);

  if (!open) {
    return null;
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/25 p-4"
      role="presentation"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) {
          onCancel();
        }
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="new-tree-title"
        className="w-full max-w-md rounded-md border border-black/10 bg-white p-5 shadow-2xl"
      >
        <div className="flex items-start justify-between gap-4">
          <div>
            <h2 id="new-tree-title" className="font-display text-2xl text-ink">
              Start a new tree?
            </h2>
            <p className="mt-2 text-sm leading-6 text-ink/60">
              This clears the current Cultivator tree. Completed experiments stay available.
            </p>
          </div>
          <button
            type="button"
            aria-label="Cancel"
            onClick={onCancel}
            className="flex h-8 w-8 shrink-0 items-center justify-center rounded-sm text-ink/55 transition hover:bg-black/5 hover:text-ink"
          >
            <X aria-hidden="true" size={18} />
          </button>
        </div>
        <div className="mt-5 flex justify-end gap-2">
          <button
            type="button"
            autoFocus
            onClick={onCancel}
            className="rounded-sm border border-black/15 px-4 py-2 text-sm font-semibold text-ink transition hover:border-ink/40"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirm}
            className="rounded-sm bg-ink px-4 py-2 text-sm font-semibold text-white transition hover:bg-ink/90"
          >
            Start new tree
          </button>
        </div>
      </div>
    </div>
  );
}
