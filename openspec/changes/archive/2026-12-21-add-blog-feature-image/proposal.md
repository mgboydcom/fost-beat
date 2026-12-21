# Proposal

## Why

Each FOSTBeat blog post needs a 1280×720 feature image. Today the ME frames and sizes it in the FOSTBeat ME dashboard's Feature image tool, away from the block generator where the rest of the post's material is made. The ME wants the feature image made in the block generator, next to the blocks and newsletter images for the same article.

## What Changes

- **New picker group, Blog images, holding Feature image.** It comes after the Newsletter images group. Choosing it shows its own panel, in place of the blocks or newsletter images.
- **Photo framing at 16:9.**
  - The ME chooses a photo (PNG, JPEG or WebP, up to 25 MB).
  - A photo already at 16:9 (within 2%) and at least 1280 pixels wide is used whole.
  - Any other photo gets a 16:9 frame, centred and as large as fits. The ME moves and resizes it with a pointer or the arrow keys, kept inside the photo.
  - When the framed area is narrower than 1280 pixels, the tool warns "This will look soft" and still allows the download.
- **The image is the photo only.** No text, logo or newsletter look.
- **Download at exactly 1280×720.**
  - A PNG photo stays PNG; anything else is saved as JPEG at quality 90.
  - The file is named from the article's title when the generator was opened for an article, otherwise from the photo's name, ending `-feature`.
  - There is no 2× copy: Strapi takes the 1280×720 image.
- **Hand-over note.** The panel says to set the downloaded file on the post with the Feature image tool in the ME dashboard, which drafts its alt text, adds it to the media library and sets the post's Featured_Image. The generator is a public page and never talks to Strapi.
- **Nothing leaves the browser.** The photo is read, framed and saved locally. The framed choice is not kept as a draft, because a photo cannot be stored in the browser's drafts.

## Capabilities

### New Capabilities
- `blog-feature-image`: making a blog post's 1280×720 feature image from a photo in the block generator: the picker entry, 16:9 framing, the soft warning, the download and its file name, and the hand-over to the dashboard.

### Modified Capabilities
<!-- None: the Newsletter images group and the blog blocks keep their behaviour; the new group is added after them. -->

## Impact

- **Code, all in `blog-blocks/`:**
  - `feature-image.js` (new): the pure sizing maths and the file name.
  - `feature-image-ui.js` (new): the panel's wiring.
  - `index.html`: the Blog images picker group, the panel's markup and showing or hiding it beside the other panels, including restoring it as the last choice.
  - `README.md`: a Feature image section.
- **Tests:** `blog-blocks/test/feature-image.test.mjs` (new), run with `node --test`.
- **Other projects:** none. The ME dashboard's Feature image tool is unchanged and still does the saving.
- **Hosting:** GitHub Pages from `main`. No keys, accounts or network calls.
