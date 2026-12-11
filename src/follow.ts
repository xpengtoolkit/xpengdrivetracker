/**
 * What the map should do with its view.
 *
 * Import-free. `auto` follows the car while it drives and shows the whole trip
 * when it is parked, so the driven line stays in view. Touching the map hands it
 * to the user until `recenter_after` passes.
 */

export type FollowMode = "auto" | "car" | "fit" | "off";
export type ViewAction = "car" | "fit" | "none";

export function viewAction(
  follow: FollowMode,
  driving: boolean,
  userAt: number | null,
  recenterAfter: number,
  now: number
): ViewAction {
  if (follow === "off") return "none";
  if (userAt !== null && (recenterAfter === 0 || now - userAt < recenterAfter)) return "none";
  if (follow === "fit") return "fit";
  if (follow === "car") return "car";
  return driving ? "car" : "fit";
}

/** A wider view at speed, so the road ahead stays on screen. */
export function zoomForSpeed(kmh: number | null): number {
  const speed = kmh ?? 0;
  if (speed < 40) return 17;
  if (speed < 80) return 16;
  if (speed < 120) return 15;
  return 14;
}

/**
 * The closest a fit of the car and its trail may zoom.
 *
 * Not tied to speed: the box shrinks as the trail is short, and the map should
 * keep zooming in with it the way the dashboard's maps do.
 */
export const FIT_MAX_ZOOM = 20;
