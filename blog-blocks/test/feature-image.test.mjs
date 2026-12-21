// Run with: node --test blog-blocks/test
import { test } from 'node:test';
import assert from 'node:assert/strict';
import {
  OUT_W, MIN_FRAME_W, RATIO, fitsDirectly, initialFrame, clampFrame, sourceArea, isSoft, outputType, featureFileName, refusal,
} from '../feature-image.js';

test('a 1920x1080 and a 2560x1450 photo are used whole; a 3000x2000 or a small 16:9 photo is not', () => {
  assert.equal(fitsDirectly(1920, 1080), true);
  assert.equal(fitsDirectly(2560, 1450), true);
  assert.equal(fitsDirectly(3000, 2000), false);
  assert.equal(fitsDirectly(1024, 576), false);
  assert.equal(fitsDirectly(0, 0), false);
});

test('a 3000x2000 photo gets a centred frame 3000 wide and 1687.5 high', () => {
  assert.deepEqual(initialFrame(3000, 2000), { x: 0, y: 156.25, w: 3000, h: 1687.5 });
  const tall = initialFrame(1000, 2000);
  assert.equal(tall.w, 1000);
  assert.ok(Math.abs(tall.w / tall.h - RATIO) < 1e-9);
});

test('the clamp keeps 16:9, the 160-pixel minimum and the frame inside the photo', () => {
  const left = clampFrame({ x: -500, y: 100, w: 1600, h: 900 }, 3000, 2000);
  assert.equal(left.x, 0);
  const small = clampFrame({ x: 10, y: 10, w: 20, h: 1 }, 3000, 2000);
  assert.equal(small.w, MIN_FRAME_W);
  assert.ok(Math.abs(small.w / small.h - RATIO) < 1e-9);
  const big = clampFrame({ x: 2000, y: 1500, w: 9000, h: 1 }, 3000, 2000);
  assert.deepEqual(big, { x: 0, y: 312.5, w: 3000, h: 1687.5 });
  const tiny = clampFrame({ x: 0, y: 0, w: 10, h: 10 }, 100, 90);
  assert.equal(tiny.w, 100, 'a photo narrower than the minimum keeps its own limit');
});

test('a 1000x800 photo is soft; a 1920x1080 one is not', () => {
  assert.equal(isSoft(sourceArea(1000, 800, initialFrame(1000, 800))), true);
  assert.equal(isSoft(sourceArea(1920, 1080, null)), false);
  assert.equal(isSoft({ x: 0, y: 0, w: OUT_W, h: 720 }), false);
});

test('PNG stays PNG; JPEG and WebP are saved as JPEG', () => {
  assert.equal(outputType('image/png'), 'image/png');
  assert.equal(outputType('image/jpeg'), 'image/jpeg');
  assert.equal(outputType('image/webp'), 'image/jpeg');
});

test('file names: from the article title, else the photo name, else "image"', () => {
  assert.equal(featureFileName('image/jpeg', 'Beyond the pilot: leading the autonomous enterprise', 'IMG_0042.jpg'),
    'beyond-the-pilot-leading-the-autonomous-enterprise-feature.jpg');
  assert.equal(featureFileName('image/png', '', 'Team Photo.png'), 'team-photo-feature.png');
  assert.equal(featureFileName('image/jpeg', null, '***.jpg'), 'image-feature.jpg');
  const long = featureFileName('image/jpeg', 'word '.repeat(40), 'x.jpg');
  assert.ok(long.length <= 80 + '-feature.jpg'.length && !long.includes('--'));
});

test('over 25 MB or not an image is refused', () => {
  assert.equal(refusal({ size: 30 * 1024 * 1024, type: 'image/jpeg' }), 'That photo is over 25 MB');
  assert.match(refusal({ size: 1000, type: 'application/pdf' }), /not a PNG, JPEG or WebP/);
  assert.equal(refusal({ size: 1000, type: 'image/webp' }), null);
});
