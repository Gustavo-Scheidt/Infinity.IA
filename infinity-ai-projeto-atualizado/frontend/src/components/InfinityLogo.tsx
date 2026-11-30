import { useId } from "react";

const PATH = "M30 50C30 20 70 20 100 50C130 80 170 80 170 50C170 20 130 20 100 50C70 80 30 80 30 50Z";

interface Props {
  size?: number;
  /** "idle" = fluxo contínuo suave · "busy" = mais rápido (analisando) */
  mode?: "idle" | "busy";
}

/** Símbolo do infinito azul com luz percorrendo o laço e brilho pulsante. */
export function InfinityLogo({ size = 64, mode = "idle" }: Props) {
  const id = useId().replace(/:/g, "");
  return (
    <svg
      className={`inf-logo ${mode}`}
      viewBox="0 0 200 100"
      width={size * 2}
      height={size}
      role="img"
      aria-label="Infinity AI"
    >
      <defs>
        <linearGradient id={`g${id}`} x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stopColor="#22d3ee" />
          <stop offset="0.5" stopColor="#2f80ff" />
          <stop offset="1" stopColor="#1d4ed8" />
        </linearGradient>
        <filter id={`b${id}`} x="-20%" y="-40%" width="140%" height="180%">
          <feGaussianBlur stdDeviation="3" />
        </filter>
      </defs>
      <path className="inf-glow" d={PATH} fill="none" stroke="#2f80ff" strokeWidth="14" filter={`url(#b${id})`} />
      <path d={PATH} fill="none" stroke={`url(#g${id})`} strokeWidth="12" strokeLinejoin="round" />
      <path className="inf-flow-glow" d={PATH} pathLength={100} fill="none" stroke="#bfeaff" strokeWidth="5"
        strokeLinecap="round" filter={`url(#b${id})`} />
      <path className="inf-flow" d={PATH} pathLength={100} fill="none" stroke="#fff" strokeWidth="3"
        strokeLinecap="round" />
    </svg>
  );
}
