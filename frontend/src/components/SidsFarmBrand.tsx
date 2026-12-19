export function SidsFarmLogo() {
  return (
    <div className="flex items-center gap-3.5">
      {/* Authentic Sid's Farm wordmark with large warm #FBD880 sun pebble behind 'S' */}
      <div className="relative flex items-center select-none pl-1">
        <svg
          viewBox="0 0 36 30"
          className="absolute -left-1.5 -top-1.5 h-7 w-8"
          aria-hidden="true"
        >
          <path
            d="M5 15C3 6 14 1 24 4C32 6 34 15 29 22C24 29 8 27 5 15Z"
            fill="#FBD880"
          />
        </svg>
        <span className="relative z-10 text-[22px] font-semibold tracking-[0.14em] text-[#070608] uppercase">
          SID&rsquo;S FARM
        </span>
      </div>
      <span className="hidden h-5 w-px bg-[#E5E2DC] sm:inline-block" aria-hidden="true" />
      <span className="hidden text-sm font-semibold tracking-tight text-[#4A404B] sm:inline">
        ResolveIQ
      </span>
    </div>
  );
}
