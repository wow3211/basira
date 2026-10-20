import { useEffect, useId, useState } from "react";
import { motion } from "framer-motion";

// "بصيرة" drawn as a calligrapher would write it: the pen starts at the right
// edge (RTL) and the ink follows it, leaving a gold stroke that settles into
// the brand cream. Outline comes from the Amiri Bold glyphs.
const WORD = "M149 -337Q175 -354 206 -336Q275 -296 299 -232Q323 -168 307 -100Q275 37 165 39Q87 39 67 -17Q47 -74 71 -160Q96 -249 138 -306Q140 -332 149 -337ZM258 -122Q221 -180 160 -182Q133 -184 121 -161Q88 -101 173 -101Q228 -101 258 -122ZM207 -617Q213 -625 224 -622Q244 -615 263 -604Q282 -593 298 -579Q306 -571 301 -561L253 -485Q245 -474 235 -483Q231 -487 218 -496Q204 -504 182 -517L149 -463Q142 -453 131 -461Q126 -465 108 -476Q89 -487 58 -506Q47 -512 55 -523L103 -595Q109 -603 120 -600Q150 -590 176 -571ZM289 153Q274 142 278 129Q282 116 303 121Q400 141 464 116Q595 66 649 -33Q648 -51 597 -122Q590 -130 593 -141L621 -243Q638 -303 673 -228Q719 -126 694 -11Q679 58 618 132Q557 206 494 214Q391 226 289 153ZM848 -300Q850 -290 852 -268Q854 -247 858 -215Q866 -151 880 -131Q895 -110 924 -104Q952 -98 958 -73Q960 -67 958 -58Q957 -49 954 -35Q942 15 919 15Q807 15 807 -176Q768 -98 684 -99Q631 -99 621 -149Q614 -190 630 -208Q654 -235 675 -220Q681 -216 684 -214Q741 -210 764 -228Q787 -246 806 -304Q813 -326 829 -323Q845 -320 848 -300ZM821 75Q827 67 838 70Q858 77 877 88Q896 99 912 113Q920 121 915 131L867 207Q859 218 849 209Q845 205 832 196Q818 188 796 175L763 229Q756 239 745 231Q740 227 722 216Q703 205 672 186Q661 180 669 169L717 97Q723 89 734 92Q764 102 790 121ZM1150 6Q1140 33 1135 57Q1129 85 1109 82Q1085 78 1099 29Q1104 10 1107 1Q1110 -8 1110 -9Q1084 -17 1062 -33Q1039 -49 1020 -72Q965 15 919 15Q896 15 887 -12Q869 -70 901 -100Q906 -105 918 -105Q976 -105 1028 -166Q1036 -176 1045 -174Q1055 -172 1067 -159Q1104 -116 1173 -109Q1202 -151 1236 -190Q1271 -229 1311 -263Q1391 -333 1451 -346Q1497 -355 1540 -325Q1583 -295 1594 -249Q1579 -177 1547 -125Q1568 -118 1592 -113Q1616 -108 1641 -105Q1662 -104 1667 -59Q1671 -13 1661 2Q1653 14 1642 15Q1563 24 1443 -36Q1320 37 1150 6ZM1514 -192Q1437 -245 1345 -191Q1254 -137 1224 -103Q1289 -106 1376 -130Q1462 -154 1514 -192ZM1691 -213 1720 -275Q1735 -308 1746 -288Q1795 -205 1769 -94Q1744 15 1640 15Q1620 15 1611 -19Q1607 -36 1605 -50Q1603 -63 1603 -73Q1603 -93 1624 -102Q1632 -105 1640 -105Q1696 -104 1724 -128Q1718 -155 1701 -173Q1682 -194 1691 -213ZM1701 108Q1707 100 1718 103Q1738 110 1756 121Q1775 132 1791 146Q1799 154 1794 164L1746 240Q1739 250 1728 242Q1718 234 1656 197Q1645 190 1652 180Z";
const VB = { x: 30, y: -650, w: 1790, h: 920 };
const RIGHT = VB.x + VB.w;
const DURATION = 2.6;

function prefersReducedMotion() {
  try { return window.matchMedia("(prefers-reduced-motion: reduce)").matches; } catch { return false; }
}

export default function Wordmark({ height = 48, className = "", replayOnHover = true, delay = 0.25, animated = true }) {
  const uid = useId().replace(/:/g, "");
  const [run, setRun] = useState(0);
  const [still, setStill] = useState(!animated);
  useEffect(() => { if (animated) setStill(prefersReducedMotion()); }, [animated]);

  const ease = [0.45, 0.05, 0.25, 1];
  const width = Math.round((height * VB.w) / VB.h);
  const t = { duration: DURATION, ease, delay };

  return (
    <span
      className={`inline-block text-basira-cream select-none ${className}`}
      style={{ height, width }}
      onMouseEnter={replayOnHover ? () => setRun((n) => n + 1) : undefined}
      role="img"
      aria-label="بصيرة"
    >
      <svg key={run} viewBox={`${VB.x} ${VB.y} ${VB.w} ${VB.h}`} width={width} height={height} style={{ overflow: "visible", display: "block" }} aria-hidden="true">
        <defs>
          <clipPath id={`clip-${uid}`}>
            {still ? (
              <rect x={VB.x} y={VB.y - 200} width={VB.w} height={VB.h + 400} />
            ) : (
              <motion.rect y={VB.y - 200} height={VB.h + 400} initial={{ x: RIGHT, width: 0 }} animate={{ x: VB.x, width: VB.w }} transition={t} />
            )}
          </clipPath>
        </defs>

        <g clipPath={`url(#clip-${uid})`}>
          <path d={WORD} fill="currentColor" />
          {!still && (
            <motion.path d={WORD} fill="rgb(var(--basira-gold))" initial={{ opacity: 1 }} animate={{ opacity: 0 }} transition={{ duration: 1.1, delay: delay + DURATION * 0.55, ease: "easeOut" }} />
          )}
        </g>

        {!still && (
          <motion.g initial={{ x: 0, y: 0, opacity: 0 }} animate={{ x: -VB.w, y: [0, -60, 20, -70, 10, -50, 0], opacity: [0, 1, 1, 1, 1, 0] }} transition={{ x: t, y: { ...t, ease: "easeInOut" }, opacity: { ...t, times: [0, 0.04, 0.5, 0.9, 0.97, 1] } }}>
            <g transform={`translate(${RIGHT} -120)`}>
              <circle r="46" fill="rgb(var(--basira-gold))" opacity=".22" />
              <circle r="20" fill="rgb(var(--basira-gold))" />
              <path d="M0 0 L190 -210" stroke="rgb(var(--basira-gold))" strokeWidth="14" strokeLinecap="round" opacity=".85" />
            </g>
          </motion.g>
        )}
      </svg>
    </span>
  );
}
