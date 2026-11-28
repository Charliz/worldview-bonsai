"use client";

import {
  cloneElement,
  isValidElement,
  useId,
  useLayoutEffect,
  useRef,
  useState,
  type ReactElement,
  type ReactNode,
} from "react";
import { createPortal } from "react-dom";

type TooltipProps = {
  label: ReactNode;
  children: ReactNode;
  align?: "center" | "start";
  appearance?: "surface" | "formula";
};

export function Tooltip({
  label,
  children,
  align = "center",
  appearance = "surface",
}: TooltipProps) {
  const tooltipId = useId();
  const triggerRef = useRef<HTMLSpanElement>(null);
  const tooltipRef = useRef<HTMLSpanElement>(null);
  const [open, setOpen] = useState(false);
  const [position, setPosition] = useState({ left: 0, top: 0, ready: false });

  useLayoutEffect(() => {
    if (!open) {
      return;
    }

    const updatePosition = () => {
      const trigger = triggerRef.current;
      const tooltip = tooltipRef.current;
      if (!trigger || !tooltip) {
        return;
      }
      const triggerBounds = trigger.getBoundingClientRect();
      const tooltipBounds = tooltip.getBoundingClientRect();
      const viewportPadding = 12;
      const gap = 8;
      const desiredLeft = align === "start"
        ? triggerBounds.left
        : triggerBounds.left + (triggerBounds.width - tooltipBounds.width) / 2;
      const left = Math.min(
        Math.max(viewportPadding, desiredLeft),
        window.innerWidth - tooltipBounds.width - viewportPadding,
      );
      const spaceAbove = triggerBounds.top - gap;
      const top = spaceAbove >= tooltipBounds.height + viewportPadding
        ? triggerBounds.top - tooltipBounds.height - gap
        : triggerBounds.bottom + gap;
      setPosition({ left, top, ready: true });
    };

    updatePosition();
    window.addEventListener("resize", updatePosition);
    window.addEventListener("scroll", updatePosition, true);
    return () => {
      window.removeEventListener("resize", updatePosition);
      window.removeEventListener("scroll", updatePosition, true);
    };
  }, [align, label, open]);

  const describedChild = isValidElement(children)
    ? cloneElement(
        children as ReactElement<{ "aria-describedby"?: string }>,
        { "aria-describedby": tooltipId },
      )
    : children;

  return (
    <span
      ref={triggerRef}
      className="inline-flex"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
      onFocusCapture={() => setOpen(true)}
      onBlurCapture={(event) => {
        if (!event.currentTarget.contains(event.relatedTarget as Node | null)) {
          setOpen(false);
        }
      }}
    >
      {describedChild}
      {open && label != null && typeof document !== "undefined"
        ? createPortal(
            <span
              ref={tooltipRef}
              id={tooltipId}
              role="tooltip"
              style={{
                left: position.left,
                top: position.top,
                maxWidth: appearance === "formula"
                  ? "min(20rem, calc(100vw - 1.5rem))"
                  : "min(17.5rem, calc(100vw - 1.5rem))",
              }}
              className={[
                "bonsai-tooltip pointer-events-none fixed z-[100] w-max rounded-md px-2.5 py-2 text-xs leading-5",
                appearance === "formula"
                  ? "bg-ink text-white shadow-lg"
                  : "border border-separator bg-surface-muted text-ink shadow-[0_4px_14px_rgba(29,29,31,0.10)]",
                position.ready ? "visible" : "invisible",
              ].join(" ")}
            >
              {label}
            </span>,
            document.body,
          )
        : null}
    </span>
  );
}
