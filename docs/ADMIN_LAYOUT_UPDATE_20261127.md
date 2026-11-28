# Admin workspace layout update

The staging admin workspace has a responsive header, quick links to workspace sections, an overview with counts from the scoped API, and distinct cards for invitations, scope creation, account management, scope mapping and access history. Account security has its own section. The mobile layout stacks the cards and keeps controls within the viewport. Account and scope operations still use the same backend endpoints and permission checks; account counts are limited to the existing first-page display, while overview counts use API totals.

Both staging and default frontend builds passed to separate output folders; lint passed with existing warnings. Headless browser checks with a separate local mock passed at 390px and 1366px, including navigation and invitation, reset, scope assignment and CSRF-header requests. These are mock interaction checks, not a production security review. The user's running sample server and database were not changed by the checks.

To update the running local preview without stopping its temporary backend, build the staging frontend into its normal output folder from a second PowerShell terminal, then refresh the browser. The default application remains unauthenticated and this staging UI is not production-ready.
