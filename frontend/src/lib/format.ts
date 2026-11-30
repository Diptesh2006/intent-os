/** Formatting helpers. `now` is the server's (possibly fast-forwarded) demo clock. */

export function relativeTime(iso: string, now: Date): string {
  const diff = (now.getTime() - new Date(iso).getTime()) / 1000;
  if (Math.abs(diff) < 45) return 'just now';
  const units: [number, string][] = [[60, 'second'], [60, 'minute'], [24, 'hour'], [30, 'day'], [12, 'month']];
  let value = Math.abs(diff);
  for (const [size, name] of units) {
    if (value < size) {
      const n = Math.max(1, Math.round(value));
      const word = `${n} ${name}${n === 1 ? '' : 's'}`;
      return diff >= 0 ? `${word} ago` : `in ${word}`;
    }
    value /= size;
  }
  return shortDate(iso);
}

export function shortDate(iso: string): string {
  return new Date(iso).toLocaleDateString(undefined, { day: 'numeric', month: 'short' });
}

export function dateTime(iso: string): string {
  return new Date(iso).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
}

export function greeting(now: Date): string {
  const h = now.getHours();
  return h < 5 ? 'Good evening' : h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening';
}

export function initials(name: string): string {
  return name
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((p) => p[0]!.toUpperCase())
    .join('') || 'ME';
}
