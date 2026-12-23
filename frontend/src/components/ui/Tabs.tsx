import React from 'react';

export interface TabItem {
  id: string;
  label: React.ReactNode;
  badge?: React.ReactNode;
  disabled?: boolean;
}

export interface TabsProps {
  items: TabItem[];
  activeId: string;
  onChange: (id: string) => void;
  ariaLabel?: string;
}

export const Tabs: React.FC<TabsProps> = ({ items, activeId, onChange, ariaLabel = 'Sections' }) => {
  const enabledItems = items.filter((item) => !item.disabled);

  const handleKeyDown = (e: React.KeyboardEvent, idx: number) => {
    const enabledIdx = enabledItems.findIndex((item) => item.id === items[idx].id);
    if (enabledIdx < 0) return;

    if (e.key === 'ArrowRight') {
      e.preventDefault();
      const next = enabledItems[(enabledIdx + 1) % enabledItems.length];
      onChange(next.id);
    } else if (e.key === 'ArrowLeft') {
      e.preventDefault();
      const prev = enabledItems[(enabledIdx - 1 + enabledItems.length) % enabledItems.length];
      onChange(prev.id);
    } else if (e.key === 'Home') {
      e.preventDefault();
      if (enabledItems[0]) onChange(enabledItems[0].id);
    } else if (e.key === 'End') {
      e.preventDefault();
      if (enabledItems.length > 0) onChange(enabledItems[enabledItems.length - 1].id);
    }
  };

  return (
    <div className="rm-tablist" role="tablist" aria-label={ariaLabel}>
      {items.map((item, idx) => {
        const isSelected = item.id === activeId;
        return (
          <button
            key={item.id}
            type="button"
            role="tab"
            id={`tab-${item.id}`}
            aria-selected={isSelected}
            aria-controls={`tabpanel-${item.id}`}
            tabIndex={isSelected ? 0 : -1}
            disabled={item.disabled}
            onClick={() => onChange(item.id)}
            onKeyDown={(e) => handleKeyDown(e, idx)}
            className="rm-tab"
          >
            <span>{item.label}</span>
            {item.badge}
          </button>
        );
      })}
    </div>
  );
};
