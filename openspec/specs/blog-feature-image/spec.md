# blog-feature-image Specification

## Purpose
Makes a FOSTBeat blog post's 1280×720 feature image from a photo, framed at 16:9 in the block generator and downloaded for setting on the post.

## Requirements

### Requirement: Feature image in the picker
The block picker SHALL show a third group, Blog images, after Newsletter images, holding Feature image. Choosing it SHALL show the feature image panel in place of the blog block form and output, and in place of the newsletter images panel. Choosing a blog block or a newsletter image SHALL hide it again. When Feature image was the last choice, opening the generator again SHALL show it.

#### Scenario: Switching to the feature image
- **WHEN** the ME picks Feature image from the Blog images group
- **THEN** the page shows the Photo field, the 1280×720 preview and Download image, with no Copy HTML and no newsletter buttons

#### Scenario: Back to a blog block
- **WHEN** the ME then picks Quote
- **THEN** the HTML preview, Copy HTML and Copy Strapi JSON return as before

#### Scenario: Opened again
- **WHEN** the ME last used Feature image and opens the generator again
- **THEN** the Feature image panel is shown

### Requirement: Photo used whole when it already fits
After the ME chooses a PNG, JPEG or WebP photo of 25 MB or less, the tool SHALL use the whole photo when its width-to-height ratio is within 2% of 16:9 and it is at least 1280 pixels wide. Otherwise it SHALL show a 16:9 frame over the photo, centred and as large as fits. The ME SHALL be able to switch a fitting photo to framing. A larger file or a file that is not an image SHALL be refused with a message, and the previous photo SHALL stay.

#### Scenario: A 1920×1080 photo
- **WHEN** the ME chooses a 1920×1080 photo
- **THEN** the preview shows the whole photo at 1280×720 with no frame

#### Scenario: A 3000×2000 photo
- **WHEN** the ME chooses a 3000×2000 photo
- **THEN** a 16:9 frame 3000 pixels wide and 1687.5 high appears over it, centred, and the preview shows the framed area

#### Scenario: Too large
- **WHEN** the ME chooses a 30 MB file
- **THEN** the tool says "That photo is over 25 MB" and keeps the previous photo

### Requirement: Framing at 16:9
The frame SHALL keep the 16:9 shape and stay inside the photo. The ME SHALL be able to move it by dragging or with the arrow keys, and resize it by dragging its corner or with Shift and the arrow keys. It SHALL be no narrower than 160 photo pixels, or the photo's own limit if smaller. The frame SHALL have a spoken name giving its size and the keys that move and resize it. The preview SHALL show the framed area as it changes.

#### Scenario: Keyboard
- **WHEN** the frame has focus and the ME presses the right arrow key
- **THEN** the frame moves right and the preview follows

#### Scenario: Kept inside
- **WHEN** the ME drags the frame past the photo's left edge
- **THEN** the frame stops at the left edge

#### Scenario: Resize keeps the shape
- **WHEN** the ME presses Shift and the down arrow key
- **THEN** the frame grows and stays at 16:9

### Requirement: Soft warning
When the area used is narrower than 1280 photo pixels, the tool SHALL say "This will look soft: the area used is narrower than 1280 pixels." It SHALL still allow the download.

#### Scenario: Small photo
- **WHEN** the ME chooses a 1000×800 photo
- **THEN** the tool shows the soft warning and Download image stays available

### Requirement: Photo only, at exactly 1280×720
The feature image SHALL be the used area of the photo scaled to exactly 1280×720, with no text, logo or newsletter look added.

#### Scenario: Nothing added
- **WHEN** the ME downloads the feature image of a photo
- **THEN** the file holds only the photo's used area at 1280×720

### Requirement: Download
Download image SHALL be available only once a photo is chosen. It SHALL save the image at 1280×720, as PNG when the photo is a PNG and as JPEG at quality 90 otherwise.

#### Scenario: No photo yet
- **WHEN** no photo has been chosen
- **THEN** Download image is not available and the preview shows a placeholder

### Requirement: Feature image file name
The file name SHALL be the article title, when the generator was opened for an article, made lower case with runs of other characters turned into single hyphens and cut to 80 characters, followed by `-feature`. Without an article it SHALL be built the same way from the photo's file name without its extension, or `image` when that leaves nothing.

#### Scenario: For an article
- **WHEN** the generator was opened for "Beyond the pilot: leading the autonomous enterprise" and the ME downloads the feature image of a JPEG photo
- **THEN** a 1280×720 JPEG named `beyond-the-pilot-leading-the-autonomous-enterprise-feature.jpg` is saved

#### Scenario: No article, PNG photo
- **WHEN** the generator was opened without an article and the ME downloads the feature image of `Team Photo.png`
- **THEN** a 1280×720 PNG named `team-photo-feature.png` is saved

### Requirement: Set on the post with the dashboard
The panel SHALL say to set the downloaded file on the post with the Feature image tool in the FOSTBeat ME dashboard, which drafts its alt text, adds it to the media library and sets the post's feature image. The generator SHALL make no network request for the feature image and SHALL NOT send the photo anywhere.

#### Scenario: Hand-over note
- **WHEN** the ME opens the Feature image panel
- **THEN** it says to set the downloaded file on the post with the Feature image tool in the ME dashboard

#### Scenario: Stays in the browser
- **WHEN** the ME chooses a photo, frames it and downloads the image
- **THEN** no request leaves the browser
