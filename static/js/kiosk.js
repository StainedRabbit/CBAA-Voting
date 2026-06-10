const video = document.getElementById("qr-video");
const input = document.getElementById("student-id-input");
const statusText = document.getElementById("scanner-status");
const startButton = document.getElementById("start-camera");
const stopButton = document.getElementById("stop-camera");
const scanForm = input.form;

let stream = null;
let scannerRunning = false;
let detector = null;
const canvas = document.createElement("canvas");
const canvasContext = canvas.getContext("2d");

function setScannerStatus(message, tone = "info") {
  statusText.textContent = message;
  statusText.classList.remove("is-info", "is-success", "is-error");
  statusText.classList.add(`is-${tone}`);
}

async function startScanner() {
  if (scannerRunning) return;

  if (!window.isSecureContext) {
    setScannerStatus(
      "Camera access needs localhost or HTTPS. Use http://127.0.0.1:8000/kiosk/ on this device.",
      "error"
    );
    return;
  }

  if (!navigator.mediaDevices?.getUserMedia) {
    setScannerStatus("This browser cannot open the camera. Enter student number manually.", "error");
    return;
  }

  if (!("BarcodeDetector" in window) && typeof window.jsQR !== "function") {
    setScannerStatus("QR decoding is unavailable in this browser. Enter student number manually.", "error");
    return;
  }

  detector = await createNativeDetector();
  await openCameraPreview();
  setScannerStatus("Scanning for QR code");
  scannerRunning = true;
  requestAnimationFrame(scanFrame);
}

async function createNativeDetector() {
  if (!("BarcodeDetector" in window)) {
    return null;
  }

  try {
    return new BarcodeDetector({ formats: ["qr_code"] });
  } catch {
    return null;
  }
}

async function scanFrame() {
  if (!scannerRunning) return;

  const result = await readQrCode();
  if (result) {
    input.value = result;
    setScannerStatus("QR code found. Checking student ID...");
    stopScanner(false);
    input.form.requestSubmit();
    return;
  }

  requestAnimationFrame(scanFrame);
}

async function readQrCode() {
  if (!video.videoWidth || !video.videoHeight) {
    return "";
  }

  if (detector) {
    try {
      const codes = await detector.detect(video);
      if (codes.length) {
        return codes[0].rawValue.trim();
      }
    } catch {
      detector = null;
    }
  }

  if (typeof window.jsQR !== "function") {
    return "";
  }

  canvas.width = video.videoWidth;
  canvas.height = video.videoHeight;
  canvasContext.drawImage(video, 0, 0, canvas.width, canvas.height);
  const imageData = canvasContext.getImageData(0, 0, canvas.width, canvas.height);
  const code = window.jsQR(imageData.data, imageData.width, imageData.height, {
    inversionAttempts: "dontInvert",
  });
  return code?.data?.trim() || "";
}

async function openCameraPreview() {
  stream = await navigator.mediaDevices.getUserMedia({
    video: {
      facingMode: { ideal: "environment" },
      width: { ideal: 1280 },
      height: { ideal: 720 },
    },
    audio: false,
  });
  video.srcObject = stream;
  await video.play();
  startButton.hidden = true;
  stopButton.hidden = false;
}

function stopScanner(showStoppedMessage = true) {
  scannerRunning = false;
  if (stream) {
    stream.getTracks().forEach((track) => track.stop());
  }
  stream = null;
  video.srcObject = null;
  startButton.hidden = false;
  stopButton.hidden = true;
  if (showStoppedMessage) {
    setScannerStatus("Camera stopped. Click Start Camera to scan again.");
  }
}

function cameraErrorMessage(error) {
  if (error.name === "NotAllowedError") {
    return "Camera permission was blocked. Allow camera access in the browser, then try again.";
  }
  if (error.name === "NotFoundError") {
    return "No camera was found on this device. Enter student number manually.";
  }
  if (error.name === "NotReadableError") {
    return "The camera is already in use by another app. Close it, then try again.";
  }
  return "Camera could not start. Enter student number manually.";
}

startButton.addEventListener("click", () => {
  setScannerStatus("Opening camera...");
  startScanner().catch((error) => {
    setScannerStatus(cameraErrorMessage(error), "error");
  });
});

stopButton.addEventListener("click", stopScanner);

scanForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const studentId = input.value.trim();
  if (!studentId) {
    setScannerStatus("Scan or enter a student number.", "error");
    input.focus();
    return;
  }

  setScannerStatus("Checking student ID...");
  try {
    const response = await fetch(scanForm.action, {
      method: "POST",
      body: new FormData(scanForm),
      headers: {
        "X-Requested-With": "XMLHttpRequest",
      },
    });
    const data = await response.json();
    if (data.ok && data.redirect_url) {
      setScannerStatus("Student found. Opening ballot...", "success");
      window.location.href = data.redirect_url;
      return;
    }
    setScannerStatus(data.message || "Student number could not be verified.", "error");
    input.select();
  } catch {
    setScannerStatus("Could not check the student number. Try again.", "error");
  }
});
