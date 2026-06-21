"use client";

import { motion, useScroll, useTransform } from "framer-motion";
import React from "react";

type Props = {
  children: React.ReactNode;
};

export function LandingParallax({ children }: Props) {
  const { scrollYProgress } = useScroll();
  const y = useTransform(scrollYProgress, [0, 1], [0, -40]);
  const rotate = useTransform(scrollYProgress, [0, 1], [0, -2]);

  return (
    <motion.div style={{ y, rotateZ: rotate }}>
      {children}
    </motion.div>
  );
}

