/**
 * XPENG's paint names as colours.
 *
 * Import-free. The car reports a name such as `GraphiteGrey`; these are close
 * matches for a small marker, not colour references. XPENG's marketing names
 * vary by model and market, so generic colours sit beside the real ones. A name
 * not listed here gets a neutral grey rather than a guess.
 */

const PAINTS: Record<string, string> = {
  black: "#17181a",
  obsidianblack: "#1f2023",
  grey: "#6d7276",
  graphitegrey: "#4b5054",
  midnightgrey: "#3c4146",
  midnightgreen: "#23342d",
  "star silver": "#b7babd",
  "star grey": "#8e9295",
  silver: "#b6babd",
  "moon silver": "#c7cacb",
  white: "#eff0ef",
  aerowhite: "#f2f3f1",
  "pearl white": "#eef0ee",
  moonwhite: "#e6e8e7",
  oceanblue: "#1d5b8c",
  aurorablue: "#2b6f9c",
  blue: "#1f3a6e",
  forestgreen: "#2a4b3a",
  auroragreen: "#3f6b5c",
  green: "#2a4b3a",
  flamered: "#b0121f",
  cherryred: "#7c1424",
  red: "#a31621",
  orange: "#c65a1e",
};

/** The same table keyed the way paint names arrive: letters only, lowercase. */
const PAINT_BY_NAME: Record<string, string> = {};
for (const [name, hex] of Object.entries(PAINTS)) {
  PAINT_BY_NAME[name.replace(/[^a-z]/g, "")] = hex;
}

export const UNKNOWN_PAINT = "#7d8286";
const GLASS = "#20262c";

/** A colour for what the card config and the car say, the config winning. */
export function paintColor(configured: string, reported: string | null | undefined): string {
  const name = configured === "auto" ? reported ?? "" : configured;
  if (/^#[0-9a-fA-F]{6}$/.test(name)) return name;
  return PAINT_BY_NAME[name.toLowerCase().replace(/[^a-z]/g, "")] ?? UNKNOWN_PAINT;
}

/**
 * The roof's colour. The car says `None` when the roof is glass, and a roof in
 * body colour reports the paint.
 */
export function roofColor(configured: string, reported: string | null | undefined, paint: string): string {
  if (configured === "body") return paint;
  if (configured === "glass") return GLASS;
  const name = (reported ?? "").toLowerCase();
  return name === "" || name === "none" || name.includes("glass") ? GLASS : paint;
}

/**
 * The line drawn inside the white outline, chosen against the paint. A grey car
 * vanished on asphalt until the marker had two tones, and a dark car needs the
 * opposite of a light one.
 */
export function outlineColor(paint: string): string {
  const value = parseInt(paint.slice(1), 16);
  const light = (0.299 * (value >> 16) + 0.587 * ((value >> 8) & 255) + 0.114 * (value & 255)) / 255;
  return light > 0.45 ? "#1c1e21" : "#55595e";
}
