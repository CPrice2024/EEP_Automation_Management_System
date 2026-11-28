# Start the local sample MVP

In VS Code, open a PowerShell terminal at the project root and run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_local_mvp.ps1
```

The script builds the staging frontend and starts the backend on this computer. It asks you to create and confirm a temporary administrator password of at least 12 characters. The password will not appear as you type. Use username `admin` and open **https://127.0.0.1:8443** in your browser. Keep the terminal open.

The script creates a self-signed local test certificate, so your browser will display a certificate warning. Proceed only for the exact local address above and only when you started this preview yourself; follow EEP's security policy. Never enter a real EEP password into this sample.

This is a disposable sample: accounts, scope assignments and sample tasks disappear when the server stops. It does not open or change the existing operational SQLite or ArcGIS data. Press Ctrl+C in the terminal to stop it.

If port 8443 is already in use, choose another port:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start_local_mvp.ps1 -Port 8444
```

Then open **https://127.0.0.1:8444**. If startup fails, copy the terminal error without passwords or tokens. The script requires the existing `backend/.venv`, frontend dependencies and OpenSSL (included with Git for Windows).

If you separately run `npm.cmd run dev` in `frontend`, it redirects to port 8443 by default. When the preview uses a different port, start the development server with the matching port (restart it after changing the value):

```powershell
$env:VITE_EEP_PREVIEW_PORT = '8444'
npm.cmd run dev
```

This selects an address only; start either preview launcher separately. The launcher prints the address to open and must remain running. The normal preview launcher builds and serves the frontend itself, so a separate development server is not required.

The original default application and the local sample are different modes. The original application remains unauthenticated and is not approved for production use.
