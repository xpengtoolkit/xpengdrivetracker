import assert from "node:assert/strict";
import { test } from "node:test";
import { arrowSvg, carSvg, destinationSvg, dotSvg } from "../../src/markers.ts";
import type { Model } from "../../src/markers.ts";

const MODELS: Model[] = ["g6", "g9", "p7", "p5", "g3", "x9"];
const look = { paint: "#6d7276", roof: "#20262c", outline: "#1c1e21" };

/** Every number in every path, as x and y pairs. */
function pathNumbers(svg: string): { xs: number[]; ys: number[] } {
  const xs: number[] = [];
  const ys: number[] = [];
  for (const path of svg.matchAll(/ d="([^"]*)"/g)) {
    const numbers = path[1].match(/-?\d+(?:\.\d+)?/g) ?? [];
    assert.equal(numbers.length % 2, 0, `unpaired coordinate in ${path[1]}`);
    numbers.forEach((value, index) => (index % 2 === 0 ? xs : ys).push(Number(value)));
  }
  return { xs, ys };
}

test("the model list is the six XPENG models", () => {
  assert.deepEqual(MODELS, ["g6", "g9", "p7", "p5", "g3", "x9"]);
  assert.equal(new Set(MODELS).size, MODELS.length);
});

test("each model has its own drawing", () => {
  const drawings = new Set(MODELS.map((model) => carSvg(model, look)));
  assert.equal(drawings.size, MODELS.length);
});

test("an unknown model still draws a car", () => {
  assert.equal(carSvg("roadster", look), carSvg("g6", look));
  assert.equal(carSvg(null, look), carSvg("g6", look));
  assert.equal(carSvg(undefined, look), carSvg("g6", look));
});

test("the paint and roof reach the drawing", () => {
  for (const model of MODELS) {
    const svg = carSvg(model, look);
    assert.ok(svg.includes('fill="#6d7276"'), `${model} has no paint`);
    assert.ok(svg.includes('fill="#20262c"'), `${model} has no roof`);
  }
  assert.ok(arrowSvg(look).includes('fill="#6d7276"'));
  assert.ok(dotSvg(look).includes('fill="#6d7276"'));
});

test("every drawing has glass, lights, mirrors and seams", () => {
  for (const model of MODELS) {
    const svg = carSvg(model, look);
    const glass = svg.match(/fill="#1b2127"/g) ?? [];
    assert.ok(glass.length >= 4, `${model} needs a screen, rear window and side glass`);
    assert.ok(svg.includes('stroke="#f4f7fb"'), `${model} has no headlight strip`);
    assert.ok(svg.includes('stroke="#d3202c"'), `${model} has no tail light strip`);
    assert.ok(svg.includes(`stroke="${look.outline}"`), `${model} has no seams or outline`);

    // The silhouette is repeated for shadow, edge, rim and paint, so take the
    // distinct mirror centres rather than counting every ellipse.
    const mirrors = [...new Set([...svg.matchAll(/<ellipse cx="([\d.]+)"/g)].map((match) => Number(match[1])))];
    assert.equal(mirrors.length, 2, `${model} needs two mirrors`);
    assert.ok(Math.abs(mirrors[0] + mirrors[1] - 64) < 1e-9, `${model} mirrors are not mirrored`);
  }
});

test("every path stays inside the viewBox", () => {
  for (const model of MODELS) {
    const { xs, ys } = pathNumbers(carSvg(model, look));
    assert.ok(xs.length > 0 && ys.length > 0);
    assert.ok(Math.min(...xs) >= 0 && Math.max(...xs) <= 64, `${model} leaves 0..64 horizontally`);
    assert.ok(Math.min(...ys) >= 0 && Math.max(...ys) <= 128, `${model} leaves 0..128 vertically`);
  }
});

test("the drawings are well formed", () => {
  for (const model of MODELS) {
    const svg = carSvg(model, look);
    assert.match(svg, /^<svg .*<\/svg>$/);
    assert.ok(!svg.includes("NaN"));
    assert.ok(!svg.includes("undefined"));
  }
  for (const svg of [arrowSvg(look), dotSvg(look), destinationSvg()]) {
    assert.match(svg, /^<svg .*<\/svg>$/);
    assert.ok(!svg.includes("NaN"));
  }
});

test("the car is outlined white inside a dark edge, over a shadow", () => {
  const svg = carSvg("g6", look);
  const edge = svg.indexOf('fill="#0f0f0f"');
  const rim = svg.indexOf('fill="#fff"');
  const shadow = svg.indexOf('filter="url(#tdt-car-shadow)"');
  assert.ok(shadow > 0 && shadow < edge && edge < rim);
  assert.ok(svg.includes('<filter id="tdt-car-shadow"'));
});
