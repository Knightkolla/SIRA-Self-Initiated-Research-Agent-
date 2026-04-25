import type { InputHTMLAttributes } from 'react';

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
    label?: string;
}

export function Input({
    label,
    className = '',
    ...props
}: InputProps) {
    return (
        <div className="flex flex-col gap-1">
            {label && (
                <label className="text-sm text-secondary font-medium">
                    {label}
                </label>
            )}
            <input
                className={`
          w-full px-4 py-2 
          bg-canvas border border-border rounded-md
          text-ink placeholder:text-secondary
          focus:outline-none focus:border-primary
          transition-colors duration-200
          ${className}
        `}
                {...props}
            />
        </div>
    );
}
