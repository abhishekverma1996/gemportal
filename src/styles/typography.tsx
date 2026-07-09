// typography.tsx - Centralized typography system

// Define typography tokens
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

export const PageTitle: React.FC<TypographyProps> = ({ children, className = '' }) => (
  <h1 className={`${typography.h1} ${className}`}>{children}</h1>
);

export const SectionTitle: React.FC<TypographyProps> = ({ children, className = '' }) => (
  <h2 className={`${typography.h2} ${className}`}>{children}</h2>
);

export const CardTitle: React.FC<TypographyProps> = ({ children, className = '' }) => (
  <h3 className={`${typography.h3} ${className}`}>{children}</h3>
);

export const BodyText: React.FC<TypographyProps> = ({ children, className = '' }) => (
  <span className={`${typography.body} ${className}`}>{children}</span>
);

export const BodySmall: React.FC<TypographyProps> = ({ children, className = '' }) => (
  <span className={`${typography.bodySmall} ${className}`}>{children}</span>
);

export const Caption: React.FC<TypographyProps> = ({ children, className = '' }) => (
  <span className={`${typography.caption} ${className}`}>{children}</span>
);

// MutedText as an alias for Caption (maintaining backward compatibility)
export const MutedText: React.FC<TypographyProps> = ({ children, className = '' }) => (
  <span className={`${typography.caption} ${className}`}>{children}</span>
);