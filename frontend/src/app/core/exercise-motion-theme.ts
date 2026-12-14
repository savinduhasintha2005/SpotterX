import type { GymViewer } from "pixelwizards-gym-motion/three";
import type { SkinnedMesh, MeshPhysicalMaterial } from "three";
import { Color } from "three";
import { preloadBody } from "pixelwizards-gym-motion/three";
import { MUSCLES, highlightFor } from "pixelwizards-gym-motion";
import type { LibraryExercise } from "./exercise-library.models";

export const MOTION_THEME = {
  background: "#101c21",
  skin: "#adb6b9",
  primary: "#ec2849",
  secondary: "#d89343",
  accent: "#b4f52b",
};

export async function applyMotionTheme(
  viewer: GymViewer,
  row: LibraryExercise,
): Promise<void> {
  const body = await preloadBody();
  if (!viewer.canvas.isConnected || !viewer.canvas.getClientRects().length)
    return;
  const highlight = highlightFor(row.primary, row.secondary);
  const levels = MUSCLES.map((muscle) => highlight[muscle] || 0);
  const primary = new Color(MOTION_THEME.primary),
    secondary = new Color(MOTION_THEME.secondary),
    color = new Color();
  // Upstream's pulse is hard-coded green. Match the pulse to the red primary
  // muscle paint, so it cannot turn orange while the figure is moving.
  viewer.scene?.root.traverse((node) => {
    if (!(node as SkinnedMesh).isSkinnedMesh) return;
    const mesh = node as SkinnedMesh;
    const colours = mesh.geometry.getAttribute("color");
    const glow = mesh.geometry.getAttribute("glow");
    // Use the source's anatomical masks. Clothing must not conceal a glute
    // or upper-thigh target; carry the same mask over the shorts as a tint.
    for (let vertex = 0; vertex < colours.count; vertex++) {
      let p = 0,
        s = 0;
      for (const [muscle, weight] of [
        [body.muscleA[vertex], body.weightA[vertex]],
        [body.muscleB[vertex], body.weightB[vertex]],
      ]) {
        if (levels[muscle] === 2) p = Math.max(p, weight);
        else if (levels[muscle] === 1) s = Math.max(s, weight);
      }
      if (!p && !s) continue;
      color
        .fromBufferAttribute(colours, vertex)
        .lerp(secondary, s * 0.6)
        .lerp(primary, p * 0.85);
      colours.setXYZ(vertex, color.r, color.g, color.b);
      glow.setX(vertex, p);
    }
    colours.needsUpdate = true;
    glow.needsUpdate = true;
    const materials = Array.isArray(mesh.material)
      ? mesh.material
      : [mesh.material];
    for (const item of materials) {
      const material = item as MeshPhysicalMaterial;
      const original = material.onBeforeCompile;
      material.onBeforeCompile = (shader, renderer) => {
        original.call(material, shader, renderer);
        shader.fragmentShader = shader.fragmentShader.replace(
          "vec3(0.62, 0.78, 0.12)",
          "vec3(1.0, 0.025, 0.06)",
        );
      };
      material.customProgramCacheKey = () => "spotterx-muscle-pulse-v1";
      material.needsUpdate = true;
    }
  });
  viewer.render();
}
