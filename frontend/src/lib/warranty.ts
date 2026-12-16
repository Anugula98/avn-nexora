export function warrantyText(months: number): string {
  if (months <= 0) return "No warranty period";
  return months === 1 ? "1 month" : `${months} months`;
}
