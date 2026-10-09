# Frontend

React + TypeScript + Vite + Tailwind. Design direction: an "inspection
console" — precise and paper-and-ink, not a marketing SaaS dashboard. See
`src/index.css` for the token system; risk (LOW/MEDIUM/HIGH) is the only
saturated color axis, on purpose, so it never competes for attention.

## Status

- [x] Scaffold, design tokens, API client, TanStack Query hooks
- [x] Shared components: RiskBadge, FileTable, DirectoryHeatmap, ShapFactorBars, Layout
- [x] Home — demo/GitHub/upload entry points
- [x] Analysis — progress polling
- [x] Dashboard — summary cards, heatmap, sortable file table
- [x] File Detail — metrics, SHAP factors, source snippet
- [x] Model Performance — model comparison, confusion matrix, warnings surfaced prominently when Phase 7 flagged the training run as unreliable, global feature importance

## Running

```bash
npm install
npm run dev
```

Needs the backend running on :8000 (vite.config.ts proxies `/api` there).

## Verification note

No network access in the environment this was built in, so `npm install`
couldn't run — nothing here has actually executed in a browser. What
*was* verified: every .ts/.tsx file was type-checked with a standalone
`tsc` against real strict-mode rules, filtering out only the "cannot find
module" noise from the missing npm packages. That caught eight real
issues before they shipped — an implicit-any in a polling callback,
three implicit-any event handlers, three more implicit-any `.map()`
callbacks on the Model Performance page, and a missing `vite-env.d.ts` —
all fixed. One remaining reported error (`DirectoryHeatmap.tsx`'s `key`
prop) is a known false positive: TypeScript's special handling of
React's `key` prop lives in `@types/react`'s JSX declarations, which
aren't installed here, not a real bug.
