EEP-SEMS MVP FRONTEND INSTALL

1. Keep the FastAPI backend running at http://127.0.0.1:8000
2. Stop Vite with Ctrl+C in its terminal (not the backend terminal)
3. In a NEW PowerShell terminal:
   cd "$env:USERPROFILE\Desktop\EEP-SEMS-Automation\frontend"
   npm install leaflet react-leaflet lucide-react
   npm install -D @types/leaflet @vitejs/plugin-react
4. Extract this zip into that frontend folder (overwrite src/App.tsx, src/App.css, src/index.css and vite.config.ts).
   PowerShell command if ZIP is in Downloads:
   Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\EEP_SEMS_Dashboard_Frontend.zip" -DestinationPath "$env:USERPROFILE\Desktop\EEP-SEMS-Automation\frontend" -Force
5. npm run dev
6. Open http://localhost:5173

This prototype uses current endpoints from backend/main.py and automatically refreshes every 15 seconds.
It does not include reviewer approvals, authentication, or ArcGIS write-back.
