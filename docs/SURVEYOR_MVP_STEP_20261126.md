# Surveyor management: first MVP step

The local MVP preview shows the selected surveyor's recorded name, team, active status and existing tasks. The task list uses the existing dispatch table, is paginated and can be filtered by surveyor. For IT Support, each task remains visible only when the same granted team or region scope covers both the surveyor and the case. Administrator visibility remains unchanged. Team text is displayed as recorded and does not grant access.

The first 100 accessible surveyors are available in the selector. More complete profile fields, search, editing, activation and task assignment are not implemented in this secured preview; operational writes remain held. Existing data and relationships are unchanged. This is a staging MVP, not production readiness; Stage 2 operational security work is still outstanding.

Verification: scoped task tests and local MVP preview tests passed with synthetic databases. Both staging and default frontend builds passed; lint passed with warnings. A browser-level test has not yet been performed.
