// Blog feature image sizing: pure maths for the Feature image panel (no DOM here, so node --test can run it).
// The rules match the FOSTBeat ME dashboard's Feature image tool (platformable/FOSTBeat-me, src/lib/feature-image.ts),
// so the dashboard takes a file made here whole. Every feature image is 1280x720: a photo already close to 16:9 and
// big enough is used whole; anything else is framed at 16:9, and the framed area is scaled to 1280x720.

export const OUT_W = 1280;
export const OUT_H = 720;
export const RATIO = OUT_W / OUT_H;
// How far the width-to-height ratio may be from 16:9 for the whole photo to be used (2%).
export const RATIO_TOLERANCE = 0.02;
// The smallest frame, in photo pixels, so the frame never collapses.
export const MIN_FRAME_W = 160;
export const MAX_FILE_BYTES = 25 * 1024 * 1024;
export const ACCEPTED_TYPES = ['image/png', 'image/jpeg', 'image/webp'];
export const JPEG_QUALITY = 0.9;

export function fitsDirectly(w, h) {
  if (w <= 0 || h <= 0) return false;
  return w >= OUT_W && Math.abs(w / h - RATIO) / RATIO <= RATIO_TOLERANCE;
}

// The largest centred 16:9 frame inside the photo.
export function initialFrame(w, h) {
  const fw = Math.min(w, h * RATIO);
  const fh = fw / RATIO;
  return { x: (w - fw) / 2, y: (h - fh) / 2, w: fw, h: fh };
}

// Keeps a moved or resized frame at 16:9, at least MIN_FRAME_W wide (or the photo's own limit), and inside the photo.
export function clampFrame(f, w, h) {
  const maxW = Math.min(w, h * RATIO);
  const fw = Math.max(Math.min(MIN_FRAME_W, maxW), Math.min(f.w, maxW));
  const fh = fw / RATIO;
  const x = Math.min(Math.max(0, f.x), w - fw);
  const y = Math.min(Math.max(0, f.y), h - fh);
  return { x, y, w: fw, h: fh };
}

// The whole photo when no frame is in use, otherwise the frame.
export function sourceArea(w, h, frame) {
  return frame ?? { x: 0, y: 0, w, h };
}

// True when the area used is narrower than 1280 photo pixels, so scaling it up will look soft.
export function isSoft(area) {
  return area.w < OUT_W - 0.5;
}

// PNG stays PNG; everything else is saved as JPEG.
export function outputType(inputType) {
  return inputType === 'image/png' ? 'image/png' : 'image/jpeg';
}

function clean(s) {
  return String(s ?? '').toLowerCase().normalize('NFKD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 80).replace(/-+$/, '');
}

// "<article title>-feature.jpg" when opened for an article, otherwise from the photo's name, or "image".
export function featureFileName(type, title, photoName) {
  const ext = type === 'image/png' ? 'png' : 'jpg';
  const base = clean(title) || clean(String(photoName ?? '').replace(/\.[a-z0-9]{2,5}$/i, '')) || 'image';
  return `${base}-feature.${ext}`;
}

// Why a chosen file is refused, or null when it can be read.
export function refusal(file) {
  if (file.size > MAX_FILE_BYTES) return 'That photo is over 25 MB';
  if (!ACCEPTED_TYPES.includes(file.type)) return 'That file is not a PNG, JPEG or WebP image';
  return null;
}
