# Design

## Context

- The block generator (`blog-blocks/index.html`) is a static page on GitHub Pages with two picker groups. Blog blocks show `#blog-ui`. Newsletter images show `#image-ui`, wired by `newsletter-ui.js`, with drawing and framing maths in `newsletter-images.js`.
- The newsletter banner already has a photo crop: a canvas, a frame element moved by pointer and arrow keys, and a resize handle. Its frame shape is fixed at the banner's photo space (520:488).
- The ME dashboard's Feature image tool (`platformable/FOSTBeat-me`, `src/lib/feature-image.ts`) already holds the agreed 1280×720 rules: the fit test, the centred frame, the clamp, the soft test, the output type and the file name. This change follows those rules so that a file made here is taken whole by the dashboard tool.
- The article context (`?doc=…&title=…`) is read in `index.html` into `article`.

## Goals / Non-Goals

**Goals:**
- The same sizing rules as the dashboard tool, so both give the same image from the same photo and frame.
- Pure maths in its own module that `node --test` can test without a browser.

**Non-Goals:**
- Uploading, alt text or Strapi access: those stay in the dashboard.
- A 2× copy, newsletter looks or text on the image.
- Keeping the photo or frame between visits.

## Decisions

1. **A separate panel and module, not a third newsletter image type.**
   - `IMAGE_TYPES` drawing assumes a newsletter look: a theme, logos and fonts, a newsletter button row, alt text and a 2× option. The feature image has none of these.
   - So it gets its own panel, `#feature-ui`, and two modules:
     - `feature-image.js`: pure maths;
     - `feature-image-ui.js`: the wiring.
   - *Alternative:* a third `IMAGE_TYPES` entry. That needs special cases in the newsletter panel to hide newsletters, fonts and alt text, so it is rejected.
2. **The sizing rules are ported from the dashboard's `feature-image.ts`** as plain JavaScript, with the same constants: 1280×720, 2% tolerance, 160-pixel minimum frame, 25 MB.
   - The functions are `fitsDirectly`, `initialFrame`, `clampFrame`, `sourceArea`, `isSoft`, `outputType` and `featureFileName`.
   - `featureFileName` takes the article title in place of the dashboard's slug, because the generator only knows the title.
   - *Alternative:* import the dashboard file. The repositories are separate, and the page must stay self-contained on GitHub Pages, so it is rejected.
3. **The crop interaction copies the banner crop's pattern**, with the frame shape at 16:9:
   - a scaled canvas of the photo;
   - a focusable frame element with a spoken name;
   - the arrow keys move it by 1% of the photo's width, and Shift with the arrow keys resizes it;
   - pointer dragging, and a corner handle to resize.

   Its markup uses new ids under `#feature-ui`, so the two crops never share state.
4. **A fitting photo can be switched to framing** with a "Crop instead" button, as in the dashboard tool. Choosing a new photo starts again from the fit test.
5. **Drawing and download.** The preview canvas is 1280×720, and the area used is drawn with `drawImage` and high smoothing quality. Download builds a fresh 1280×720 canvas and calls `toBlob(outputType, 0.9)`. The file is saved through a temporary link with the file name.
6. **Picker and last choice.** `index.html` adds a Blog images group (`#picker-feature`) and the panel markup. `showFeature()` hides `#blog-ui` and `#image-ui`. `select()` for a blog block and `showImage()` hide `#feature-ui`. `store.set("last", "feature")` restores the panel on the next visit. No photo is stored.
7. **The hand-over note names the tool in plain words** and does not link to the dashboard. The tool is behind a sign-in, and a link from a public page would point visitors at it.

## Risks / Trade-offs

- [The rules drift from the dashboard tool's] → Tests pin the same examples as the dashboard's tests: 1920×1080 used whole; 3000×2000 framed at 3000×1687.5; 1000×800 soft; file names. A comment in `feature-image.js` names the source file.
- [Large photos are slow to draw while dragging] → The preview redraws on `requestAnimationFrame`, as the newsletter panel does.
- [WebP saved as JPEG loses transparency] → Feature images are photos, and the dashboard does the same.
