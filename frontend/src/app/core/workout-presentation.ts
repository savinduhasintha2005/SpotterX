/** Stable category colours shared by the member calendar and weekly schedule. */
export function workoutTone(category: string): string {
  const value = category.toLowerCase();
  if (/leg|lower/.test(value)) return "legs";
  if (/chest|push/.test(value)) return "chest";
  if (/back|pull/.test(value)) return "back";
  if (/shoulder|core|abs/.test(value)) return "shoulders";
  if (/arm|bicep|tricep/.test(value)) return "arms";
  if (/rest|recover/.test(value)) return "rest";
  return "full-body";
}
