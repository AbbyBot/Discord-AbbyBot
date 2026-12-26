import { useEffect, useRef } from "react";

/**
 * The banner's sky: ribbons of light that wave, and bubbles that float up. The ribbons follow the
 * pointer, the bubbles avoid it and burst when clicked. With `still`, a single quiet frame.
 */

interface Ribbon {
  /** Where it enters and leaves, from 0 (top) to 1 (bottom). */
  from: number;
  to: number;
  wave: number;
  length: number;
  speed: number;
  phase: number;
  opacity: number;
}

const RIBBONS: Ribbon[] = [
  { from: 1.02, to: 0.42, wave: 0.15, length: 5.4, speed: 0.32, phase: 0, opacity: 0.42 },
  { from: 0.86, to: 0.5, wave: 0.18, length: 6.6, speed: -0.24, phase: 2.1, opacity: 0.3 },
  { from: 1.12, to: 0.14, wave: 0.13, length: 4.6, speed: 0.42, phase: 4, opacity: 0.55 },
];

interface Bubble {
  x: number;
  y: number;
  radius: number;
  speed: number;
  phase: number;
  /** Speed given by the pointer. */
  push: number;
}

interface Drop {
  x: number;
  y: number;
  dx: number;
  dy: number;
  /** From 1 to 0. */
  life: number;
  /** The ring of the bubble that burst; 0 for the drops. */
  ring: number;
}

const BUBBLES = 13;
const STEP = 14;

const newBubble = (width: number, y: number): Bubble => {
  const radius = 5 + Math.random() ** 2 * 26;
  return {
    x: width * (0.3 + Math.random() * 0.7),
    y,
    radius,
    speed: 9 + 130 / (radius + 5),
    phase: Math.random() * 7,
    push: 0,
  };
};

function drawRibbon(
  context: CanvasRenderingContext2D,
  ribbon: Ribbon,
  size: { width: number; height: number },
  time: number,
  pointer: { x: number; y: number; force: number },
) {
  const { width, height } = size;
  const top: [number, number][] = [];
  const bottom: [number, number][] = [];
  for (let x = -STEP; x <= width + STEP; x += STEP) {
    const along = x / width;
    const angle = along * ribbon.length + time * ribbon.speed + ribbon.phase;
    let y = height * (ribbon.from + (ribbon.to - ribbon.from) * along + ribbon.wave * Math.sin(angle));
    y += (pointer.y - y) * 0.3 * pointer.force * Math.exp(-(((x - pointer.x) / 150) ** 2));
    const thickness = height * (0.07 + 0.2 * along) * (0.65 + 0.35 * Math.sin(angle * 1.3 + 1));
    top.push([x, y]);
    bottom.unshift([x, y + thickness]);
  }
  const fill = context.createLinearGradient(0, 0, width, 0);
  fill.addColorStop(0, "rgb(79 208 255 / 0)");
  fill.addColorStop(0.6, "rgb(98 216 255 / .6)");
  fill.addColorStop(1, "rgb(141 245 196 / .85)");
  const light = context.createLinearGradient(0, 0, width, 0);
  light.addColorStop(0, "rgb(255 255 255 / 0)");
  light.addColorStop(0.75, "rgb(255 255 255 / .9)");
  light.addColorStop(1, "rgb(255 255 255 / .3)");

  context.globalAlpha = ribbon.opacity;
  context.fillStyle = fill;
  context.beginPath();
  for (const [x, y] of [...top, ...bottom]) context.lineTo(x, y);
  context.fill();
  context.globalAlpha = Math.min(1, ribbon.opacity * 1.7);
  context.strokeStyle = light;
  context.lineWidth = 1.4;
  context.beginPath();
  for (const [x, y] of top) context.lineTo(x, y);
  context.stroke();
  context.globalAlpha = 1;
}

function drawBubble(context: CanvasRenderingContext2D, x: number, y: number, radius: number) {
  const glass = context.createRadialGradient(x - radius * 0.3, y - radius * 0.45, 0, x, y, radius);
  glass.addColorStop(0, "rgb(255 255 255 / .75)");
  glass.addColorStop(0.35, "rgb(159 228 255 / .2)");
  glass.addColorStop(0.85, "rgb(92 196 255 / .1)");
  glass.addColorStop(1, "rgb(200 240 255 / .4)");
  context.fillStyle = glass;
  context.beginPath();
  context.arc(x, y, radius, 0, Math.PI * 2);
  context.fill();
}

export function Sky({ still }: { still: boolean }) {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const banner = canvas?.parentElement;
    const context = canvas?.getContext("2d");
    if (!canvas || !banner || !context) return;

    const size = { width: 0, height: 0 };
    const pointer = { x: 0, y: 0, force: 0, inside: false };
    const lean = { x: 0, y: 0 };
    let bubbles: Bubble[] = [];
    let drops: Drop[] = [];
    let time = 0;
    let last = 0;
    let frame = 0;

    const bubbleX = (bubble: Bubble) => bubble.x + Math.sin(time * 0.8 + bubble.phase) * 9;
    const under = (x: number, y: number) =>
      bubbles.find((bubble) => Math.hypot(bubbleX(bubble) - x, bubble.y - y) < bubble.radius + 6);

    const draw = () => {
      context.clearRect(0, 0, size.width, size.height);
      for (const ribbon of RIBBONS) drawRibbon(context, ribbon, size, time, pointer);
      for (const bubble of bubbles) drawBubble(context, bubbleX(bubble), bubble.y, bubble.radius);
      for (const drop of drops) {
        context.globalAlpha = drop.life;
        context.beginPath();
        if (drop.ring) {
          context.strokeStyle = "#e4f8ff";
          context.lineWidth = 2 * drop.life;
          context.arc(drop.x, drop.y, drop.ring * (1.7 - 0.7 * drop.life), 0, Math.PI * 2);
          context.stroke();
        } else {
          context.fillStyle = "#e4f8ff";
          context.arc(drop.x, drop.y, 2.4 * drop.life, 0, Math.PI * 2);
          context.fill();
        }
      }
      context.globalAlpha = 1;
    };

    const move = (seconds: number) => {
      time += seconds;
      const ease = 1 - Math.exp(-seconds * 4);
      pointer.force += ((pointer.inside ? 1 : 0) - pointer.force) * ease;
      const goal = pointer.inside
        ? { x: pointer.x / size.width - 0.5, y: pointer.y / size.height - 0.5 }
        : { x: 0, y: 0 };
      lean.x += (goal.x - lean.x) * ease;
      lean.y += (goal.y - lean.y) * ease;
      // AbbyBot breathes, and leans away a little: she is closer than the sky.
      banner.style.setProperty("--lean-x", `${(lean.x * -16).toFixed(2)}px`);
      banner.style.setProperty("--lean-y", `${(lean.y * -8 + Math.sin(time * 1.5) * 1.8).toFixed(2)}px`);

      bubbles = bubbles.map((bubble) => {
        const away = bubbleX(bubble) - pointer.x;
        const near = pointer.inside && Math.hypot(away, bubble.y - pointer.y) < bubble.radius + 60;
        const push = bubble.push * Math.exp(-seconds * 2) + (near ? Math.sign(away) * 90 * seconds : 0);
        const next = { ...bubble, push, x: bubble.x + push * seconds, y: bubble.y - bubble.speed * seconds };
        return next.y < -next.radius ? newBubble(size.width, size.height + 40) : next;
      });
      drops = drops
        .map((drop) => ({
          ...drop,
          x: drop.x + drop.dx * seconds,
          y: drop.y + drop.dy * seconds,
          dy: drop.ring ? 0 : drop.dy + 260 * seconds,
          life: drop.life - seconds * 2.2,
        }))
        .filter((drop) => drop.life > 0);
    };

    const tick = (now: number) => {
      // After a pause (another tab, scrolled away) it goes on from where it was.
      move(last ? Math.min((now - last) / 1000, 0.05) : 0);
      last = now;
      draw();
      frame = requestAnimationFrame(tick);
    };
    const stop = () => {
      cancelAnimationFrame(frame);
      frame = 0;
      last = 0;
    };

    const resize = () => {
      const before = size.width;
      size.width = banner.clientWidth;
      size.height = banner.clientHeight;
      const ratio = Math.min(devicePixelRatio, 2);
      canvas.width = size.width * ratio;
      canvas.height = size.height * ratio;
      context.setTransform(ratio, 0, 0, ratio, 0, 0);
      if (before) bubbles = bubbles.map((bubble) => ({ ...bubble, x: (bubble.x * size.width) / before }));
      else bubbles = Array.from({ length: BUBBLES }, () => newBubble(size.width, Math.random() * size.height));
      draw();
    };
    const sizes = new ResizeObserver(resize);
    resize();
    sizes.observe(banner);
    if (still) return () => sizes.disconnect();

    const seen = new IntersectionObserver(([entry]) => {
      stop();
      if (entry?.isIntersecting) frame = requestAnimationFrame(tick);
    });
    seen.observe(banner);

    const place = (event: PointerEvent) => {
      const box = canvas.getBoundingClientRect();
      pointer.x = event.clientX - box.left;
      pointer.y = event.clientY - box.top;
    };
    const onMove = (event: PointerEvent) => {
      if (event.pointerType === "touch") return;
      place(event);
      pointer.inside = true;
      banner.style.cursor = under(pointer.x, pointer.y) ? "pointer" : "";
    };
    const onLeave = () => {
      pointer.inside = false;
    };
    const onDown = (event: PointerEvent) => {
      if ((event.target as Element).closest("a")) return;
      place(event);
      const hit = under(pointer.x, pointer.y);
      if (!hit) return;
      const x = bubbleX(hit);
      drops.push({ x, y: hit.y, dx: 0, dy: 0, life: 1, ring: hit.radius });
      for (let index = 0; index < 9; index++) {
        const angle = (index / 9) * Math.PI * 2;
        const speed = 50 + Math.random() * 90;
        drops.push({
          x: x + Math.cos(angle) * hit.radius,
          y: hit.y + Math.sin(angle) * hit.radius,
          dx: Math.cos(angle) * speed,
          dy: Math.sin(angle) * speed,
          life: 1,
          ring: 0,
        });
      }
      bubbles = bubbles.map((bubble) => (bubble === hit ? newBubble(size.width, size.height + 60) : bubble));
    };
    banner.addEventListener("pointermove", onMove);
    banner.addEventListener("pointerleave", onLeave);
    banner.addEventListener("pointerdown", onDown);
    return () => {
      stop();
      sizes.disconnect();
      seen.disconnect();
      banner.removeEventListener("pointermove", onMove);
      banner.removeEventListener("pointerleave", onLeave);
      banner.removeEventListener("pointerdown", onDown);
      banner.style.cursor = "";
    };
  }, [still]);

  return <canvas ref={ref} aria-hidden="true" />;
}
