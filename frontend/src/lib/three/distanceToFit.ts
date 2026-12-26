/**
 * How far from its centre the camera must stand so that every corner of a box is in the picture,
 * with a tenth to spare. `from`: where the camera is, as a direction. The box is Z up, the scene is Y up.
 */
export function distanceToFit(box: { x: number; y: number; z: number }, from: readonly [number, number, number], fov: number, aspect: number): number {
  const [dx, dy, dz] = from;
  const flat = Math.hypot(dx, dz);
  const right = [dz / flat, 0, -dx / flat];
  const up = [-dx * dy / flat, flat, -dz * dy / flat];
  const tall = Math.tan((fov * Math.PI) / 360);
  let away = 1;
  for (const sx of [-0.5, 0.5]) for (const sy of [-0.5, 0.5]) for (const sz of [-0.5, 0.5]) {
    const corner = [box.x * sx, box.z * sz, box.y * sy];
    const along = (axis: readonly number[]) => corner[0] * axis[0] + corner[1] * axis[1] + corner[2] * axis[2];
    away = Math.max(away, along(from) + 1.2 * Math.max(Math.abs(along(up)) / tall, Math.abs(along(right)) / (tall * aspect)));
  }
  return away;
}
