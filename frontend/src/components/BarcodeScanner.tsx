import { useCallback, useEffect, useRef, useState } from "react";
import { BrowserMultiFormatReader, type IScannerControls } from "@zxing/browser";
import { BarcodeFormat, DecodeHintType } from "@zxing/library";
import { extractIsbnFromScan } from "../lib/isbn";
import { AlertCircleIcon, CloseIcon, ViewfinderIcon } from "./Graphics";

interface BarcodeScannerProps {
  onDetected: (isbn13: string) => void;
  onClose: () => void;
}

function getCameraErrorMessage(err: unknown): string {
  if (typeof window !== "undefined" && !window.isSecureContext) {
    const host = window.location.hostname;
    if (host !== "localhost" && host !== "127.0.0.1") {
      return "Camera access requires HTTPS on mobile devices. Use manual ISBN-13 entry below.";
    }
  }
  if (!navigator.mediaDevices?.getUserMedia) {
    return "This browser does not support camera access. Enter the ISBN-13 manually instead.";
  }
  if (err instanceof DOMException) {
    if (err.name === "NotAllowedError" || err.name === "PermissionDeniedError") {
      return "Camera permission was denied. Allow camera access in browser settings or enter the ISBN-13 manually.";
    }
    if (err.name === "NotFoundError" || err.name === "DevicesNotFoundError") {
      return "No camera was found on this device. Enter the ISBN-13 manually instead.";
    }
    if (err.name === "NotReadableError") {
      return "Camera is already in use by another app. Close it and retry, or enter the ISBN-13 manually.";
    }
  }
  return "Could not start the barcode scanner. Enter the ISBN-13 manually instead.";
}

export function BarcodeScanner({ onDetected, onClose }: BarcodeScannerProps) {
  const videoRef = useRef<HTMLVideoElement | null>(null);
  const controlsRef = useRef<IScannerControls | null>(null);
  const stoppedRef = useRef(false);
  const [error, setError] = useState<string | null>(null);
  const [lastIgnored, setLastIgnored] = useState<string | null>(null);

  const stopCamera = useCallback(() => {
    stoppedRef.current = true;
    try {
      controlsRef.current?.stop();
    } catch {
      // Ignore stop errors if already stopped.
    }
    controlsRef.current = null;

    const video = videoRef.current;
    if (video?.srcObject) {
      const stream = video.srcObject;
      if (stream instanceof MediaStream) {
        for (const track of stream.getTracks()) {
          track.stop();
        }
      }
      video.srcObject = null;
    }
  }, []);

  useEffect(() => {
    stoppedRef.current = false;

    const host = window.location.hostname;
    if (!window.isSecureContext && host !== "localhost" && host !== "127.0.0.1") {
      setError("Camera access requires HTTPS on mobile devices. Use manual ISBN-13 entry below.");
      return;
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("This browser does not support camera access. Enter the ISBN-13 manually instead.");
      return;
    }

    const hints = new Map<DecodeHintType, unknown>();
    hints.set(DecodeHintType.POSSIBLE_FORMATS, [
      BarcodeFormat.EAN_13,
      BarcodeFormat.QR_CODE,
    ]);
    const reader = new BrowserMultiFormatReader(hints);

    let active = true;
    const videoEl = videoRef.current;
    if (!videoEl) {
      return;
    }

    reader
      .decodeFromConstraints(
        {
          video: {
            facingMode: { ideal: "environment" },
          },
        },
        videoEl,
        (result, _scanErr, controls) => {
          if (!active || stoppedRef.current) {
            controls.stop();
            return;
          }
          controlsRef.current = controls;
          if (!result) {
            return;
          }
          const rawText = result.getText();
          const isbn = extractIsbnFromScan(rawText);
          if (isbn) {
            stopCamera();
            onDetected(isbn);
          } else {
            setLastIgnored(rawText.slice(0, 40));
          }
        },
      )
      .then((controls) => {
        if (!active || stoppedRef.current) {
          controls.stop();
          return;
        }
        controlsRef.current = controls;
      })
      .catch((err: unknown) => {
        if (!active || stoppedRef.current) {
          return;
        }
        setError(getCameraErrorMessage(err));
      });

    return () => {
      active = false;
      stopCamera();
    };
  }, [onDetected, stopCamera]);

  const handleClose = () => {
    stopCamera();
    onClose();
  };

  return (
    <div
      className="modal-backdrop"
      role="dialog"
      aria-modal="true"
      aria-labelledby="scanner-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) {
          handleClose();
        }
      }}
    >
      <div className="modal-card">
        <div className="modal-head">
          <h3 id="scanner-title" className="status-inline">
            <ViewfinderIcon />
            Scan ISBN Barcode or QR
          </h3>
          <button
            type="button"
            className="icon-btn"
            onClick={handleClose}
            aria-label="Close barcode scanner"
          >
            <CloseIcon />
          </button>
        </div>

        {error ? (
          <div className="alert-banner alert-error" role="alert">
            <AlertCircleIcon />
            <span>{error}</span>
          </div>
        ) : (
          <>
            <div className="scanner-viewport">
              <video
                ref={videoRef}
                className="scanner-video"
                autoPlay
                playsInline
                muted
              />
              <div className="scanner-mask" aria-hidden="true">
                <span className="corner corner-tl" />
                <span className="corner corner-tr" />
                <span className="corner corner-bl" />
                <span className="corner corner-br" />
                <span className="scanner-sweep" />
              </div>
            </div>
            <p className="hint-muted" style={{ margin: 0, fontSize: "0.84rem" }}>
              Align the book&rsquo;s EAN-13 barcode or a QR link inside the frame.
            </p>
            {lastIgnored && (
              <div className="alert-banner alert-warn" role="status">
                <AlertCircleIcon />
                <span>
                  Ignored code without valid ISBN-13: <code>{lastIgnored}</code>
                </span>
              </div>
            )}
          </>
        )}

        <button type="button" className="btn" onClick={handleClose}>
          Enter ISBN-13 manually instead
        </button>
      </div>
    </div>
  );
}

export default BarcodeScanner;
