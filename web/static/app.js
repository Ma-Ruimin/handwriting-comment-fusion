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
  selectModeButton: document.getElementById("selectModeButton"),
  moveModeButton: document.getElementById("moveModeButton"),
};

const ctx = els.canvas.getContext("2d");
const HANDLE_RADIUS = 8;
const CORNER_SIGNS = [
  { x: -1, y: -1 },
  { x: 1, y: -1 },
  { x: 1, y: 1 },
  { x: -1, y: 1 },
];
let image = null;
let imageFile = null;
let selection = null;
let dragState = null;
let hasRendered = false;
let interactionMode = "select";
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

function imagePointFromCanvas(point) {
  return {
    x: Math.round(point.x * image.naturalWidth / display.width),
    y: Math.round(point.y * image.naturalHeight / display.height),
  };
}

function canvasPointFromImage(point) {
  return {
    x: point.x * display.width / image.naturalWidth,
    y: point.y * display.height / image.naturalHeight,
  };
}

function clampImagePoint(point) {
  return {
    x: Math.max(0, Math.min(image.naturalWidth - 1, Math.round(point.x))),
    y: Math.max(0, Math.min(image.naturalHeight - 1, Math.round(point.y))),
  };
}

function makeOrientedRect(center, width, height, angle) {
  const cos = Math.cos(angle);
  const sin = Math.sin(angle);
  const halfWidth = Math.max(2, width / 2);
  const halfHeight = Math.max(2, height / 2);
  return {
    points: CORNER_SIGNS.map((sign) => clampImagePoint({
      x: center.x + sign.x * halfWidth * cos - sign.y * halfHeight * sin,
      y: center.y + sign.x * halfWidth * sin + sign.y * halfHeight * cos,
    })),
  };
}

function selectionGeometry(current) {
  const points = current.points;
  const center = {
    x: points.reduce((sum, point) => sum + point.x, 0) / 4,
    y: points.reduce((sum, point) => sum + point.y, 0) / 4,
  };
  const width = (distance(points[0], points[1]) + distance(points[3], points[2])) / 2;
  const height = (distance(points[1], points[2]) + distance(points[0], points[3])) / 2;
  const angle = Math.atan2(points[1].y - points[0].y, points[1].x - points[0].x);
  return { center, width: Math.max(4, width), height: Math.max(4, height), angle };
}

function rectSelection(start, end) {
  const x0 = Math.min(start.x, end.x);
  const x1 = Math.max(start.x, end.x);
  const y0 = Math.min(start.y, end.y);
  const y1 = Math.max(start.y, end.y);
  return {
    points: [
      clampImagePoint({ x: x0, y: y0 }),
      clampImagePoint({ x: x1, y: y0 }),
      clampImagePoint({ x: x1, y: y1 }),
      clampImagePoint({ x: x0, y: y1 }),
    ],
  };
}

function selectionBounds(current) {
  const xs = current.points.map((point) => point.x);
  const ys = current.points.map((point) => point.y);
  const x = Math.round(Math.min(...xs));
  const y = Math.round(Math.min(...ys));
  return {
    x,
    y,
    w: Math.max(1, Math.round(Math.max(...xs) - x)),
    h: Math.max(1, Math.round(Math.max(...ys) - y)),
  };
}

function canvasSelectionPoints() {
  return selection.points.map(canvasPointFromImage);
}

function distance(a, b) {
  return Math.hypot(a.x - b.x, a.y - b.y);
}

function hitHandle(point) {
  if (!selection) return -1;
  const points = canvasSelectionPoints();
  return points.findIndex((candidate) => distance(candidate, point) <= HANDLE_RADIUS + 6);
}

function updateModeButtons() {
  els.selectModeButton.classList.toggle("active", interactionMode === "select");
  els.moveModeButton.classList.toggle("active", interactionMode === "move");
  els.canvas.style.cursor = interactionMode === "move" ? "move" : "crosshair";
}

function setInteractionMode(mode) {
  interactionMode = mode;
  updateModeButtons();
}

function pointInPolygon(point, polygon) {
  let inside = false;
  for (let i = 0, j = polygon.length - 1; i < polygon.length; j = i++) {
    const xi = polygon[i].x;
    const yi = polygon[i].y;
    const xj = polygon[j].x;
    const yj = polygon[j].y;
    const intersects = ((yi > point.y) !== (yj > point.y))
      && (point.x < (xj - xi) * (point.y - yi) / (yj - yi + Number.EPSILON) + xi);
    if (intersects) inside = !inside;
  }
  return inside;
}

function drawSelection() {
  if (!selection) return;
  const points = canvasSelectionPoints();

  ctx.beginPath();
  ctx.moveTo(points[0].x, points[0].y);
  for (const point of points.slice(1)) {
    ctx.lineTo(point.x, point.y);
  }
  ctx.closePath();
  ctx.fillStyle = "rgba(180, 35, 42, 0.10)";
  ctx.strokeStyle = "rgba(180, 35, 42, 0.95)";
  ctx.lineWidth = 2;
  ctx.fill();
  ctx.stroke();

  for (const point of points) {
    ctx.beginPath();
    ctx.arc(point.x, point.y, HANDLE_RADIUS, 0, Math.PI * 2);
    ctx.fillStyle = "#ffffff";
    ctx.fill();
    ctx.strokeStyle = "rgba(180, 35, 42, 0.95)";
    ctx.lineWidth = 2;
    ctx.stroke();
  }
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
  drawSelection();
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
  hasRendered = false;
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
  form.append("region", JSON.stringify(selectionBounds(selection)));
  form.append("quad", JSON.stringify(selection.points));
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
  form.append("fit_to_box", "true");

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
    els.status.textContent = `已生成 ${payload.overlay_size.w} x ${payload.overlay_size.h}，完整适配`;
    hasRendered = true;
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
  const point = canvasPoint(event);
  const imagePoint = imagePointFromCanvas(point);
  const handleIndex = hitHandle(point);
  els.canvas.setPointerCapture(event.pointerId);

  if (handleIndex >= 0) {
    const geometry = selectionGeometry(selection);
    dragState = {
      mode: "handle",
      index: handleIndex,
      oppositeIndex: (handleIndex + 2) % 4,
      opposite: { ...selection.points[(handleIndex + 2) % 4] },
      aspect: geometry.width / geometry.height,
    };
    return;
  }

  if (selection && (interactionMode === "move" || pointInPolygon(point, canvasSelectionPoints()))) {
    dragState = {
      mode: "move",
      start: imagePoint,
      original: selection.points.map((candidate) => ({ ...candidate })),
    };
    return;
  }

  dragState = { mode: "draw", start: imagePoint };
});

els.canvas.addEventListener("pointermove", (event) => {
  if (!image || !dragState) return;
  const imagePoint = imagePointFromCanvas(canvasPoint(event));

  if (dragState.mode === "handle") {
    const opposite = dragState.opposite;
    const dx = imagePoint.x - opposite.x;
    const dy = imagePoint.y - opposite.y;
    const diagonal = Math.max(8, Math.hypot(dx, dy));
    const aspect = Math.max(0.05, dragState.aspect);
    const height = diagonal / Math.sqrt(aspect * aspect + 1);
    const width = height * aspect;
    const sign = CORNER_SIGNS[dragState.index];
    const angle = Math.atan2(dy, dx) - Math.atan2(sign.y * height, sign.x * width);
    selection = makeOrientedRect(
      { x: (opposite.x + imagePoint.x) / 2, y: (opposite.y + imagePoint.y) / 2 },
      width,
      height,
      angle,
    );
  } else if (dragState.mode === "move") {
    const dx = imagePoint.x - dragState.start.x;
    const dy = imagePoint.y - dragState.start.y;
    selection.points = dragState.original.map((point) => clampImagePoint({
      x: point.x + dx,
      y: point.y + dy,
    }));
  } else if (dragState.mode === "draw") {
    const rect = rectSelection(dragState.start, imagePoint);
    const bounds = selectionBounds(rect);
    if (bounds.w > 4 && bounds.h > 4) {
      selection = rect;
    }
  }

  draw();
  updateButtonState();
});

els.canvas.addEventListener("pointerup", async (event) => {
  const shouldRerender = hasRendered && dragState && ["handle", "move"].includes(dragState.mode);
  if (dragState) {
    els.canvas.releasePointerCapture(event.pointerId);
  }
  dragState = null;
  if (shouldRerender) {
    await render();
  }
});

els.renderButton.addEventListener("click", render);
els.selectModeButton.addEventListener("click", () => setInteractionMode("select"));
els.moveModeButton.addEventListener("click", () => setInteractionMode("move"));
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
updateModeButtons();
