// This module and Three.js are loaded only when a 3D preview is opened.
import { GymViewer, SKIN, PALETTE } from "pixelwizards-gym-motion/three";
import { MOTIONS, highlightFor } from "pixelwizards-gym-motion";
import type { LibraryExercise } from "./exercise-library.models";
import { MOTION_THEME, applyMotionTheme } from "./exercise-motion-theme";

export function createExerciseViewer(
  container: HTMLElement,
  row: LibraryExercise,
  playing: boolean,
): GymViewer {
  if (!row.motionId || !Object.hasOwn(MOTIONS, row.motionId))
    throw new Error("No animation for this variation.");
  SKIN.skin = MOTION_THEME.skin;
  SKIN.primary = MOTION_THEME.primary;
  SKIN.secondary = MOTION_THEME.secondary;
  PALETTE.accent = MOTION_THEME.accent;
  // Pass the original spec directly. The upstream name resolver substitutes
  // machines for free weights; that would misrepresent the selected exercise.
  const viewer = new GymViewer(container, {
    spec: MOTIONS[row.motionId],
    highlight: highlightFor(row.primary, row.secondary),
    label: `${row.name}. Primary muscles: ${row.primary}. Supporting muscles: ${row.secondary.join(", ")}.`,
    playing,
    view: [
      "lats",
      "upper back",
      "lower back",
      "glutes",
      "hamstrings",
      "rear delts",
    ].includes(row.primary)
      ? 145
      : 40,
    background: "#101c21",
    quality: "standard",
    maxPixelRatio: 1.25,
    shadows: false,
  });
  viewer.ready.then(() => applyMotionTheme(viewer, row));
  return viewer;
}
