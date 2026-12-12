import { useEffect, useRef } from "react";

/**
 * Premium animated cursor: precise dot + lagging ring + ambient glow,
 * context-aware states, click ripples and magnetic CTA buttons.
 * Disabled automatically for touch devices, reduced motion and high-contrast mode.
 */
const TEXT_SEL =
  'input:not([type="checkbox"]):not([type="radio"]):not([type="range"]):not([type="submit"]):not([type="button"]):not([type="color"]):not([type="file"]), textarea, [contenteditable="true"]';
const DANGER_SEL = ".sos-btn, .btn-danger, .sos-orb";
const LINK_SEL =
  'a, button, [role="button"], select, label[for], summary, .category-card, .elderly-tile, .tilt-card, input[type="checkbox"], input[type="radio"], input[type="range"], input[type="file"]';
const MAGNET_SEL = ".btn-lg, .l-actions .btn-primary";

export default function CustomCursor() {
  const rootRef = useRef(null);
  const dotRef = useRef(null);
  const ringRef = useRef(null);
  const glowRef = useRef(null);

  useEffect(() => {
    const finePointer = window.matchMedia("(pointer: fine)");
    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)");
    const html = document.documentElement;
    const root = rootRef.current;
    if (!root) return undefined;

    let enabled = false;
    let raf = 0;
    const mouse = { x: -100, y: -100 };
    const ring = { x: -100, y: -100 };
    const glow = { x: -100, y: -100 };
    let magnetEl = null;

    const shouldEnable = () =>
      finePointer.matches && !reduced.matches && !html.classList.contains("high-contrast");

    const setState = (state) => {
      if (root.dataset.state !== state) root.dataset.state = state;
    };

    const releaseMagnet = () => {
      if (magnetEl) {
        magnetEl.style.removeProperty("--mag-x");
        magnetEl.style.removeProperty("--mag-y");
        magnetEl = null;
      }
    };

    const onMove = (e) => {
      mouse.x = e.clientX;
      mouse.y = e.clientY;
      root.classList.add("visible");

      // Magnetic pull for hero CTAs
      if (magnetEl) {
        const r = magnetEl.getBoundingClientRect();
        const dx = e.clientX - (r.left + r.width / 2);
        const dy = e.clientY - (r.top + r.height / 2);
        magnetEl.style.setProperty("--mag-x", `${dx * 0.22}px`);
        magnetEl.style.setProperty("--mag-y", `${dy * 0.3}px`);
      }
    };

    const onOver = (e) => {
      const t = e.target instanceof Element ? e.target : null;
      if (!t) return;

      const magnet = t.closest(MAGNET_SEL);
      if (magnet !== magnetEl) {
        releaseMagnet();
        if (magnet) magnetEl = magnet;
      }

      const interactive = t.closest(`${LINK_SEL}, ${TEXT_SEL}`);
      if (interactive && (interactive.disabled || interactive.getAttribute("aria-disabled") === "true")) {
        setState("disabled");
      } else if (t.closest(TEXT_SEL)) {
        setState("text");
      } else if (t.closest(DANGER_SEL)) {
        setState("danger");
      } else if (interactive) {
        setState("link");
      } else {
        setState("default");
      }
    };

    const onDown = (e) => {
      root.classList.add("pressed");
      const ripple = document.createElement("span");
      ripple.className = `cursor-ripple ${root.dataset.state === "danger" ? "danger" : ""}`;
      ripple.style.left = `${e.clientX}px`;
      ripple.style.top = `${e.clientY}px`;
      root.appendChild(ripple);
      ripple.addEventListener("animationend", () => ripple.remove(), { once: true });
    };

    const onUp = () => root.classList.remove("pressed");
    const onLeaveWindow = () => {
      root.classList.remove("visible");
      releaseMagnet();
    };

    const loop = () => {
      ring.x += (mouse.x - ring.x) * 0.2;
      ring.y += (mouse.y - ring.y) * 0.2;
      glow.x += (mouse.x - glow.x) * 0.08;
      glow.y += (mouse.y - glow.y) * 0.08;
      if (dotRef.current) dotRef.current.style.transform = `translate3d(${mouse.x}px, ${mouse.y}px, 0)`;
      if (ringRef.current) ringRef.current.style.transform = `translate3d(${ring.x}px, ${ring.y}px, 0)`;
      if (glowRef.current) glowRef.current.style.transform = `translate3d(${glow.x}px, ${glow.y}px, 0)`;
      raf = requestAnimationFrame(loop);
    };

    const enable = () => {
      if (enabled) return;
      enabled = true;
      html.classList.add("has-custom-cursor");
      window.addEventListener("pointermove", onMove, { passive: true });
      document.addEventListener("pointerover", onOver, { passive: true });
      window.addEventListener("pointerdown", onDown, { passive: true });
      window.addEventListener("pointerup", onUp, { passive: true });
      document.addEventListener("pointerleave", onLeaveWindow);
      window.addEventListener("blur", onLeaveWindow);
      raf = requestAnimationFrame(loop);
    };

    const disable = () => {
      if (!enabled) return;
      enabled = false;
      html.classList.remove("has-custom-cursor");
      root.classList.remove("visible", "pressed");
      releaseMagnet();
      window.removeEventListener("pointermove", onMove);
      document.removeEventListener("pointerover", onOver);
      window.removeEventListener("pointerdown", onDown);
      window.removeEventListener("pointerup", onUp);
      document.removeEventListener("pointerleave", onLeaveWindow);
      window.removeEventListener("blur", onLeaveWindow);
      cancelAnimationFrame(raf);
    };

    const sync = () => (shouldEnable() ? enable() : disable());
    sync();

    finePointer.addEventListener?.("change", sync);
    reduced.addEventListener?.("change", sync);
    const mo = new MutationObserver(sync);
    mo.observe(html, { attributes: true, attributeFilter: ["class"] });

    return () => {
      disable();
      finePointer.removeEventListener?.("change", sync);
      reduced.removeEventListener?.("change", sync);
      mo.disconnect();
    };
  }, []);

  return (
    <div ref={rootRef} className="custom-cursor" data-state="default" aria-hidden="true">
      <div ref={glowRef} className="cursor-glow" />
      <div ref={ringRef} className="cursor-ring-pos">
        <div className="cursor-ring" />
      </div>
      <div ref={dotRef} className="cursor-dot-pos">
        <div className="cursor-dot" />
      </div>
    </div>
  );
}
