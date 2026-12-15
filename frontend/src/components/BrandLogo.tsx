import React from "react";

export interface BrandLogoProps {
  variant?: "full" | "symbol";
  theme?: "dark" | "light";
  size?: "xs" | "sm" | "md" | "lg" | "xl";
  className?: string;
  alt?: string;
}

const FULL_HEIGHTS: Record<NonNullable<BrandLogoProps["size"]>, string> = {
  xs: "h-6",
  sm: "h-7 sm:h-8",
  md: "h-9 sm:h-10",
  lg: "h-11 sm:h-12",
  xl: "h-14 sm:h-16",
};

const SYMBOL_SIZES: Record<NonNullable<BrandLogoProps["size"]>, string> = {
  xs: "h-6 w-6",
  sm: "h-8 w-8",
  md: "h-10 w-10",
  lg: "h-12 w-12",
  xl: "h-16 w-16",
};

export const BRAND_ASSETS = {
  full: {
    dark: { webp: "/brand/smarthire-logo-dark.webp", png: "/brand/smarthire-logo-dark.png" },
    light: { webp: "/brand/smarthire-logo-light.webp", png: "/brand/smarthire-logo-light.png" },
  },
  symbol: {
    webp: "/brand/smarthire-symbol.webp",
    png: "/brand/smarthire-symbol.png",
  },
} as const;

export default function BrandLogo({
  variant = "full",
  theme = "light",
  size = "md",
  className = "",
  alt = "SmartHire AI",
}: BrandLogoProps) {
  const asset = variant === "symbol" ? BRAND_ASSETS.symbol : BRAND_ASSETS.full[theme];
  const sizeClass = variant === "symbol" ? SYMBOL_SIZES[size] : `${FULL_HEIGHTS[size]} w-auto`;

  return (
    <picture className={`inline-flex items-center shrink-0 select-none ${className}`}>
      <source srcSet={asset.webp} type="image/webp" />
      <img
        src={asset.png}
        alt={alt}
        className={`${sizeClass} object-contain block`}
        draggable={false}
      />
    </picture>
  );
}
