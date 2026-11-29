export type Rgb = readonly [number, number, number];

const hexPattern = /^#?([\da-f]{3}|[\da-f]{6})$/i;
const luminanceThreshold = 216 / 24389;
const luminanceScale = 24389 / 27;

export function parseHex(color: string): Rgb {
  const match = hexPattern.exec(color);
  if (!match) throw new Error(`Неподдерживаемый цвет: ${color}`);
  const digits =
    match[1].length === 3
      ? [...match[1]].map((digit) => digit + digit).join("")
      : match[1];
  return [
    Number.parseInt(digits.slice(0, 2), 16),
    Number.parseInt(digits.slice(2, 4), 16),
    Number.parseInt(digits.slice(4, 6), 16),
  ];
}

export function toHex([red, green, blue]: Rgb): string {
  return `#${[red, green, blue]
    .map((channel) => Math.round(channel).toString(16).padStart(2, "0"))
    .join("")}`;
}

/** Смешивает непрозрачные цвета так же, как color-mix(in srgb, …). */
export function mixHex(color: string, base: string, weight: number): string {
  const share = Math.min(1, Math.max(0, weight));
  const foreground = parseHex(color);
  const background = parseHex(base);
  return toHex([
    foreground[0] * share + background[0] * (1 - share),
    foreground[1] * share + background[1] * (1 - share),
    foreground[2] * share + background[2] * (1 - share),
  ]);
}

function linearize(channel: number) {
  const value = channel / 255;
  return value <= 0.04045 ? value / 12.92 : ((value + 0.055) / 1.055) ** 2.4;
}

/** Относительная яркость по WCAG 2.2, от 0 до 1. */
export function relativeLuminance(color: string): number {
  const [red, green, blue] = parseHex(color);
  return (
    0.2126 * linearize(red) +
    0.7152 * linearize(green) +
    0.0722 * linearize(blue)
  );
}

/** Контраст по WCAG 2.2, от 1:1 до 21:1. */
export function contrastRatio(color: string, background: string): number {
  const first = relativeLuminance(color);
  const second = relativeLuminance(background);
  return (Math.max(first, second) + 0.05) / (Math.min(first, second) + 0.05);
}

/** Светлота CIE L*, от 0 до 100. */
export function perceptualLightness(color: string): number {
  const luminance = relativeLuminance(color);
  return luminance <= luminanceThreshold
    ? luminance * luminanceScale
    : 116 * Math.cbrt(luminance) - 16;
}
