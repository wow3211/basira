import { useState } from "react";
import Emblem from "./Emblem";
import Wordmark from "./Wordmark";

// Emblem + animated wordmark. "stacked" mirrors the original logo (eye above
// the word); "inline" sits them side by side for the sidebar / navbar.
// The eye is drawn first, then the pen "writes" بصيرة. Hover replays it.
export default function BrandMark({ layout = "inline", size = 44, className = "", animated = true }) {
  const [run, setRun] = useState(0);
  const stacked = layout === "stacked";
  const eyeH = stacked ? Math.round(size * 0.95) : Math.round(size * 0.8);
  const wordH = size;
  const eyeDur = 1.4;
  return (
    <span
      className={`inline-flex ${stacked ? "flex-col items-center gap-1" : "flex-row items-center gap-2.5"} ${className}`}
      onMouseEnter={() => animated && setRun((n) => n + 1)}
    >
      <Emblem key={`e${run}`} height={eyeH} animated={animated} delay={0.1} duration={eyeDur} />
      <Wordmark key={`w${run}`} height={wordH} delay={animated ? 0.1 + eyeDur * 0.8 : 0} replayOnHover={false} animated={animated} />
    </span>
  );
}
