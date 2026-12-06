export const MIN_REQUESTS = 5;

export function hasEnoughData(totalRequests: number): boolean {
  return totalRequests >= MIN_REQUESTS;
}

export function needMoreRequestsText(totalRequests: number): string {
  const remaining = Math.max(0, MIN_REQUESTS - totalRequests);
  return `Need ${remaining} more ${remaining === 1 ? "request" : "requests"} for a stable estimate`;
}
