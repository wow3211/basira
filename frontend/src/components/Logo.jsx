import { motion } from "framer-motion";

export default function Logo({ size = "md", animated = true, className = "" }) {
  const sizes = { sm: "h-10", md: "h-16", lg: "h-28", xl: "h-36" };
  const image = <img src="/brand/basira-icon-256.png" alt="بصيرة" className={`${sizes[size]} w-auto object-contain ${className}`} />;
  if (!animated) return image;
  return (
    <motion.div initial={{opacity:0,scale:.94,y:10}} animate={{opacity:1,scale:1,y:0}} transition={{duration:.8,ease:[.16,1,.3,1]}} className="relative inline-block">
      <motion.div className="absolute inset-2 rounded-full blur-2xl bg-basira-cream/15" animate={{opacity:[.14,.3,.14],scale:[.96,1.06,.96]}} transition={{duration:5,repeat:Infinity,ease:"easeInOut"}} />
      <div className="relative">{image}</div>
    </motion.div>
  );
}
