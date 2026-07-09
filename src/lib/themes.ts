// themes.ts - Professional Theme configuration file

export interface ThemeConfig {
  name: string;
  colors: {
    // Core colors
    background: string;
    foreground: string;
    
    // Card colors
    card: string;
    cardForeground: string;
    
    // Primary colors
    primary: string;
    primaryForeground: string;
    
    // Secondary colors
    secondary: string;
    secondaryForeground: string;
    
    // Muted colors
    muted: string;
    mutedForeground: string;
    
    // Accent colors
    accent: string;
    accentForeground: string;
    
    // Border and input
    border: string;
    input: string;
    ring: string;
    
    // Status colors
    success: string;
    warning: string;
    destructive: string;
    
    // Chart colors
    chart1: string;
    chart2: string;
    chart3: string;
    chart4: string;
    chart5: string;
  };
}

export const THEMES: Record<string, ThemeConfig> = {
  light: {
    name: 'Light',
    colors: {
      background: '#f8fafc',
      foreground: '#0f172a',
      card: '#ffffff',
      cardForeground: '#0f172a',
      primary: '#2563eb',
      primaryForeground: '#ffffff',
      secondary: '#f1f5f9',
      secondaryForeground: '#0f172a',
      muted: '#e2e8f0',
      mutedForeground: '#64748b',
      accent: '#f8fafc',
      accentForeground: '#0f172a',
      border: '#e2e8f0',
      input: '#e2e8f0',
      ring: '#2563eb',
      success: '#10b981',
      warning: '#f59e0b',
      destructive: '#ef4444',
      chart1: '#2563eb',
      chart2: '#10b981',
      chart3: '#f59e0b',
      chart4: '#8b5cf6',
      chart5: '#ef4444'
    }
  },
  dark: {
    name: 'Dark',
    colors: {
      background: '#0f172a',
      foreground: '#ffffff',
      card: '#1e293b',
      cardForeground: '#ffffff',
      primary: '#3b82f6',
      primaryForeground: '#ffffff',
      secondary: '#334155',
      secondaryForeground: '#ffffff',
      muted: '#334155',
      mutedForeground: '#cbd5e1',
      accent: '#1e293b',
      accentForeground: '#ffffff',
      border: '#334155',
      input: '#334155',
      ring: '#3b82f6',
      success: '#10b981',
      warning: '#f59e0b',
      destructive: '#ef4444',
      chart1: '#3b82f6',
      chart2: '#10b981',
      chart3: '#f59e0b',
      chart4: '#8b5cf6',
      chart5: '#ef4444'
    }
  },
  ocean: {
    name: 'Ocean',
    colors: {
      background: '#e0f2fe',
      foreground: '#0c4a6e',
      card: '#ffffff',
      cardForeground: '#0c4a6e',
      primary: '#0284c7',
      primaryForeground: '#ffffff',
      secondary: '#bae6fd',
      secondaryForeground: '#0c4a6e',
      muted: '#bae6fd',
      mutedForeground: '#0891b2',
      accent: '#f0f9ff',
      accentForeground: '#0c4a6e',
      border: '#bae6fd',
      input: '#bae6fd',
      ring: '#0284c7',
      success: '#10b981',
      warning: '#f59e0b',
      destructive: '#ef4444',
      chart1: '#0284c7',
      chart2: '#06b6d4',
      chart3: '#0ea5e9',
      chart4: '#38bdf8',
      chart5: '#7dd3fc'
    }
  },
  forest: {
    name: 'Forest',
    colors: {
      background: '#ecfdf5',
      foreground: '#064e3b',
      card: '#ffffff',
      cardForeground: '#064e3b',
      primary: '#059669',
      primaryForeground: '#ffffff',
      secondary: '#a7f3d0',
      secondaryForeground: '#064e3b',
      muted: '#a7f3d0',
      mutedForeground: '#047857',
      accent: '#f0fdf4',
      accentForeground: '#064e3b',
      border: '#a7f3d0',
      input: '#a7f3d0',
      ring: '#059669',
      success: '#10b981',
      warning: '#f59e0b',
      destructive: '#ef4444',
      chart1: '#059669',
      chart2: '#10b981',
      chart3: '#34d399',
      chart4: '#6ee7b7',
      chart5: '#a7f3d0'
    }
  }
};

export const FONT_SIZES = {
  small: '14px',
  medium: '16px',
  large: '18px'
};

export const DEFAULT_THEME = 'light';
export const DEFAULT_FONT_SIZE = 'medium';

// Function to apply theme to document
export const applyTheme = (themeName: string) => {
  const theme = THEMES[themeName];
  if (!theme) return;
  
  const root = document.documentElement;
  
  // Set the data-theme attribute to trigger CSS variable changes
  root.setAttribute('data-theme', themeName);
  
  // Apply CSS variables
  Object.entries(theme.colors).forEach(([key, value]) => {
    root.style.setProperty(`--${key}`, value);
  });
};

// Function to apply font size to document
export const applyFontSize = (size: string) => {
  const fontSize = FONT_SIZES[size as keyof typeof FONT_SIZES];
  if (!fontSize) return;

  const root = document.documentElement;
  root.style.fontSize = fontSize;
};

// Function to get current theme
export const getCurrentTheme = (): ThemeConfig => {
  const themeName = document.documentElement.getAttribute('data-theme') || DEFAULT_THEME;
  return THEMES[themeName] || THEMES[DEFAULT_THEME];
};

// Function to get theme colors
export const getThemeColors = (themeName: string) => {
  return THEMES[themeName]?.colors || THEMES[DEFAULT_THEME].colors;
};