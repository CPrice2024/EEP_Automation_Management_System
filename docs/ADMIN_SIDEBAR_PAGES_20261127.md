# Staging sidebar and pages

The staging workspace uses page-level hash navigation for Overview, Tasks, Assignment, Administration and Account Security. Assignment appears only when the disposable sample assignment feature is available. Administration appears only for ADMIN sessions; server-side authorization remains responsible for protecting its APIs. Each page has its own link, and browser back, forward and refresh retain the selected page. Forms remain mounted during page changes so unsent input is not discarded. The task register refreshes after sample changes without resetting its filters.

The sidebar is vertical on desktop and displays a compact page menu on narrow screens. Tests used a separate mock service and synthetic records. Browser checks passed at 1366px and 390px for page visibility, direct links, back/forward, refresh and retained form state, as well as the IT Support fallback when an admin page is requested. Mock tests also verified the invitation, reset and scope-assignment requests and CSRF header. Staging and default builds passed; lint passed with warnings.

The currently running sample preview was not stopped or rebuilt. Apply the frontend build from a second terminal and refresh to see the change. This is not a production security review; operational permissions and data remain unchanged.
