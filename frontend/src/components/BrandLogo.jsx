export default function BrandLogo({
  size = "md",
  variant = "dark",
  showWordmark = true,
  className = "",
}) {
  const sizes = {
    sm: { box: "h-8 w-8 rounded-xl", icon: 18, text: "text-sm" },
    md: { box: "h-9 w-9 rounded-xl", icon: 20, text: "text-[15px]" },
    lg: { box: "h-11 w-11 rounded-2xl", icon: 24, text: "text-lg" },
  };
  const cfg = sizes[size] || sizes.md;
  const isLight = variant === "light";

  return (
    <span className={`inline-flex items-center gap-2.5 select-none ${className}`}>
      <span
        className={`${cfg.box} inline-flex items-center justify-center flex-shrink-0 ${
          isLight
            ? "bg-white/15 border border-white/25 text-white"
            : "bg-ocean-deep text-white shadow-subtle"
        }`}
        aria-hidden="true"
      >
        <svg
          width={cfg.icon}
          height={cfg.icon}
          viewBox="0 0 24 24"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <path
            d="M4.5 7.25C4.5 5.73122 5.73122 4.5 7.25 4.5H16.75C18.2688 4.5 19.5 5.73122 19.5 7.25V13.75C19.5 15.2688 18.2688 16.5 16.75 16.5H10.2L6.2 19.5V16.45C5.2 16.12 4.5 15.18 4.5 14.08V7.25Z"
            stroke="currentColor"
            strokeWidth="1.9"
            strokeLinejoin="round"
          />
          <circle cx="9.25" cy="10.5" r="1.35" fill="#FBEDEA" />
          <path
            d="M12.5 8.5V12.5M15.25 9.6V11.4"
            stroke="#61ABC9"
            strokeWidth="1.9"
            strokeLinecap="round"
          />
        </svg>
      </span>
      {showWordmark && (
        <span
          className={`font-bold tracking-tight ${cfg.text} ${
            isLight ? "text-white" : "text-ocean-deep"
          }`}
        >
          SmartHire AI
        </span>
      )}
    </span>
  );
}
