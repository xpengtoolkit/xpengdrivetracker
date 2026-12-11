import assert from "node:assert/strict";
import { test } from "node:test";
import { UNKNOWN_PAINT, outlineColor, paintColor, roofColor } from "../../src/paint.ts";

test("XPENG paint names become colours", () => {
  assert.equal(paintColor("auto", "GraphiteGrey"), "#4b5054");
  assert.equal(paintColor("auto", "MidnightGrey"), "#3c4146");
  assert.equal(paintColor("auto", "ObsidianBlack"), "#1f2023");
  assert.equal(paintColor("auto", "star_silver"), "#b7babd");
  assert.equal(paintColor("auto", "MoonWhite"), "#e6e8e7");
  assert.equal(paintColor("auto", "AeroWhite"), "#f2f3f1");
  assert.equal(paintColor("auto", "AuroraGreen"), "#3f6b5c");
  assert.equal(paintColor("auto", "FlameRed"), "#b0121f");
});

test("generic colours are there too", () => {
  assert.equal(paintColor("auto", "Silver"), "#b6babd");
  assert.equal(paintColor("auto", "Moon Silver"), "#c7cacb");
  assert.equal(paintColor("auto", "Pearl White"), "#eef0ee");
  assert.equal(paintColor("auto", "OceanBlue"), "#1d5b8c");
  assert.equal(paintColor("auto", "ForestGreen"), "#2a4b3a");
  assert.equal(paintColor("auto", "CherryRed"), "#7c1424");
  assert.equal(paintColor("auto", "Orange"), "#c65a1e");
  assert.equal(paintColor("auto", "Midnight Green"), "#23342d");
});

test("the card's choice beats the car", () => {
  assert.equal(paintColor("#112233", "GraphiteGrey"), "#112233");
  assert.equal(paintColor("FlameRed", "GraphiteGrey"), "#b0121f");
});

test("an unknown paint is neutral, never passed through", () => {
  assert.equal(paintColor("auto", null), UNKNOWN_PAINT);
  assert.equal(paintColor("auto", ""), UNKNOWN_PAINT);
  assert.equal(paintColor("auto", "DeepBlue"), UNKNOWN_PAINT);
  assert.equal(paintColor("auto", '"><script>'), UNKNOWN_PAINT);
});

test("a hex colour is passed through unchanged", () => {
  assert.equal(paintColor("#A1B2C3", null), "#A1B2C3");
  assert.equal(paintColor("#0a0b0c", "AeroWhite"), "#0a0b0c");
});

test("a roof reported as None is glass", () => {
  assert.notEqual(roofColor("auto", "None", "#6d7276"), "#6d7276");
  assert.equal(roofColor("auto", "Body", "#6d7276"), "#6d7276");
  assert.equal(roofColor("body", "None", "#6d7276"), "#6d7276");
  assert.equal(roofColor("glass", "Body", "#6d7276"), roofColor("auto", "None", "#6d7276"));
});

test("a light car gets a dark line and a dark car a lighter one", () => {
  assert.equal(outlineColor("#eff0ef"), "#1c1e21");
  assert.equal(outlineColor("#17181a"), "#55595e");
});
