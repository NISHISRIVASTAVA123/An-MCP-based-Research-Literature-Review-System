# Phase 11 Design System & Reusable UI Primitives

## 1. Visual Identity & Light Theme Palette
Phase 11 introduces a crisp, Perplexity/Notion/Linear-inspired light workspace defined via semantic CSS custom properties in [tokens.css](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/styles/tokens.css) and consumed globally by [index.css](file:///d:/projects/An-MCP-based-Research-Literature-Review-System/frontend/src/index.css):

- **Brand Primary:** `#4f46e5` (`--color-primary`), hover `#4338ca`, soft fill `#eef2ff`
- **Page Background:** `#f8fafc` (`--color-background`)
- **Elevated Surface:** `#ffffff` (`--color-surface`), muted secondary surface `#f1f5f9`
- **Borders:** `#e2e8f0` (`--color-border`), strong `#cbd5e1`
- **Typography:** `Sora` headings, `Inter` UI prose, `JetBrains Mono` identifiers and numeric metrics
- **Text Hierarchy (WCAG 2.2 AA Contrast):**
  - Primary: `#0f172a` (`--color-text-primary`)
  - Secondary: `#475569` (`--color-text-secondary`)
  - Muted: `#64748b` (`--color-text-muted`)
- **Global Focus & Motion Guards:** Visible `2px solid var(--color-primary)` focus-visible rings on keyboard focus and `@media (prefers-reduced-motion: reduce)` handling in `index.css`.

## 2. Reusable UI Primitive Library (`frontend/src/components/ui/`)
| Primitive | File | Key Capabilities |
|---|---|---|
| `Button` | `Button.tsx` | `primary`, `secondary`, `ghost`, `danger`, `success` variants, `sm/md/lg`, loading spinner + `aria-busy` |
| `Badge` | `Badge.tsx` | `neutral`, `primary`, `success`, `warning`, `danger`, `info` semantic tones |
| `StatusIndicator` | `StatusIndicator.tsx` | Combines semantic color, Lucide icon, and explicit human label |
| `Card` / `CardHeader` | `Card.tsx` | Consistent elevation, spacing (`4px–48px` scale), header title/subtitle/actions |
| `Input`, `Textarea`, `Select`, `Checkbox` | `FormFields.tsx` | Auto-generated `id` + `<label htmlFor>`, hint `aria-describedby`, `role="alert"` inline errors |
| `Tabs` | `Tabs.tsx` | `role="tablist"` / `role="tab"`, `aria-selected`, keyboard `ArrowLeft`/`ArrowRight`/`Home`/`End` navigation |
| `Table` | `Table.tsx` | Responsive `.rm-table-wrap`, `<th scope="col">`, accessible caption & empty row |
| `Pagination` | `Pagination.tsx` | Accessible previous/next controls and page counters |
| `Modal`, `Drawer`, `ConfirmDialog` | `Modal.tsx` | `role="dialog"`, `aria-modal="true"`, `aria-labelledby`, Escape key & backdrop close |
| `Alert` | `Alert.tsx` | Semantic banners with `role="alert"` / `role="status"` and actions |
| `ToastProvider` / `useToast` | `Toast.tsx` | Non-blocking `aria-live="polite"` notifications |
| `Skeleton` / `SkeletonCard` | `Skeleton.tsx` | Smooth shimmer placeholders |
| `EmptyState`, `ErrorState`, `LoadingState` | `StateViews.tsx` | Consistent empty, retryable error, and loading feedback |
| `Tooltip`, `Breadcrumb`, `MetricCard` | `Tooltip.tsx`, `Breadcrumb.tsx`, `MetricCard.tsx` | Hover/focus tooltips, semantic nav breadcrumbs, KPI cards |
| `EvidenceLevelBadge`, `ExecutionSourceBadge`, `WorkflowStatusBadge`, `GapClassificationBadge` | `ProvenanceBadges.tsx` | Truthful scientific provenance and Phase 7 6-class gap indicators |
