# Tasks

## 1. Sizing rules

- [x] 1.1 Add `blog-blocks/feature-image.js` with the constants and the pure functions in design decision 2: `fitsDirectly`, `initialFrame`, `clampFrame`, `sourceArea`, `isSoft`, `outputType`, `featureFileName` (title or photo name, cut to 80, `-feature`, `image` fallback).
- [x] 1.2 Add `blog-blocks/test/feature-image.test.mjs` (`node --test blog-blocks/test/*.test.mjs`). It covers:
  - 1920×1080 used whole; 2560×1450 used whole; 3000×2000 framed at 3000×1687.5, centred;
  - the clamp keeping 16:9, the 160-pixel minimum and staying inside;
  - 1000×800 soft;
  - PNG stays PNG and other types become JPEG;
  - the two file name scenarios and the `image` fallback.

## 2. Panel

- [x] 2.1 In `blog-blocks/index.html`, add the Blog images picker group with Feature image, and the `#feature-ui` panel:
  - Photo field, crop box with frame and handle, "Crop instead" button;
  - preview canvas, messages area, Download image;
  - the hand-over note.

  Use the page's existing classes and styles.
- [x] 2.2 Add `blog-blocks/feature-image-ui.js`. It handles:
  - choosing a photo, with the 25 MB and "not an image" refusals keeping the previous photo;
  - the fit test and the frame;
  - pointer and keyboard moving and resizing, with the frame's spoken name;
  - the live preview, the soft warning and Download image;
  - Download image is disabled until a photo is chosen.
- [x] 2.3 Wire `showFeature()` and the hiding in `select()` and `showImage()`, and restore the panel when `last` is `feature` (design decision 6).

## 3. Docs and checks

- [x] 3.1 Add a Feature image section to `blog-blocks/README.md`: what it makes, and setting the file on the post with the ME dashboard's Feature image tool. List the two new files under Files.
- [x] 3.2 Run `node --test blog-blocks/test/*.test.mjs`. Then check the page in a headless browser:
  - picking Feature image and back to Quote;
  - a 3000×2000 photo framed and moved by keyboard;
  - a 1000×800 soft warning;
  - the downloaded file at 1280×720 with the expected name;
  - no network request after the page loads;
  - the panel restored on reload;
  - no horizontal scroll at 390px wide.
- [x] 3.3 Run `openspec validate add-blog-feature-image --strict`.
