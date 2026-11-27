// Camera barcode scanning. Uses the built-in BarcodeDetector API when the browser has it
// (Chrome on Android, recent desktop Chrome) and falls back to ZXing loaded from a pinned CDN URL
// (Safari/iOS, Firefox). Video frames are decoded on the device; nothing is uploaded.

const ZXING_URL = "https://cdn.jsdelivr.net/npm/@zxing/library@0.21.3/umd/index.min.js";
const FORMATS = ["upc_a", "upc_e", "ean_13", "ean_8"];
const CONSTRAINTS = { video: { facingMode: { ideal: "environment" }, width: { ideal: 1280 } }, audio: false };

function loadScript(src) {
  return new Promise((resolve, reject) => {
    if (document.querySelector(`script[data-src="${src}"]`)) return resolve();
    const s = document.createElement("script");
    s.src = src;
    s.async = true;
    s.crossOrigin = "anonymous";
    s.dataset.src = src;
    s.onload = () => resolve();
    s.onerror = () => reject(new Error("Could not load the barcode scanner library"));
    document.head.appendChild(s);
  });
}

async function nativeDetector() {
  if (!("BarcodeDetector" in window)) return null;
  try {
    const supported = (await window.BarcodeDetector.getSupportedFormats?.()) || FORMATS;
    const formats = FORMATS.filter((f) => supported.includes(f));
    if (!formats.length) return null;
    return new window.BarcodeDetector({ formats });
  } catch {
    return null;
  }
}

/**
 * Start scanning into a <video>. Calls onCode(text) once, then stops.
 * Returns a stop() function.
 */
export async function startScanner(video, onCode, onStatus = () => {}) {
  if (!navigator.mediaDevices?.getUserMedia) {
    throw new Error("This browser can't open the camera here. Type the barcode instead (camera needs https).");
  }
  const detector = await nativeDetector();
  if (detector) {
    onStatus("Point the camera at the barcode.");
    const stream = await navigator.mediaDevices.getUserMedia(CONSTRAINTS);
    video.srcObject = stream;
    await video.play();
    let stopped = false;
    const stop = () => {
      stopped = true;
      stream.getTracks().forEach((t) => t.stop());
      video.srcObject = null;
    };
    const tick = async () => {
      if (stopped) return;
      try {
        const codes = await detector.detect(video);
        if (codes.length) {
          stop();
          onCode(codes[0].rawValue);
          return;
        }
      } catch {
        /* frame not ready yet */
      }
      setTimeout(tick, 120);
    };
    tick();
    return stop;
  }

  onStatus("Loading the scanner…");
  await loadScript(ZXING_URL);
  const Z = window.ZXing;
  const hints = new Map();
  hints.set(Z.DecodeHintType.POSSIBLE_FORMATS, [Z.BarcodeFormat.UPC_A, Z.BarcodeFormat.UPC_E, Z.BarcodeFormat.EAN_13, Z.BarcodeFormat.EAN_8]);
  hints.set(Z.DecodeHintType.TRY_HARDER, true);
  const reader = new Z.BrowserMultiFormatReader(hints, 150);
  let done = false;
  onStatus("Point the camera at the barcode.");
  await reader.decodeFromConstraints(CONSTRAINTS, video, (result) => {
    if (result && !done) {
      done = true;
      reader.reset();
      onCode(result.getText());
    }
  });
  return () => {
    done = true;
    reader.reset();
  };
}
