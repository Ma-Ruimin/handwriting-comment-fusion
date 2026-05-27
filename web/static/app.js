const els = {
  paperInput: document.getElementById("paperInput"),
  fileName: document.getElementById("fileName"),
  commentText: document.getElementById("commentText"),
  canvas: document.getElementById("paperCanvas"),
  renderButton: document.getElementById("renderButton"),
  status: document.getElementById("status"),
  outputImage: document.getElementById("outputImage"),
  downloadLink: document.getElementById("downloadLink"),
  missingGlyphs: document.getElementById("missingGlyphs"),
  inkColor: document.getElementById("inkColor"),
  fontSize: document.getElementById("fontSize"),
  fontSizeOut: document.getElementById("fontSizeOut"),
  opacity: document.getElementById("opacity"),
  opacityOut: document.getElementById("opacityOut"),
  strokeWidth: document.getElementById("strokeWidth"),
  strokeWidthOut: document.getElementById("strokeWidthOut"),
  punctuationOpacity: document.getElementById("punctuationOpacity"),
  punctuationOpacityOut: document.getElementById("punctuationOpacityOut"),
  lineHeight: document.getElementById("lineHeight"),
  lineHeightOut: document.getElementById("lineHeightOut"),
  letterSpacing: document.getElementById("letterSpacing"),
  letterSpacingOut: document.getElementById("letterSpacingOut"),
  jitter: document.getElementById("jitter"),
  jitterOut: document.getElementById("jitterOut"),
  rotate: document.getElementById("rotate"),
  rotateOut: document.getElementById("rotateOut"),
  globalAngle: document.getElementById("globalAngle"),
  globalAngleOut: document.getElementById("globalAngleOut"),
  padding: document.getElementById("padding"),
  paddingOut: document.getElementById("paddingOut"),
  blendMode: document.getElementById("blendMode"),
  horizontalAlign: document.getElementById("horizontalAlign"),
  verticalAlign: document.getElementById("verticalAlign"),
  fitToBox: document.getElementById("fitToBox"),
};

const ctx = els.canvas.getContext("2d");
let image = null;
let imageFile = null;
let selection = null;
let dragStart = null;
let display = { width: 0, height: 0, dpr: window.devicePixelRatio || 1 };

function hexToRgbString(hex) {
  const value = hex.replace("#", "");
  const parts = [0, 2, 4].map((i) => parseInt(value.slice(i, i + 2), 16));
  return parts.join(",");
}

function setOutput(input, output, decimals = null) {
  const update = () => {
    output.value = decimals === null ? input.value : Number(input.value).toFixed(decimals);
  };
  input.addEventListener("input", update);
  update();
}

function updateButtonState() {
  els.renderButton.disabled = !(imageFile && selection && els.commentText.value.trim());
}

function canvasPoint(event) {
  const rect = els.canvas.getBoundingClientRect();
  return {
    x: Math.max(0, Math.min(display.width, event.clientX - rect.left)),
    y: Math.max(0, Math.min(display.height, event.clientY - rect.top)),
  };
}

function toImageRect(rect) {
  const sx = image.naturalWidth / display.width;
  const sy = image.naturalHeight / display.height;
  const x = Math.round(rect.x * sx);
  const y = Math.round(rect.y * sy);
  const w = Math.round(rect.w * sx);
  const h = Math.round(rect.h * sy);
  return { x, y, w, h };
}

function toCanvasRect(rect) {
  const sx = display.width / image.naturalWidth;
  const sy = display.height / image.naturalHeight;
  return {
    x: rect.x * sx,
    y: rect.y * sy,
    w: rect.w * sx,
    h: rect.h * sy,
  };
}

function draw() {
  if (!image) {
    ctx.clearRect(0, 0, els.canvas.width, els.canvas.height);
    return;
  }

  ctx.save();
  ctx.setTransform(display.dpr, 0, 0, display.dpr, 0, 0);
  ctx.clearRect(0, 0, display.width, display.height);
  ctx.drawImage(image, 0, 0, display.width, display.height);

  if (selection) {
    const rect = toCanvasRect(selection);
    ctx.fillStyle = "rgba(180, 35, 42, 0.10)";
    ctx.strokeStyle = "rgba(180, 35, 42, 0.95)";
    ctx.lineWidth = 2;
    ctx.fillRect(rect.x, rect.y, rect.w, rect.h);
    ctx.strokeRect(rect.x, rect.y, rect.w, rect.h);
  }
  ctx.restore();
}

function resizeCanvas() {
  if (!image) {
    return;
  }
  const stage = els.canvas.parentElement;
  const maxWidth = Math.max(320, stage.clientWidth - 24);
  const maxHeight = Math.max(320, window.innerHeight - 56);
  const scale = Math.min(maxWidth / image.naturalWidth, maxHeight / image.naturalHeight, 1);
  display.width = Math.max(1, Math.round(image.naturalWidth * scale));
  display.height = Math.max(1, Math.round(image.naturalHeight * scale));
  display.dpr = window.devicePixelRatio || 1;
  els.canvas.style.width = `${display.width}px`;
  els.canvas.style.height = `${display.height}px`;
  els.canvas.width = Math.round(display.width * display.dpr);
  els.canvas.height = Math.round(display.height * display.dpr);
  draw();
}

function loadPaper(file) {
  imageFile = file;
  els.fileName.textContent = file.name;
  const url = URL.createObjectURL(file);
  const nextImage = new Image();
  nextImage.onload = () => {
    image = nextImage;
    selection = null;
    resizeCanvas();
    els.status.textContent = `${image.naturalWidth} x ${image.naturalHeight}`;
    updateButtonState();
    URL.revokeObjectURL(url);
  };
  nextImage.src = url;
}

async function render() {
  if (!imageFile || !selection) return;

  const form = new FormData();
  form.append("paper", imageFile);
  form.append("text", els.commentText.value.trim());
  form.append("region", JSON.stringify(selection));
  form.append("ink_color", hexToRgbString(els.inkColor.value));
  form.append("font_size", els.fontSize.value);
  form.append("opacity", els.opacity.value);
  form.append("stroke_width", els.strokeWidth.value);
  form.append("punctuation_opacity_scale", els.punctuationOpacity.value);
  form.append("line_height", els.lineHeight.value);
  form.append("letter_spacing", els.letterSpacing.value);
  form.append("jitter", els.jitter.value);
  form.append("rotate", els.rotate.value);
  form.append("global_angle", els.globalAngle.value);
  form.append("padding", els.padding.value);
  form.append("blend_mode", els.blendMode.value);
  form.append("horizontal_align", els.horizontalAlign.value);
  form.append("vertical_align", els.verticalAlign.value);
  form.append("fit_to_box", els.fitToBox.checked ? "true" : "false");

  els.renderButton.disabled = true;
  els.status.textContent = "生成中";
  try {
    const response = await fetch("/api/render", { method: "POST", body: form });
    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.error || "render failed");
    }
    els.outputImage.src = payload.image;
    els.downloadLink.href = payload.image;
    els.downloadLink.hidden = false;
    els.missingGlyphs.textContent = payload.missing.length ? `缺字：${payload.missing.join("")}` : "";
    const note = payload.cropped ? "，超出区域已裁切" : payload.overflow ? "，内容超出区域" : "";
    els.status.textContent = `已生成 ${payload.overlay_size.w} x ${payload.overlay_size.h}${note}`;
  } catch (error) {
    els.status.textContent = error.message;
  } finally {
    updateButtonState();
  }
}

els.paperInput.addEventListener("change", (event) => {
  const file = event.target.files?.[0];
  if (file) {
    loadPaper(file);
  }
});

els.commentText.addEventListener("input", updateButtonState);

els.canvas.addEventListener("pointerdown", (event) => {
  if (!image) return;
  els.canvas.setPointerCapture(event.pointerId);
  dragStart = canvasPoint(event);
});

els.canvas.addEventListener("pointermove", (event) => {
  if (!image || !dragStart) return;
  const point = canvasPoint(event);
  const rect = {
    x: Math.min(dragStart.x, point.x),
    y: Math.min(dragStart.y, point.y),
    w: Math.abs(point.x - dragStart.x),
    h: Math.abs(point.y - dragStart.y),
  };
  if (rect.w > 4 && rect.h > 4) {
    selection = toImageRect(rect);
    draw();
    updateButtonState();
  }
});

els.canvas.addEventListener("pointerup", (event) => {
  if (dragStart) {
    els.canvas.releasePointerCapture(event.pointerId);
  }
  dragStart = null;
});

els.renderButton.addEventListener("click", render);
window.addEventListener("resize", resizeCanvas);

setOutput(els.fontSize, els.fontSizeOut);
setOutput(els.opacity, els.opacityOut, 2);
setOutput(els.strokeWidth, els.strokeWidthOut, 1);
setOutput(els.punctuationOpacity, els.punctuationOpacityOut, 2);
setOutput(els.lineHeight, els.lineHeightOut, 2);
setOutput(els.letterSpacing, els.letterSpacingOut);
setOutput(els.jitter, els.jitterOut);
setOutput(els.rotate, els.rotateOut, 1);
setOutput(els.globalAngle, els.globalAngleOut, 1);
setOutput(els.padding, els.paddingOut);
