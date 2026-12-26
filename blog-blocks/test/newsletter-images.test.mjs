import { test } from 'node:test';
import assert from 'node:assert/strict';
import { NEWSLETTERS, THEMES, altText, draw, fileName } from '../newsletter-images.js';

test('The Agentic Swarm: the new name everywhere, under the key drafts are kept in', () => {
  assert.deepEqual(NEWSLETTERS, ['drum', 'cao', 'otf', 'aig', 'soiree']);
  assert.deepEqual([THEMES.aig.name, THEMES.aig.label], ['The Agentic Swarm', 'THE AGENTIC SWARM']);
  assert.equal(fileName('thumbnail', 'aig', { issue: 1 }), 'the-agentic-swarm-issue-1-thumbnail.png');
  assert.equal(altText('thumbnail', 'aig', { issue: 1, headline: 'Hello' }), 'The Agentic Swarm, issue 1: Hello');
});

test('the swarm motif is 24 agents, inside the image and clear of the headline', () => {
  const at = [];
  const ctx = new Proxy({}, { get: (t, k) => (k in t ? t[k] : k === 'measureText' ? (s) => ({ width: s.length * 10 }) : k === 'translate' ? (x, y) => at.push([x, y]) : () => {}), set: (t, k, v) => { t[k] = v; return true; } });
  draw('thumbnail', ctx, 'aig', { headline: 'Hello' });
  assert.equal(at.length, 24);
  // The outer agents reach 9px from their middle; the headline ends at 64 + 820.
  for (const [x, y] of at) assert.ok(x - 9 > 884 && x + 9 < 1200 && y - 9 > 0 && y + 9 < 500, `${x},${y}`);
});
