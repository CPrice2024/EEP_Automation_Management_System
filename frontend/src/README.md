# Frontend structure

`main.tsx` selects the authenticated staging interface (`Stage2Access.tsx`)
or the older demonstration interface (`App.tsx`). Local development normally
redirects to the HTTPS staging preview.

`components/Layout` holds the authenticated workspace layout. `pages`
groups feature entry points for assets, cases, engineering, surveyors, tasks,
field operations, reporting, administration, account security and dashboard.
The `index.ts` files expose existing implementations without changing their
access boundaries. Staging page implementations still live in `staging`, and
older implementations and their styles still live at the root of `src`.
Keep those original files as the single source of truth until they can be
relocated without breaking existing integrations.

`services` provides shared staging requests, and `types` contains shared
workspace types. The feature groupings do not activate unavailable modules
or change role permissions.
