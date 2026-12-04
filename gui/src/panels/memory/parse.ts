export function words(text: string) {
  return text
    .split(/\s+/)
    .filter(Boolean)
    .map((word) => (/^-?\d+$/.test(word) ? Number(word) : word));
}

export function number(text: string) {
  return words(text)[0] ?? "";
}
