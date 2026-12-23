import React, { useId } from 'react';

interface FieldChromeProps {
  id: string;
  label?: React.ReactNode;
  hint?: React.ReactNode;
  error?: string | null;
  required?: boolean;
  children: React.ReactNode;
}

const FieldChrome: React.FC<FieldChromeProps> = ({ id, label, hint, error, required, children }) => (
  <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
    {label && (
      <label
        htmlFor={id}
        style={{
          fontSize: 'var(--text-sm)',
          fontWeight: 600,
          color: 'var(--color-text-primary)',
          display: 'inline-flex',
          alignItems: 'center',
          gap: 4,
        }}
      >
        {label}
        {required && (
          <span aria-hidden="true" style={{ color: 'var(--color-danger)' }}>
            *
          </span>
        )}
      </label>
    )}
    {children}
    {hint && !error && (
      <p id={`${id}-hint`} style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)' }}>
        {hint}
      </p>
    )}
    {error && (
      <p
        id={`${id}-error`}
        role="alert"
        style={{ fontSize: 'var(--text-xs)', color: 'var(--color-danger)', fontWeight: 500 }}
      >
        {error}
      </p>
    )}
  </div>
);

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  label?: React.ReactNode;
  hint?: React.ReactNode;
  error?: string | null;
}

export const Input: React.FC<InputProps> = ({ label, hint, error, required, id, className = '', ...rest }) => {
  const autoId = useId();
  const fieldId = id || autoId;
  const describedBy = error ? `${fieldId}-error` : hint ? `${fieldId}-hint` : undefined;
  return (
    <FieldChrome id={fieldId} label={label} hint={hint} error={error} required={required}>
      <input
        id={fieldId}
        required={required}
        aria-invalid={Boolean(error) || undefined}
        aria-describedby={describedBy}
        className={`rm-input ${error ? 'has-error' : ''} ${className}`.trim()}
        {...rest}
      />
    </FieldChrome>
  );
};

export interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  label?: React.ReactNode;
  hint?: React.ReactNode;
  error?: string | null;
}

export const Textarea: React.FC<TextareaProps> = ({
  label,
  hint,
  error,
  required,
  id,
  className = '',
  ...rest
}) => {
  const autoId = useId();
  const fieldId = id || autoId;
  const describedBy = error ? `${fieldId}-error` : hint ? `${fieldId}-hint` : undefined;
  return (
    <FieldChrome id={fieldId} label={label} hint={hint} error={error} required={required}>
      <textarea
        id={fieldId}
        required={required}
        aria-invalid={Boolean(error) || undefined}
        aria-describedby={describedBy}
        className={`rm-input ${error ? 'has-error' : ''} ${className}`.trim()}
        {...rest}
      />
    </FieldChrome>
  );
};

export interface SelectOption {
  value: string;
  label: string;
  disabled?: boolean;
}

export interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  label?: React.ReactNode;
  hint?: React.ReactNode;
  error?: string | null;
  options?: SelectOption[];
}

export const Select: React.FC<SelectProps> = ({
  label,
  hint,
  error,
  required,
  id,
  options,
  className = '',
  children,
  ...rest
}) => {
  const autoId = useId();
  const fieldId = id || autoId;
  const describedBy = error ? `${fieldId}-error` : hint ? `${fieldId}-hint` : undefined;
  return (
    <FieldChrome id={fieldId} label={label} hint={hint} error={error} required={required}>
      <select
        id={fieldId}
        required={required}
        aria-invalid={Boolean(error) || undefined}
        aria-describedby={describedBy}
        className={`rm-input ${error ? 'has-error' : ''} ${className}`.trim()}
        {...rest}
      >
        {options
          ? options.map((opt) => (
              <option key={opt.value} value={opt.value} disabled={opt.disabled}>
                {opt.label}
              </option>
            ))
          : children}
      </select>
    </FieldChrome>
  );
};

export interface CheckboxProps extends Omit<React.InputHTMLAttributes<HTMLInputElement>, 'type'> {
  label: React.ReactNode;
  description?: React.ReactNode;
}

export const Checkbox: React.FC<CheckboxProps> = ({ label, description, id, ...rest }) => {
  const autoId = useId();
  const fieldId = id || autoId;
  return (
    <label
      htmlFor={fieldId}
      style={{
        display: 'flex',
        alignItems: 'flex-start',
        gap: 8,
        cursor: rest.disabled ? 'not-allowed' : 'pointer',
        fontSize: 'var(--text-sm)',
        color: 'var(--color-text-primary)',
      }}
    >
      <input
        id={fieldId}
        type="checkbox"
        style={{ marginTop: 3, accentColor: 'var(--color-primary)', width: 15, height: 15 }}
        {...rest}
      />
      <span>
        <span style={{ fontWeight: 500 }}>{label}</span>
        {description && (
          <span style={{ display: 'block', fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)' }}>
            {description}
          </span>
        )}
      </span>
    </label>
  );
};
