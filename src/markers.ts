/**
 * The car on the map: original top-down drawings, nose up.
 *
 * Import-free. Each is plain SVG with paint and roof as CSS variables, so one
 * drawing serves every colour. The heading is applied by rotating the element,
 * which is what makes the old 36 pictures per car unnecessary.
 *
 * Every colour here has already been through `paint.ts`, which returns only hex
 * values, so nothing from a config or the car reaches this markup unchecked.
 */

export type Model = "g6" | "g9" | "p7" | "p5" | "g3" | "x9";

export interface Look {
  paint: string;
  roof: string;
  outline: string;
}

const VIEW = "0 0 64 128";
/** How far the white rim and the dark edge reach beyond the body, in drawing units. */
const RIM = 4.5;
const EDGE = 6;
const SHADOW_BLUR = 2.7;

interface Shape {
  body: string;
  windscreen: string;
  roof: string;
  rear: string;
  sides: string[];
  /** Mirror centres on the left; the right is mirrored. */
  mirror: [number, number];
  lights: { head: string[]; tail: string[] };
  /** Lines on the paint, such as door seams. */
  seams: string[];
}

/** A left-hand path and its mirror image about the car's centre line. */
function both(left: string): string[] {
  const right = left.replace(/(-?\d+(?:\.\d+)?),(-?\d+(?:\.\d+)?)/g, (_, x: string, y: string) => `${64 - Number(x)},${y}`);
  return [left, right];
}

const SHAPES: Record<Model, Shape> = {
  // A rounded coupe-SUV: soft shoulders, a big panoramic roof and a falling
  // roofline into a tapered tailgate.
  g6: {
    body: "M32,7 C40.5,7 47,10.5 49.5,17 L52,28 C54.5,36 54.5,47 54,56 L53.5,90 C54,99 52.5,107 48.5,113 C44.5,118.5 38,121 32,121 C26,121 19.5,118.5 15.5,113 C11.5,107 10,99 10.5,90 L10,56 C9.5,47 9.5,36 12,28 L14.5,17 C17,10.5 23.5,7 32,7 Z",
    windscreen: "M16,46 C22.5,39 41.5,39 48,46 L45,61 C38,58 26,58 19,61 Z",
    roof: "M19,63 C26,60.5 38,60.5 45,63 L44,88 C37,90 27,90 20,88 Z",
    rear: "M20,90 C27,92 37,92 44,90 L46,104 C39,108.5 25,108.5 18,104 Z",
    sides: both("M15,49 L17.8,63 L18.3,87 L16.2,99 C13.2,88 13.2,61 15,49 Z"),
    mirror: [8.5, 46],
    lights: {
      head: ["M15,15 C20,11 44,11 49,15"],
      tail: ["M17.5,111 C23,115.5 41,115.5 46.5,111"],
    },
    seams: both("M21,21 C20,28 19,33 18.2,38").concat(both("M20.5,64 C20,74 20,83 20.2,91")),
  },
  // XL square-shouldered SUV: an upright nose, the widest body and the tallest,
  // most rectangular glasshouse of the range.
  g9: {
    body: "M32,3 C42,3 50.5,6 53,14 L55.5,26 C56.5,33 56.5,42 56.5,50 L56.5,96 C56.5,105 55.5,112 52.5,118 C49.5,122.5 42.5,125 32,125 C21.5,125 14.5,122.5 11.5,118 C8.5,112 7.5,105 7.5,96 L7.5,50 C7.5,42 7.5,33 8.5,26 L11,14 C13.5,6 22,3 32,3 Z",
    windscreen: "M15,40 C22,31.5 42,31.5 49,40 L46.5,58 C38.5,55 25.5,55 17.5,58 Z",
    roof: "M17.5,60 C25.5,57.5 38.5,57.5 46.5,60 L46.5,98 C38.5,100 25.5,100 17.5,98 Z",
    rear: "M17.5,100 C25.5,102 38.5,102 46.5,100 L48,112 C40,115.5 24,115.5 16,112 Z",
    sides: both("M13.5,43 L16.5,61 L16.5,97 L14.5,108 C11.5,96 11.5,57 13.5,43 Z"),
    mirror: [7, 44],
    lights: {
      head: ["M12,14 C19,9 45,9 52,14"],
      tail: ["M14,116 C20,120.5 44,120.5 50,116"],
    },
    seams: both("M20.5,63 C20,74 20,88 20,103").concat(["M18,21 C24,18 40,18 46,21"]),
  },
  // Long-bonnet sports sedan: narrow, low and tapered into a fastback with
  // split headlight blades.
  p7: {
    body: "M32,7 C40,7 46.5,10 48.5,16 L51,28 C53,36 53,45 52.5,53 L52.5,94 C53,103 52,110 49,116 C46,121 40,123.5 32,123.5 C24,123.5 18,121 15,116 C12,110 11,103 11.5,94 L11.5,53 C11,45 11,36 13,28 L15.5,16 C17.5,10 24,7 32,7 Z",
    windscreen: "M16,50 C22,43 42,43 48,50 L45.5,64 C38.5,61.5 25.5,61.5 18.5,64 Z",
    roof: "M18,66 C25.5,63.5 38.5,63.5 46,66 L45,88 C37.5,90 26.5,90 19,88 Z",
    rear: "M19,89.5 C26.5,91.5 37.5,91.5 45,89.5 L47,105 C39.5,110 24.5,110 17,105 Z",
    sides: both("M14,53 L16.5,66 L17,87 L15,100 C12,89 12,64 14,53 Z"),
    mirror: [9, 52],
    lights: {
      head: both("M16,20 C20,16 24,13.5 28,12.5"),
      tail: ["M15,114 C21,119 43,119 49,114"],
    },
    seams: both("M20,23 C19,32 18.5,41 18.2,47").concat(both("M20,66 C19.8,76 19.8,84 20,89")),
  },
  // Roomier sedan: a taller, more upright cabin than the P7 but the same low,
  // narrow stance and a long bonnet.
  p5: {
    body: "M32,9 C40.5,9 46.5,12 48.5,18 L51,29 C52.8,36 52.8,45 52.5,53 L52.5,91 C53,100 52,107 49,113 C46,118 40,120.5 32,120.5 C24,120.5 18,118 15,113 C12,107 11,100 11.5,91 L11.5,53 C11.2,45 11.2,36 13,29 L15.5,18 C17.5,12 23.5,9 32,9 Z",
    windscreen: "M15.5,47 C22,39.5 42,39.5 48.5,47 L46,62 C38.5,59 25.5,59 18,62 Z",
    roof: "M18,64 C25.5,61.5 38.5,61.5 46,64 L45.5,90 C37.5,92 26.5,92 18.5,90 Z",
    rear: "M18.5,91.5 C26.5,93.5 37.5,93.5 45.5,91.5 L47,105 C40,109 24,109 17,105 Z",
    sides: both("M13.5,50 L16.2,64 L16.7,89 L14.8,102 C11.8,90 11.8,61 13.5,50 Z"),
    mirror: [8, 49],
    lights: {
      head: ["M12.5,17 C18,12.5 46,12.5 51.5,17"],
      tail: ["M14,112 C20,116.5 44,116.5 50,112"],
    },
    seams: both("M20,24 C19,33 18.5,40 18.2,46").concat(both("M20.5,67 C20,77 20,85 20,90")),
  },
  // Compact, boxy SUV: short overhangs, hard corners and a flat, square glass
  // panel.
  g3: {
    body: "M32,12 C39.5,12 45,14.5 47,20 L49,29 L49.5,36 L49.5,94 L48.5,103 L45.5,110 C42.5,114 38,116 32,116 C26,116 21.5,114 18.5,110 L15.5,103 L14.5,94 L14.5,36 L15,29 L17,20 C19,14.5 24.5,12 32,12 Z",
    windscreen: "M17.5,40 L46.5,40 L44,58 L20,58 Z",
    roof: "M20,60 L44,60 L44,88 L20,88 Z",
    rear: "M20,90 L44,90 L44.5,102 L19.5,102 Z",
    sides: both("M15.5,43 L18.5,43 L18.5,88 L15.5,88 Z"),
    mirror: [10, 44],
    lights: {
      head: ["M19,20 C24,17 40,17 45,20"],
      tail: both("M19,108 C22,110.5 25,111.5 29,112"),
    },
    seams: both("M20.5,62 L20.5,100").concat(["M17,25 C23,23 41,23 47,25"]),
  },
  // Large MPV: a short nose, a long flat roof and an almost vertical tail, with
  // sliding-door seams along the flank.
  x9: {
    body: "M32,5 C41,5 48.5,8 51,14 L53.5,24 L54.5,32 L54.5,108 L53,117 L49.5,122 C46.5,124.5 40.5,126 32,126 C23.5,126 17.5,124.5 14.5,122 L11,117 L9.5,108 L9.5,32 L10.5,24 L13,14 C15.5,8 23,5 32,5 Z",
    windscreen: "M12.5,26 C20,19 44,19 51.5,26 L48.5,40 C40,36.5 24,36.5 15.5,40 Z",
    roof: "M15.5,42 C24,38.5 40,38.5 48.5,42 L48,96 C40,98 24,98 16,96 Z",
    rear: "M16,98 C24,100 40,100 48,98 L48.5,110 C40.5,113 23.5,113 15.5,110 Z",
    sides: both("M11.5,29 L14.5,40 L14,95 L12,104 C9.5,92 9.5,47 11.5,29 Z"),
    mirror: [7.5, 29],
    lights: {
      head: ["M14.5,13 C20.5,9 43.5,9 49.5,13"],
      tail: ["M14.5,118 C21,122 43,122 49.5,118"],
    },
    seams: both("M18.5,44 C18,60 18,80 18.2,97").concat(["M16,17 C21,14 43,14 48,17"]),
  },
};

/** Fallback for a car whose model isn't known. */
const DEFAULT_MODEL: Model = "g6";

function paths(list: string[], attributes: string): string {
  return list.map((d) => `<path d="${d}" ${attributes}/>`).join("");
}

export function carSvg(model: string | null | undefined, look: Look): string {
  const shape = SHAPES[(model ?? DEFAULT_MODEL) as Model] ?? SHAPES[DEFAULT_MODEL];
  const [mirrorX, mirrorY] = shape.mirror;
  const mirrors = [mirrorX, 64 - mirrorX]
    .map((x) => `<ellipse cx="${x}" cy="${mirrorY}" rx="4" ry="2.4"/>`)
    .join("");
  const silhouette = `${mirrors}<path d="${shape.body}"/>`;
  // From the outside in: a soft shadow, a near-black edge, a white rim, then a
  // line chosen against the paint, so the car lifts off pale roads, dark tarmac
  // and busy satellite imagery alike. In proportion to the car these are the
  // rim, edge and shadow of the top-down pictures on the author's own Home
  // Assistant driving maps (rim 3.7% of the car's length, edge 1.2% beyond it).
  return (
    `<svg viewBox="${VIEW}" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">` +
    `<defs><filter id="tdt-car-shadow" x="-40%" y="-25%" width="180%" height="150%">` +
    `<feGaussianBlur stdDeviation="${SHADOW_BLUR}"/></filter></defs>` +
    `<g fill="#000" stroke="#000" stroke-width="${EDGE * 2}" stroke-linejoin="round" opacity="0.7" ` +
    `transform="translate(0.9 1.5)" filter="url(#tdt-car-shadow)">${silhouette}</g>` +
    `<g fill="#0f0f0f" stroke="#0f0f0f" stroke-width="${EDGE * 2}" stroke-linejoin="round">${silhouette}</g>` +
    `<g fill="#fff" stroke="#fff" stroke-width="${RIM * 2}" stroke-linejoin="round">${silhouette}</g>` +
    `<g fill="${look.paint}" stroke="${look.outline}" stroke-width="2" stroke-linejoin="round">${mirrors}<path d="${shape.body}"/></g>` +
    paths(shape.seams, `fill="none" stroke="${look.outline}" stroke-width="0.8" opacity="0.55"`) +
    `<path d="${shape.windscreen}" fill="#1b2127"/>` +
    `<path d="${shape.roof}" fill="${look.roof}"/>` +
    `<path d="${shape.rear}" fill="#1b2127"/>` +
    paths(shape.sides, `fill="#1b2127"`) +
    paths(shape.lights.head, `fill="none" stroke="#f4f7fb" stroke-width="2.4" stroke-linecap="round"`) +
    paths(shape.lights.tail, `fill="none" stroke="#d3202c" stroke-width="2.4" stroke-linecap="round"`) +
    `</svg>`
  );
}

/** A navigation arrow, for those who prefer a plain mark. */
export function arrowSvg(look: Look): string {
  return (
    `<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">` +
    `<path d="M32,5 L55,57 L32,45 L9,57 Z" fill="${look.paint}" stroke="#fff" stroke-width="5" stroke-linejoin="round"/>` +
    `</svg>`
  );
}

export function dotSvg(look: Look): string {
  return (
    `<svg viewBox="0 0 64 64" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">` +
    `<circle cx="32" cy="32" r="22" fill="${look.paint}" stroke="#fff" stroke-width="6"/>` +
    `</svg>`
  );
}

export function destinationSvg(): string {
  return (
    `<svg viewBox="0 0 24 32" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">` +
    `<path d="M12,1 C5.9,1 1,5.9 1,12 C1,20 12,31 12,31 C12,31 23,20 23,12 C23,5.9 18.1,1 12,1 Z" fill="#e53935" stroke="#fff" stroke-width="2"/>` +
    `<circle cx="12" cy="12" r="4" fill="#fff"/>` +
    `</svg>`
  );
}
