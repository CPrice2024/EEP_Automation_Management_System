# MVP review: administrator and IT Support

Use the local sample preview and temporary passwords only. Changes disappear when the preview stops. Start and provision the two accounts using [MVP sign-in guide](MVP_SIGN_IN_GUIDE.md). Rebuild and restart the preview to see the latest frontend changes.

## Review 1: Administrator

1. Sign in as `admin`; check Overview, Tasks, Assignment, Administration and Account security.
2. Create a sample IT Support account using an email address and the generated temporary password. Create a team scope and link the active account, sample case and sample surveyor to that scope. The case and surveyor IDs are visible on Overview.
3. Check that the account can be reset or deactivated. Do not post invitation or reset codes in screenshots or messages.

## Review 2: IT Support

1. Sign out and sign in as the sample IT Support user. Administration should not be visible.
2. Confirm that the linked case and surveyor appear in Overview and their shared task appears in Tasks. A user without a scope may see an access error until the administrator assigns one.
3. Confirm Account security is available. If the sample Assignment page is enabled, try assigning only an accessible sample case and surveyor.
4. Ask the administrator to remove the scope link and check that access is removed on refresh. Reassign it to continue reviewing.

The sidebar is a user interface convenience; backend role and scope checks are the security boundary. This review does not approve real data, operational writes, engineering acceptance, or production deployment.
