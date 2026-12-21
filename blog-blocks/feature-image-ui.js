// Feature image panel for the block generator: choose a photo, use it whole or frame it at 16:9, preview and
// download it at 1280x720. The sizing rules live in feature-image.js. Nothing is sent anywhere and no photo is stored.
import {
  OUT_W, OUT_H, RATIO, JPEG_QUALITY, fitsDirectly, initialFrame, clampFrame, sourceArea, isSoft, outputType, featureFileName, refusal,
} from "./feature-image.js";

export function initFeatureImage({ $, say, title }) {
  const panel = $("#feature-ui");
  const canvas = $("#fi-canvas");
  const msgs = $("#fi-messages");
  const dl = $("#fi-download");
  const cropBox = $("#fi-crop");
  const cropCanvas = $("#fi-crop-canvas");
  const frameEl = $("#fi-crop-frame");
  const cropHint = $("#fi-crop-hint");
  const cropInstead = $("#fi-crop-instead");
  const cropInsteadRow = $("#fi-crop-instead-row");
  let photo = null;   // { bitmap, w, h, name, type }
  let frame = null;   // null: the whole photo is used
  let viewScale = 1;
  let drag = null;
  let raf = 0;

  const schedule = () => { cancelAnimationFrame(raf); raf = requestAnimationFrame(render); };

  function drawTo(ctx, w, h) {
    const a = sourceArea(photo.w, photo.h, frame);
    ctx.imageSmoothingEnabled = true; ctx.imageSmoothingQuality = "high";
    ctx.drawImage(photo.bitmap, a.x, a.y, a.w, a.h, 0, 0, w, h);
  }

  function placeholder() {
    const ctx = canvas.getContext("2d");
    const css = getComputedStyle(document.documentElement);
    ctx.fillStyle = css.getPropertyValue("--surface").trim() || "#f4f4f4";
    ctx.fillRect(0, 0, OUT_W, OUT_H);
    ctx.setLineDash([24, 16]); ctx.lineWidth = 6;
    ctx.strokeStyle = css.getPropertyValue("--line").trim() || "#ccc";
    ctx.strokeRect(40, 40, OUT_W - 80, OUT_H - 80);
    ctx.setLineDash([]);
    ctx.fillStyle = css.getPropertyValue("--muted").trim() || "#777";
    ctx.font = "600 40px system-ui, sans-serif"; ctx.textAlign = "center"; ctx.textBaseline = "middle";
    ctx.fillText("Choose a photo", OUT_W / 2, OUT_H / 2);
  }

  function render() {
    msgs.replaceChildren();
    if (!photo) {
      placeholder();
      dl.disabled = true;
      canvas.setAttribute("aria-label", "Feature image preview: no photo chosen yet");
      return;
    }
    drawTo(canvas.getContext("2d"), OUT_W, OUT_H);
    canvas.setAttribute("aria-label", `Feature image preview, 1280 × 720, from ${photo.name}`);
    dl.disabled = false;
    if (isSoft(sourceArea(photo.w, photo.h, frame))) {
      const p = document.createElement("p");
      p.className = "msg"; p.setAttribute("role", "status");
      p.textContent = "This will look soft: the area used is narrower than 1280 pixels.";
      msgs.appendChild(p);
    }
    cropBox.hidden = !frame; cropHint.hidden = !frame;
    cropInsteadRow.hidden = !!frame;   // the row, since .btn sets its own display
    if (frame) drawCropView();
  }

  /* ---------- choosing a photo */
  $("#fi-file").addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const why = refusal(file);
    if (why) { say(why); e.target.value = ""; return; }
    let bitmap;
    try { bitmap = await createImageBitmap(file); }
    catch { say("That file could not be read as an image"); e.target.value = ""; return; }
    photo = { bitmap, w: bitmap.width, h: bitmap.height, name: file.name, type: file.type };
    frame = fitsDirectly(photo.w, photo.h) ? null : initialFrame(photo.w, photo.h);
    cropCanvas.width = 0;
    schedule();
  });

  cropInstead.addEventListener("click", () => {
    if (!photo) return;
    frame = initialFrame(photo.w, photo.h);
    cropCanvas.width = 0;
    schedule();
    requestAnimationFrame(() => frameEl.focus());
  });

  /* ---------- framing */
  function drawCropView() {
    const maxW = Math.min(cropBox.parentElement.clientWidth || 400, 400);
    viewScale = Math.min(1, maxW / photo.w);
    const w = Math.round(photo.w * viewScale), h = Math.round(photo.h * viewScale);
    if (cropCanvas.width !== w || cropCanvas.height !== h) {
      cropCanvas.width = w; cropCanvas.height = h;
      cropCanvas.getContext("2d").drawImage(photo.bitmap, 0, 0, w, h);
    }
    cropBox.style.width = w + "px"; cropBox.style.height = h + "px";
    Object.assign(frameEl.style, { left: frame.x * viewScale + "px", top: frame.y * viewScale + "px", width: frame.w * viewScale + "px", height: frame.h * viewScale + "px" });
    frameEl.setAttribute("aria-label", `Photo frame, ${Math.round(frame.w)} × ${Math.round(frame.h)} pixels. Arrow keys move it; Shift and arrow keys resize it.`);
  }

  const moveTo = (f) => { frame = clampFrame(f, photo.w, photo.h); schedule(); };

  frameEl.addEventListener("keydown", (e) => {
    if (!photo || !frame) return;
    const d = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key];
    if (!d) return;
    e.preventDefault();
    const step = photo.w * 0.01;
    if (e.shiftKey) {
      const grow = (e.key === "ArrowRight" || e.key === "ArrowDown" ? 2 : -2) * step;
      const w = frame.w + grow;
      moveTo({ x: frame.x - grow / 2, y: frame.y - grow / RATIO / 2, w, h: w / RATIO });
    } else moveTo({ ...frame, x: frame.x + d[0] * step, y: frame.y + d[1] * step });
  });

  function startDrag(e, mode) {
    if (!photo || !frame) return;
    e.preventDefault(); e.stopPropagation();
    e.target.setPointerCapture(e.pointerId);
    drag = { mode, x: e.clientX, y: e.clientY, start: frame };
  }
  frameEl.addEventListener("pointerdown", (e) => startDrag(e, "move"));
  $("#fi-crop-handle").addEventListener("pointerdown", (e) => startDrag(e, "resize"));
  window.addEventListener("pointermove", (e) => {
    if (!drag) return;
    const dx = (e.clientX - drag.x) / viewScale, dy = (e.clientY - drag.y) / viewScale;
    if (drag.mode === "move") moveTo({ ...drag.start, x: drag.start.x + dx, y: drag.start.y + dy });
    else { const w = drag.start.w + Math.max(dx, dy * RATIO); moveTo({ ...drag.start, w, h: w / RATIO }); }
  });
  window.addEventListener("pointerup", () => { drag = null; });
  window.addEventListener("resize", () => { if (photo && frame && !panel.hidden) { cropCanvas.width = 0; schedule(); } });

  /* ---------- download */
  dl.addEventListener("click", async () => {
    if (!photo) return;
    const type = outputType(photo.type);
    const c = document.createElement("canvas");
    c.width = OUT_W; c.height = OUT_H;
    drawTo(c.getContext("2d"), OUT_W, OUT_H);
    const blob = await new Promise((r) => c.toBlob(r, type, type === "image/jpeg" ? JPEG_QUALITY : undefined));
    if (!blob) { say("The image could not be prepared"); return; }
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url; a.download = featureFileName(type, title, photo.name);
    document.body.appendChild(a); a.click(); a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 10000);
    say("Downloaded the feature image");
  });

  return {
    show() { panel.hidden = false; schedule(); },
    hide() { panel.hidden = true; },
  };
}
