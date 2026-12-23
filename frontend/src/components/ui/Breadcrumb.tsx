import React from 'react';
import { ChevronRight } from 'lucide-react';

export interface BreadcrumbItem {
  label: string;
  onClick?: () => void;
  href?: string;
}

export const Breadcrumb: React.FC<{ items: BreadcrumbItem[] }> = ({ items }) => {
  if (items.length === 0) return null;
  return (
    <nav aria-label="Breadcrumb">
      <ol
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '0.35rem',
          listStyle: 'none',
          flexWrap: 'wrap',
          fontSize: 'var(--text-xs)',
          color: 'var(--color-text-muted)',
        }}
      >
        {items.map((item, idx) => {
          const isLast = idx === items.length - 1;
          return (
            <li key={`${item.label}-${idx}`} style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem' }}>
              {idx > 0 && <ChevronRight size={13} aria-hidden="true" />}
              {isLast ? (
                <span aria-current="page" style={{ color: 'var(--color-text-primary)', fontWeight: 600 }}>
                  {item.label}
                </span>
              ) : item.onClick ? (
                <button
                  type="button"
                  onClick={item.onClick}
                  style={{
                    background: 'transparent',
                    border: 'none',
                    color: 'var(--color-text-secondary)',
                    fontSize: 'var(--text-xs)',
                    padding: 0,
                  }}
                >
                  {item.label}
                </button>
              ) : item.href ? (
                <a href={item.href} style={{ color: 'var(--color-text-secondary)', textDecoration: 'none' }}>
                  {item.label}
                </a>
              ) : (
                <span>{item.label}</span>
              )}
            </li>
          );
        })}
      </ol>
    </nav>
  );
};
