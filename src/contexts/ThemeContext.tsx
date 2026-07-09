import React, { createContext, useContext, useEffect, useState } from 'react';
import { 
  THEMES, 
  DEFAULT_THEME, 
  DEFAULT_FONT_SIZE, 
  FONT_SIZES, 
  applyTheme, 
  applyFontSize 
} from '@/lib/themes';

interface ThemeContextType {
  currentTheme: string;
  currentFontSize: string;
  setTheme: (theme: string) => void;
  setFontSize: (size: string) => void;
}

const ThemeContext = createContext<ThemeContextType | undefined>(undefined);

export const useTheme = () => {
  const context = useContext(ThemeContext);
  if (!context) {
    throw new Error('useTheme must be used within a ThemeProvider');
  }
  return context;
};

export const ThemeProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [currentTheme, setCurrentTheme] = useState<string>(() => {
    return localStorage.getItem('theme') || DEFAULT_THEME;
  });
  
  const [currentFontSize, setCurrentFontSize] = useState<string>(() => {
    return localStorage.getItem('fontSize') || DEFAULT_FONT_SIZE;
  });

  // Apply theme when it changes
  useEffect(() => {
    // Apply theme by setting data-theme attribute on document element
    document.documentElement.setAttribute('data-theme', currentTheme);
    localStorage.setItem('theme', currentTheme);
  }, [currentTheme]);

  // Apply font size when it changes
  useEffect(() => {
    applyFontSize(currentFontSize);
    localStorage.setItem('fontSize', currentFontSize);
  }, [currentFontSize]);

  // Apply initial theme on mount
  useEffect(() => {
    // Apply theme by setting data-theme attribute on document element
    document.documentElement.setAttribute('data-theme', currentTheme);
    applyFontSize(currentFontSize);
  }, []);

  const setTheme = (theme: string) => {
    if (THEMES[theme]) {
      setCurrentTheme(theme);
      localStorage.setItem('theme', theme);
      
      // Apply theme by setting data-theme attribute on document element
      document.documentElement.setAttribute('data-theme', theme);
    }
  };

  const setFontSize = (size: string) => {
    if (FONT_SIZES[size as keyof typeof FONT_SIZES]) {
      setCurrentFontSize(size);
    }
  };

  return (
    <ThemeContext.Provider value={{
      currentTheme,
      currentFontSize,
      setTheme,
      setFontSize
    }}>
      {children}
    </ThemeContext.Provider>
  );
};