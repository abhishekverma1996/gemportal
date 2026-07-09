import type { ReactNode } from 'react';
import React from 'react';
import { BodyText, MutedText } from '@/lib/typography';

interface StatsCardProps {
  title: string;
  value: string | number;
  icon: ReactNode;
  description?: string;
  trend?: {
    value: number;
    isPositive: boolean;
  };
  onClick?: () => void;
}

interface ColorClasses {
  bg: string;
  text: string;
  border: string;
  hover: string;
  iconText: string;
}

export function StatsCard({
  title,
  value,
  icon,
  description,
  trend,
  onClick
}: StatsCardProps) {

  // Semantic color mapping
  const getColorClasses = (): ColorClasses => {
    if (title.includes('Relevant') || title.includes('Recommended')) {
      return {
        bg: 'bg-primary',
        text: 'text-primary',
        border: 'border-primary/20',
        hover: 'hover:border-primary/30 hover:shadow-primary/10',
        iconText: 'text-primary-foreground'
      };
    } else if (title.includes('New') || title.includes('Today')) {
      return {
        bg: 'bg-success',
        text: 'text-success',
        border: 'border-success/20',
        hover: 'hover:border-success/30 hover:shadow-success/10',
        iconText: 'text-white'
      };
    } else if (title.includes('Closing') || title.includes('Soon')) {
      return {
        bg: 'bg-warning',
        text: 'text-warning',
        border: 'border-warning/20',
        hover: 'hover:border-warning/30 hover:shadow-warning/10',
        iconText: 'text-white'
      };
    } else if (title.includes('Extended')) {
      return {
        bg: 'bg-destructive',
        text: 'text-destructive',
        border: 'border-destructive/20',
        hover: 'hover:border-destructive/30 hover:shadow-destructive/10',
        iconText: 'text-white'
      };
    } else if (title.includes('Score') || title.includes('Match')) {
      return {
        bg: 'bg-accent',
        text: 'text-accent-foreground',
        border: 'border-accent/20',
        hover: 'hover:border-accent/30 hover:shadow-accent/10',
        iconText: 'text-accent-foreground'
      };
    } else if (title.includes('BOQ')) {
      return {
        bg: 'bg-warning/15',
        text: 'text-warning',
        border: 'border-warning/40',
        hover: 'hover:border-warning/70 hover:shadow-warning/15',
        iconText: 'text-warning'
      };
    }
    return {
      bg: 'bg-muted',
      text: 'text-muted-foreground',
      border: 'border-border transition-theme',
      hover: 'hover:border-border hover:shadow-muted transition-theme',
      iconText: 'text-muted-foreground'
    };
  };

  const colors = getColorClasses();

  const cardContent = (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      {/* Left content */}
      <div className="flex-1">
        {/* Value */}
        <div className="text-2xl sm:text-3xl font-bold text-foreground leading-tight transition-theme">
          {value}
        </div>

        {/* Title */}
        <BodyText className="font-semibold mt-1">
          {title}
        </BodyText>

        {/* Description */}
        {description && (
          <MutedText className="mt-2">
            {description}
          </MutedText>
        )}

        {/* Trend */}
        {trend && (
          <div
            className={`flex items-center gap-1 mt-3 text-xs font-semibold ${
              trend.isPositive ? 'text-success' : 'text-destructive'
            }`}
          >
            <span>{trend.isPositive ? '↑' : '↓'}</span>
            <span>{Math.abs(trend.value)}%</span>
            <MutedText>vs last week</MutedText>
          </div>
        )}
      </div>

      {/* Icon with colored background */}
      <div className={`${colors.bg} w-12 h-12 sm:w-14 sm:h-14 rounded-xl flex items-center justify-center shadow-sm self-start sm:self-auto`}>
        {React.isValidElement(icon) &&
          React.cloneElement(icon as any, {
            className: `h-6 w-6 ${colors.iconText}`
          })}
      </div>
    </div>
  );

  const Wrapper = onClick ? 'button' : 'div';

  return (
    <Wrapper
      onClick={onClick}
      className={`
        w-full text-left
        rounded-2xl border ${colors.border} bg-[var(--card)]
        p-4 sm:p-5 md:p-6
        transition-all duration-300
        hover:shadow-lg ${colors.hover}
        active:scale-[0.98]
        ${onClick ? 'cursor-pointer' : ''}
      `}
    >
      {cardContent}
    </Wrapper>
  );
}
