/** The client's brand in one place: logo images and the speech-bubble motif from its brand art.
 *  The logo PNGs have a navy background, so they are only placed on `navy-theme` surfaces. */
import { useId, type ReactNode } from "react";
import logoUrl from "@/assets/if-logo-reversed.png";
import markUrl from "@/assets/if-mark.png";
import { cn } from "@/lib/utils";

export const IfMark = ({ className }: { className?: string }) =>
  <img src={markUrl} alt="Interactivity Foundation" className={cn("w-auto", className)} />;

export const IfLogo = ({ className }: { className?: string }) =>
  <img src={logoUrl} alt="Interactivity Foundation" className={cn("w-auto", className)} />;

const FILL = { gold: "var(--accent)", periwinkle: "var(--brand-periwinkle)", coral: "var(--brand-coral)", pink: "var(--brand-pink)" };
type Fill = keyof typeof FILL;

/** A speech bubble: a circle with one square corner (bottom-left before `rotate`). */
function Bubble({ x, y, size, fill, rotate = 0 }: { x: number; y: number; size: number; fill: Fill; rotate?: number }) {
  const r = size / 2;
  return (
    <path style={{ fill: FILL[fill] }} transform={`rotate(${rotate} ${x + r} ${y + r})`}
      d={`M${x} ${y + size}V${y + r}A${r} ${r} 0 0 1 ${x + r} ${y}A${r} ${r} 0 0 1 ${x + size} ${y + r}A${r} ${r} 0 0 1 ${x + r} ${y + size}Z`} />
  );
}

// One repeating tile, two rows of [color, rotation]. Varied on purpose, like the brand art.
const TILE: [Fill, number][][] = [
  [["gold", 0], ["periwinkle", 90], ["pink", 0], ["coral", 270], ["gold", 90], ["coral", 0], ["periwinkle", 270], ["pink", 90]],
  [["coral", 90], ["pink", 270], ["gold", 0], ["periwinkle", 0], ["pink", 270], ["periwinkle", 90], ["gold", 0], ["coral", 270]],
];
const CELL = 19;
const SIZE = 15;

/** A full-width strip of the bubble pattern, used as a border on navy banners. */
export function BubbleStrip({ className }: { className?: string }) {
  const id = `bubbles${useId().replace(/:/g, "")}`; // React ids contain ":", which breaks url(#…)
  return (
    <svg aria-hidden className={cn("block h-[38px] w-full", className)}>
      <defs>
        <pattern id={id} width={CELL * 8} height={CELL * 2} patternUnits="userSpaceOnUse">
          {TILE.map((cells, row) => cells.map(([fill, rotate], col) => (
            <Bubble key={`${row}-${col}`} x={col * CELL + 2} y={row * CELL + 2} size={SIZE}
              fill={fill} rotate={rotate} />
          )))}
        </pattern>
      </defs>
      <rect width="100%" height="100%" fill={`url(#${id})`} />
    </svg>
  );
}

/** A loose cluster of large bubbles for the right side of a banner. */
export function BubbleCluster({ className }: { className?: string }) {
  return (
    <svg aria-hidden viewBox="0 0 220 180" className={className}>
      <Bubble x={20} y={18} size={84} fill="gold" />
      <Bubble x={116} y={6} size={58} fill="coral" rotate={90} />
      <Bubble x={112} y={74} size={92} fill="periwinkle" rotate={270} />
      <Bubble x={44} y={112} size={52} fill="pink" rotate={180} />
      <Bubble x={4} y={110} size={26} fill="coral" rotate={90} />
    </svg>
  );
}

/** A navy page banner with the bubble border: the shared header of Home and New analysis. */
export function BrandBanner({ children, aside }: { children: ReactNode; aside?: ReactNode }) {
  return (
    <section className="navy-theme overflow-hidden rounded-2xl bg-background text-foreground shadow-card">
      <BubbleStrip />
      <div className="flex items-center gap-8 px-6 py-8 sm:px-10">
        <div className="min-w-0 flex-1">{children}</div>
        {aside}
      </div>
      <BubbleStrip className="rotate-180" />
    </section>
  );
}
