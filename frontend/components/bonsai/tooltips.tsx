import type { ReactNode } from "react";

type TooltipProps = {
  label: ReactNode;
  children: ReactNode;
  align?: "center" | "start";
};

export function Tooltip({ label, children, align = "center" }: TooltipProps) {
  const positionClass = align === "start"
    ? "left-0"
    : "left-1/2 -translate-x-1/2";

  return (
    <span className="group relative inline-flex">
      {children}
      <span
        className={`pointer-events-none absolute bottom-full z-20 mb-2 hidden w-56 max-w-[calc(100vw-2rem)] rounded-md bg-ink px-3 py-2 text-xs leading-5 text-white shadow-lg group-hover:block group-focus-within:block ${positionClass}`}
      >
        {label}
      </span>
    </span>
  );
}
