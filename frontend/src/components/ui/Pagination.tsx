import React from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';
import { Button } from './Button';

export interface PaginationProps {
  page: number;
  totalPages: number;
  totalItems?: number;
  onPageChange: (nextPage: number) => void;
}

export const Pagination: React.FC<PaginationProps> = ({
  page,
  totalPages,
  totalItems,
  onPageChange,
}) => {
  if (totalPages <= 1 && !totalItems) return null;
  return (
    <nav
      aria-label="Pagination"
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: 'var(--space-3)',
        flexWrap: 'wrap',
        paddingTop: 'var(--space-3)',
      }}
    >
      <span style={{ fontSize: 'var(--text-xs)', color: 'var(--color-text-muted)' }}>
        Page <strong>{page}</strong> of <strong>{Math.max(1, totalPages)}</strong>
        {typeof totalItems === 'number' ? ` (${totalItems} total)` : ''}
      </span>
      <div style={{ display: 'flex', alignItems: 'center', gap: 'var(--space-2)' }}>
        <Button
          size="sm"
          variant="secondary"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          leftIcon={<ChevronLeft size={14} />}
          aria-label="Previous page"
        >
          Previous
        </Button>
        <Button
          size="sm"
          variant="secondary"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          rightIcon={<ChevronRight size={14} />}
          aria-label="Next page"
        >
          Next
        </Button>
      </div>
    </nav>
  );
};
