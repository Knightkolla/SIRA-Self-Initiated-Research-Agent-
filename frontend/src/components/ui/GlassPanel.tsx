import type { ReactNode } from 'react';

interface GlassPanelProps {
    children: ReactNode;
    variant?: 'light' | 'dark';
    className?: string;
    rounded?: 'sm' | 'md' | 'lg' | 'xl';
}

export function GlassPanel({
    children,
    variant = 'light',
    className = '',
    rounded = 'lg'
}: GlassPanelProps) {
    const baseClasses = `
    ${variant === 'light' ? 'glass-light' : 'glass-dark'}
    rounded-${rounded}
  `;

    return (
        <div className={`${baseClasses} ${className}`}>
            {children}
        </div>
    );
}
