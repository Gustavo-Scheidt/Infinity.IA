import { useEffect, useRef } from "react";

interface Dust {
  t: number; // posição na curva (radianos)
  speed: number;
  dx: number; dy: number; // espessura da fita
  size: number;
  ox: number; oy: number; vx: number; vy: number; // deslocamento causado pelo mouse
}

const gauss = () => (Math.random() + Math.random() + Math.random() - 1.5) / 1.5;

/** Enxame de partículas que percorre a lemniscata (o símbolo do infinito) e se afasta do cursor. */
export function InfinityParticles() {
  const ref = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const canvas = ref.current;
    const ctx = canvas?.getContext("2d");
    const box = canvas?.parentElement;
    if (!canvas || !ctx || !box) return;
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    let w = 0, h = 0, raf = 0, last = performance.now(), time = 0;
    let dust: Dust[] = [];
    const mouse = { x: -9999, y: -9999 };

    const build = () => {
      const n = w < 420 ? 220 : 420;
      dust = Array.from({ length: n }, () => ({
        t: Math.random() * Math.PI * 2,
        speed: 0.16 + Math.random() * 0.12,
        dx: gauss() * 11, dy: gauss() * 11,
        size: 0.7 + Math.random() * 1.5,
        ox: 0, oy: 0, vx: 0, vy: 0,
      }));
    };

    const resize = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2);
      const r = box.getBoundingClientRect();
      w = r.width; h = r.height;
      canvas.width = w * dpr;
      canvas.height = h * dpr;
      canvas.style.width = `${w}px`;
      canvas.style.height = `${h}px`;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      build();
    };

    const frame = (now: number) => {
      const dt = Math.min((now - last) / 1000, 0.05);
      last = now;
      if (!reduce) time += dt;
      ctx.clearRect(0, 0, w, h);
      ctx.globalCompositeOperation = "lighter";
      const a = Math.min(w * 0.46, h * 1.05);
      const cx = w / 2, cy = h / 2;
      for (const p of dust) {
        if (!reduce) p.t += p.speed * dt;
        const s = Math.sin(p.t), c = Math.cos(p.t), k = 1 + s * s;
        const bx = cx + (a * c) / k + p.dx;
        const by = cy + ((a * s * c) / k) * 1.45 + p.dy;
        // repulsão do cursor + mola de volta
        const mx = bx + p.ox - mouse.x, my = by + p.oy - mouse.y;
        const md = Math.hypot(mx, my);
        if (md < 95 && md > 0.1) {
          const f = (1 - md / 95) * 1.7;
          p.vx += (mx / md) * f; p.vy += (my / md) * f;
        }
        p.vx = (p.vx - p.ox * 0.035) * 0.9; p.vy = (p.vy - p.oy * 0.035) * 0.9;
        p.ox += p.vx; p.oy += p.vy;
        const x = bx + p.ox, y = by + p.oy;
        // onda de luz que percorre a curva
        const wave = 0.5 + 0.5 * Math.sin(p.t * 1.0 - time * 1.7);
        const alpha = 0.42 + 0.58 * wave * wave;
        const hue = 195 + (x / w) * 70; // ciano -> azul -> violeta
        ctx.fillStyle = `hsla(${hue}, 100%, 64%, ${alpha})`;
        ctx.beginPath(); ctx.arc(x, y, p.size * (0.8 + wave * 0.5), 0, Math.PI * 2); ctx.fill();
      }
      ctx.globalCompositeOperation = "source-over";
      if (!reduce) raf = requestAnimationFrame(frame);
    };

    const move = (e: MouseEvent) => {
      const r = canvas.getBoundingClientRect();
      mouse.x = e.clientX - r.left; mouse.y = e.clientY - r.top;
    };
    const leave = () => { mouse.x = mouse.y = -9999; };

    resize();
    raf = requestAnimationFrame(frame);
    const ro = new ResizeObserver(resize);
    ro.observe(box);
    window.addEventListener("mousemove", move);
    window.addEventListener("mouseout", leave);
    return () => {
      cancelAnimationFrame(raf);
      ro.disconnect();
      window.removeEventListener("mousemove", move);
      window.removeEventListener("mouseout", leave);
    };
  }, []);

  return <canvas ref={ref} className="inf-particles" aria-hidden="true" />;
}
