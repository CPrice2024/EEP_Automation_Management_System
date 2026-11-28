# EEP–SEMS MVP pitch

## One-minute pitch

EEP survey and engineering teams need a clear way to follow work from a
reported issue through assignment and field response. When information is
spread across tools and conversations, it can be difficult to see who is
responsible, what is pending and which records need attention.

EEP–SEMS is a proposed workspace for making that work visible. An administrator
can set up IT Support accounts and assign each account a team or region. IT
Support can then review the cases and surveyors in its scope, register a sample
surveyor, assign a sample case and record task progress. A dashboard brings
cases, assets, surveyors and task status together for review.

Today we are demonstrating an MVP with **synthetic data**. The Atlas test
preview keeps those sample accounts and changes across restarts. The purpose of
this demonstration is to get EEP feedback on the workflow and priorities before
real data or operational processes are introduced.

## Demonstration: five to seven minutes

1. **Administrator overview:** sign in as the sample administrator. Show the
   overview and explain that the counts represent the records available to the
   account.
2. **Create IT Support:** open **IT Support management**, create a sample
   account using a test email address, and show the generated temporary
   credentials. Use synthetic credentials only.
3. **Assign access:** link the account to the **Sample team** scope. Explain
   that the scope determines which linked cases and surveyors IT Support can
   see.
4. **IT Support workspace:** sign out and sign in with the sample support
   account. Show cases, surveyors, task activity and the scoped asset view.
5. **Field workflow:** register a sample surveyor, open **Surveyor dispatch**,
   and assign the **Sample open case** with a future deadline. Open **Tasks**
   and record an acknowledgment. Show the case history or response monitoring.
6. **Close:** explain that EEP feedback will determine the next operational
   workflows, data migration and integration work.

The sample open case becomes assigned during the demonstration. For a repeat
demonstration, prepare another fresh synthetic namespace beforehand; do not use
`-Initialize` on an existing namespace. The Atlas test preview persists sample
changes, unlike the disposable SQLite preview.

## Value to discuss with EEP

- A shared view of cases, surveyors and task progress.
- Clearer responsibility through named assignments and case history.
- Access limited by the teams or regions EEP chooses to assign.
- A basis for bringing engineering and GIS workflows together after review.

These are intended benefits, not measured results. No time-saving, cost-saving
or accuracy claims have been verified yet.

## What is ready and what is next

The demonstrated Atlas service, roles and workflow are for a **local synthetic
test preview**. The browser walkthrough covered account creation, scope
assignment, surveyor registration, task assignment and task progress.

Real EEP data has not been migrated into the test preview. Engineering
verification and operational ArcGIS synchronization are disabled. Some older
asset and engineering modules are not integrated into the signed-in workspace.
Security review, production hosting, backups and restore, and EEP approval are
still needed before operational use. ArcGIS remains the authoritative GIS
source; Addis reference records are unverified.

## Questions and request to EEP

Ask EEP to review the demonstrated workflow and help decide:

1. Which team or region boundaries should IT Support use?
2. Which users should be responsible for engineering verification and
   acceptance?
3. Which existing datasets and workflows should be prioritized for a controlled
   pilot, and who owns them?
4. What security, hosting, backup and approval requirements apply to that pilot?

The proposed next decision is to nominate workflow owners and agree on a
limited pilot scope. No deployment or real-data migration is implied by this
pitch.

## Presenter setup

Start from the project root with a **new** synthetic namespace:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_atlas_test_mvp.ps1 -Namespace pitchdemo -Initialize -Port 8444
```

Enter a synthetic admin password, leave the terminal running, and open
`https://127.0.0.1:8444`. The browser will show a self-signed local certificate
warning. On subsequent starts of the same namespace, omit `-Initialize`. If the
namespace already exists, choose another name; it will not be overwritten.
The preview needs Atlas connectivity and port 8444 available. Test the demo
before presenting and keep a few screenshots of synthetic data as a fallback.
