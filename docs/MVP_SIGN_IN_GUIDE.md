# MVP administrator and IT Support sign-in

This guide is for the local sample preview. Its accounts, scope assignments and task changes are discarded when the preview stops. Do not use real EEP passwords or records in it.

## Administrator

1. From the project root, run `powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_local_mvp.ps1`.
2. Create a temporary password of at least 12 characters when prompted. Sign in at the address printed by the launcher using username `admin` and that password.
3. Open **Administration** to invite IT Support and define team or region scopes. Open **Account Security** to change your password or create a single-use administrator recovery code. A password change signs out sessions.

## Create and scope an IT Support account

1. Under **Create IT Support account**, enter the person's email address. The preview creates an account and generates a temporary password. Copy the displayed username and password and deliver them through an approved secure channel; the password is not shown again after closing the message.
2. The person signs in with that email and temporary password, then changes their password under **Account security**. The preview requests this change but does not enforce it automatically. If account activation fails, the administrator can use the displayed invitation code or reinvite the account.
3. In **IT Support management**, create a team or region. Under **Assign a scope**, choose the scope, select **IT Support account**, and choose the active account by name. Select **Assign scope**. Then select **Case** and **Surveyor** in turn and choose each record, assigning both to the same scope. The lists show up to 100 records; use the record ID field for others. Until links are assigned, the support user will not see those records. A task requires access to both its case and its surveyor.
4. IT Support can use **Account Security** to change their password. For a forgotten password, the administrator selects the active account under **Manage IT Support**, chooses **Reset**, and securely delivers the single-use reset code. The user selects **Reset password** on the sign-in page.

The administrator can also deactivate an account or reinvite an inactive one. No password or code should be posted in chat or shared in screenshots.

## Scope of P1

Local accounts and their controls are a staging prototype. The default operational application is not fully authenticated, and the preview is not permission to use real data. For operational use, EEP must confirm whether local accounts or its organizational identity provider is the approved approach; complete application-wide authentication, authorization and independent security review; and approve recovery, HTTPS and deployment arrangements. The older phase plan names OIDC, whereas the local-account proposal documents a different MVP direction; the preview does not settle EEP's operational identity decision.
