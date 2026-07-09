import React from 'react';

interface TypographyProps {
  children: React.ReactNode;
  className?: string;
}

// Define comprehensive typography system
const typography = {
  // Display Headings
  display1: "text-5xl font-bold tracking-tight text-foreground",
  display2: "text-4xl font-bold tracking-tight text-foreground",
  
  // Headings
  h1: "text-3xl font-bold tracking-tight text-foreground",
  h2: "text-2xl font-semibold tracking-tight text-foreground", 
  h3: "text-xl font-semibold tracking-tight text-foreground",
  h4: "text-lg font-semibold tracking-tight text-foreground",
  
  // Body Text
  bodyLarge: "text-base leading-relaxed text-foreground",
  body: "text-sm leading-relaxed text-foreground",
  bodySmall: "text-xs leading-relaxed text-foreground",
  
  // Labels & Captions
  label: "text-sm font-medium text-foreground",
  caption: "text-xs text-muted-foreground",
  overline: "text-xs font-semibold uppercase tracking-wider text-foreground",
  
  // Specialized
  code: "font-mono text-sm text-foreground",
  button: "text-sm font-medium text-foreground"
};

// Utility function to get typography classes
export const getTypographyClass = (variant: keyof typeof typography): string => {
  return typography[variant] || typography.body;
};

// Type definitions for consistent usage
export type TypographyVariant = keyof typeof typography;

// Display Headings
export const Display1: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <h1 className={`${typography.display1} ${className}`}>
      {children}
    </h1>
  );
};

export const Display2: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <h2 className={`${typography.display2} ${className}`}>
      {children}
    </h2>
  );
};

// Page Title Component (h1 equivalent)
export const PageTitle: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <h1 className={`${typography.h1} ${className}`}>
      {children}
    </h1>
  );
};

// Section Title Component (h2 equivalent)
export const SectionTitle: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <h2 className={`${typography.h2} ${className}`}>
      {children}
    </h2>
  );
};

// Card Title Component (h3 equivalent)
export const CardTitle: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <h3 className={`${typography.h3} ${className}`}>
      {children}
    </h3>
  );
};

// Subtitle Component (h4 equivalent)
export const Subtitle: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <h4 className={`${typography.h4} ${className}`}>
      {children}
    </h4>
  );
};

// Body Text Components
export const BodyLarge: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <p className={`${typography.bodyLarge} ${className}`}>
      {children}
    </p>
  );
};

export const BodyText: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <p className={`${typography.body} ${className}`}>
      {children}
    </p>
  );
};

export const BodySmall: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <p className={`${typography.bodySmall} ${className}`}>
      {children}
    </p>
  );
};

// Label and Caption Components
export const Label: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <span className={`${typography.label} ${className}`}>
      {children}
    </span>
  );
};

export const Caption: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <span className={`${typography.caption} ${className}`}>
      {children}
    </span>
  );
};

export const Overline: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <span className={`${typography.overline} ${className}`}>
      {children}
    </span>
  );
};

// Specialized Components
export const Code: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <code className={`${typography.code} ${className}`}>
      {children}
    </code>
  );
};

export const ButtonText: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <span className={`${typography.button} ${className}`}>
      {children}
    </span>
  );
};

// MutedText as an alias for Caption (maintaining backward compatibility)
export const MutedText: React.FC<TypographyProps> = ({ children, className = '' }) => {
  return (
    <span className={`${typography.caption} ${className}`}>
      {children}
    </span>
  );
};

// Export the typography tokens for potential direct use
export { typography };