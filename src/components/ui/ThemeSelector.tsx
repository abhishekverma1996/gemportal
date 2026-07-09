import React from 'react';
import { useTheme } from '@/contexts/ThemeContext';
import { THEMES } from '@/lib/themes';
import { Moon, Sun, Palette, Text } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { 
  DropdownMenu, 
  DropdownMenuContent, 
  DropdownMenuItem, 
  DropdownMenuTrigger 
} from '@/components/ui/dropdown-menu';

const ThemeSelector: React.FC = () => {
  const { currentTheme, currentFontSize, setTheme, setFontSize } = useTheme();

  const getThemeIcon = (theme: string) => {
    switch(theme) {
      case 'light': return <Sun className="h-4 w-4" />;
      case 'dark': return <Moon className="h-4 w-4" />;
      case 'ocean': return <Palette className="h-4 w-4" />;
      case 'forest': return <Palette className="h-4 w-4" />;
      default: return <Sun className="h-4 w-4" />;
    }
  };

  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button variant="ghost" size="icon" className="relative h-8 w-8">
          {getThemeIcon(currentTheme)}
          <span className="sr-only">Toggle theme</span>
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-56">
        <div className="p-2">
          <h3 className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2">Theme</h3>
          {Object.entries(THEMES).map(([key, theme]) => (
            <DropdownMenuItem 
              key={key} 
              onClick={() => setTheme(key)}
              className="flex items-center justify-between"
            >
              <span>{theme.name}</span>
              {currentTheme === key && (
                <span className="ml-2">✓</span>
              )}
            </DropdownMenuItem>
          ))}
        </div>
        
        <div className="p-2 border-t">
          <h3 className="text-xs font-medium text-muted-foreground uppercase tracking-wider mb-2">Font Size</h3>
          {(['small', 'medium', 'large']).map((size) => (
            <DropdownMenuItem 
              key={size} 
              onClick={() => setFontSize(size)}
              className="flex items-center justify-between"
            >
              <div className="flex items-center">
                <Text className="h-4 w-4 mr-2" />
                <span className="capitalize">{size}</span>
              </div>
              {currentFontSize === size && (
                <span className="ml-2">✓</span>
              )}
            </DropdownMenuItem>
          ))}
        </div>
      </DropdownMenuContent>
    </DropdownMenu>
  );
};

export default ThemeSelector;