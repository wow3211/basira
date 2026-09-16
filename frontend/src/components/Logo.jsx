import { motion } from "framer-motion";

/**
 * The Basira wordmark, with a restrained entrance animation: a soft
 * scale+fade-in on mount and a very slow, subtle glow breathing behind it
 * ("insight" - something gradually becoming clear - fits the brand meaning
 * of "Basira" better than a flashy spin or bounce would).
 *
 * `animated` is on by default for the hero section; set it false anywhere
 * the logo appears repeatedly (e.g. the navbar) so it doesn't replay the
 * entrance animation on every page navigation.
 */
export default function Logo({ size = "md", animated = true, className = "" }) {
  const sizes = {
    sm: "h-10",
    md: "h-16",
    lg: "h-28",
    xl: "h-40",
  };

  const image = (
    <img
      src="/brand/basira-icon-256.png"
      alt="بصيرة"
      className={`${sizes[size]} w-auto drop-shadow-[0_0_18px_rgba(231,216,197,0.25)] ${className}`}
    />
  );

  if (!animated) return image;

  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.85, y: 10 }}
      animate={{ opacity: 1, scale: 1, y: 0 }}
      transition={{ duration: 0.9, ease: [0.16, 1, 0.3, 1] }}
      className="relative inline-block"
    >
      <motion.div
        className="absolute inset-0 rounded-full blur-2xl bg-basira-cream/20"
        animate={{ opacity: [0.15, 0.35, 0.15] }}
        transition={{ duration: 4, repeat: Infinity, ease: "easeInOut" }}
      />
      {image}
    </motion.div>
  );
}
