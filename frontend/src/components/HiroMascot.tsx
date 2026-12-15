import React from "react";

export type HiroExpression =
  | "waving"
  | "happy"
  | "curious"
  | "excited"
  | "focused"
  | "thinking"
  | "surprised"
  | "encouraging"
  | "celebrating";

export interface HiroMascotProps {
  expression?: HiroExpression;
  size?: "xs" | "sm" | "md" | "lg" | "xl" | "tour";
  className?: string;
  alt?: string;
}

const SIZE_CLASSES: Record<NonNullable<HiroMascotProps["size"]>, string> = {
  xs: "w-10 h-10",
  sm: "w-14 h-14",
  md: "w-20 h-20",
  lg: "w-28 h-28",
  xl: "w-44 h-44 sm:w-56 sm:h-56",
  tour: "h-36 sm:h-52 md:h-60 w-auto",
};

export default function HiroMascot({
  expression = "waving",
  size = "md",
  className = "",
  alt = `Hiro (${expression}) — SmartHire AI companion`,
}: HiroMascotProps) {
  return (
    <picture className={`inline-flex items-center justify-center shrink-0 select-none ${className}`}>
      <source srcSet={`/mascot/hiro-${expression}.webp`} type="image/webp" />
      <img
        src={`/mascot/hiro-${expression}.png`}
        alt={alt}
        className={`${SIZE_CLASSES[size]} object-contain drop-shadow-[0_14px_24px_rgba(23,32,51,0.18)]`}
        draggable={false}
      />
    </picture>
  );
}
