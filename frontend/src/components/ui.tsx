import React from "react";
import { X } from "lucide-react";

const AVATAR_PALETTES = [
  "bg-[#DFF7FF] text-[#070608] ring-[#78AFBF]/50",
  "bg-[#FBD880]/45 text-[#332502] ring-[#FBD880]",
  "bg-[#D8EDE2] text-[#0F3D24] ring-[#A8D5BC]",
  "bg-[#F5EEE7] text-[#3B3535] ring-[#E5D4C3]",
];

export function Avatar({ name, seed = 0, size = "md" }: { name: string; seed?: number; size?: "sm" | "md" | "lg" }) {
  const parts = name.trim().split(/\s+/);
  const initials = ((parts[0]?.[0] || "") + (parts[1]?.[0] || "")).toUpperCase() || "SF";
  const palette = AVATAR_PALETTES[Math.abs(seed) % AVATAR_PALETTES.length];
  const dims = size === "sm" ? "h-9 w-9 text-xs" : size === "lg" ? "h-12 w-12 text-base" : "h-10 w-10 text-sm";
  return (
    <div
      className={`inline-flex shrink-0 items-center justify-center rounded-full font-bold ring-1 ${palette} ${dims}`}
    >
      {initials}
    </div>
  );
}

export type BadgeTone = "neutral" | "emerald" | "amber" | "rose" | "sky" | "violet";

const TONE_MAP: Record<BadgeTone, string> = {
  neutral: "bg-[#F5EEE7] text-[#3B3535]",
  emerald: "bg-[#D8EDE2] text-[#0F3D24]",
  amber: "bg-[#FBD880]/45 text-[#332502]",
  rose: "bg-[#FCE4DF] text-[#8E2416]",
  sky: "bg-[#DFF7FF] text-[#0B4F6C]",
  violet: "bg-[#EDE9FE] text-[#4C1D95]",
};

export function Badge({ children, tone = "neutral" }: { children: React.ReactNode; tone?: BadgeTone }) {
  return (
    <span
      className={`inline-flex shrink-0 items-center gap-1 whitespace-nowrap rounded-full px-3 py-1 text-xs font-semibold ${TONE_MAP[tone]}`}
    >
      {children}
    </span>
  );
}

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#070608]/45 p-4 backdrop-blur-xs">
      <div className="w-full max-w-md rounded-3xl bg-white p-7 shadow-2xl">
        <div className="mb-5 flex items-start justify-between gap-3">
          <div>
            <h3 className="font-sf-display text-xl font-semibold uppercase text-[#070608]">{title}</h3>
            {subtitle && <p className="mt-1 text-sm text-[#6A616B]">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-full p-2 text-[#6A616B] transition hover:bg-[#F5EEE7] hover:text-[#070608]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
