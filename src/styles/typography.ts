// typography.ts - Centralized typography system

export const typography = {
  h1: "text-3xl font-bold",
  h2: "text-2xl font-semibold",
  h3: "text-xl font-semibold", 
  body: "text-base",
  bodySmall: "text-sm",
  caption: "text-xs text-muted-foreground"
};

// Reusable typography components
import React from 'react';

interface TypographyProps {
  children: React.ReactNode;
  className?: string;
}
