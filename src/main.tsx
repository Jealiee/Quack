import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { getCurrentWindow } from "@tauri-apps/api/window";
import { App } from "./App";
import "./styles.css";

function isOverlayWindow(): boolean {
  if (!("__TAURI_INTERNALS__" in window)) {
    return false;
  }

  try {
    return getCurrentWindow().label === "overlay";
  } catch {
    return false;
  }
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App overlay={isOverlayWindow()} />
  </StrictMode>
);
