// Finds the largest patch of the target colour in a video frame.
export function rgbToHsv(r, g, b) {
  const max = Math.max(r, g, b), d = max - Math.min(r, g, b);
  let h = 0;
  if (d) {
    if (max === r) h = ((g - b) / d + 6) % 6;
    else if (max === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
  }
  return [h * 60, max ? d / max : 0, max / 255];
}

const hueDistance = (a, b) => { const d = Math.abs(a - b) % 360; return d > 180 ? 360 - d : d; };

/** rgba: ImageData.data. previous: last position, used to avoid jumping to look-alikes. */
export function findBlob(rgba, width, height, opts, previous = null) {
  const { hue, tolerance = 18, minSat = 0.45, minVal = 0.35, minArea = 6 } = opts;
  const mask = new Uint8Array(width * height);
  for (let i = 0; i < mask.length; i++) {
    const [h, s, v] = rgbToHsv(rgba[i * 4], rgba[i * 4 + 1], rgba[i * 4 + 2]);
    if (s >= minSat && v >= minVal && hueDistance(h, hue) <= tolerance) mask[i] = 1;
  }
  let best = null;
  const stack = [];
  for (let start = 0; start < mask.length; start++) {
    if (!mask[start]) continue;
    mask[start] = 0;
    stack.push(start);
    let area = 0, sx = 0, sy = 0, x0 = width, x1 = 0, y0 = height, y1 = 0;
    while (stack.length) {
      const p = stack.pop(), x = p % width, y = (p - x) / width;
      area++; sx += x; sy += y;
      if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
      for (const n of [x > 0 ? p - 1 : -1, x < width - 1 ? p + 1 : -1, p - width, p + width]) {
        if (n >= 0 && n < mask.length && mask[n]) { mask[n] = 0; stack.push(n); }
      }
    }
    if (area < minArea) continue;
    const x = sx / area, y = sy / area;
    const near = previous ? 1 + Math.hypot(x - previous.x, y - previous.y) / (width * 0.25) : 1;
    const score = area / near;
    if (!best || score > best.score) best = { x, y, area, x0, x1, y0, y1, score };
  }
  return best;
}
