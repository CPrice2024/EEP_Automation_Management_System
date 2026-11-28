# UI and reliability repair — 27 November 2026

The staging surveyor list now displays readable labeled cards on narrow screens, while remaining a table on desktop. Task filters use a balanced desktop grid and the overdue checkbox keeps its intended size. Buttons wrap where needed. Case history refreshes after a sample assignment or task update.

The original demo review page now clears stale history and treats an unavailable source check as unknown. It enables correction only after a successful LOCAL provenance response, and ignores responses from previously selected records. The existing backend independently blocks correction of Survey123-owned records. The review page now displays request notices in the review workspace. The demo surveyor and task registries clear stale data on failed refresh, and the unverified reference navigation labels were corrected.

Both frontend builds and lint passed; lint reports existing React warnings. In a headless browser using an isolated local HTTPS mock and synthetic records, the staging workspace was inspected at 390px and 1366px; there was no horizontal page overflow. The browser also verified that out-of-order source/history responses do not replace the currently selected record and that a failed source check leaves correction disabled. These checks do not cover every screen or replace full end-to-end and accessibility testing.

The default application remains unauthenticated; staging is not production ready. No operational SQLite data, schema or ArcGIS data was modified, and no deployment was performed.
