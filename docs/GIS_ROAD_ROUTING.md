# GIS road routing configuration

The route panel uses a separately hosted OSRM-compatible driving API over HTTPS. Set the Vercel frontend build variable `VITE_ROAD_ROUTER_URL` to the base URL of an authorized service, without `/route/v1`, query strings, or credentials. Rebuild and redeploy the frontend after changing it. The service must allow browser CORS requests from the frontend origin and use OpenStreetMap road data. Do not put API keys or other secrets in a `VITE_` variable: they are visible to website visitors. A service that requires secrets needs a separately secured server-side integration.

The route request is made only when a user selects two mapped assets and clicks Show route. Their coordinates are sent to the configured provider. Routes are transient and are not saved to Atlas. Travel times are estimates without live traffic. The application does not currently have an approved routing endpoint configured; the public OSRM demo service is not intended as the production default. Choose a service whose availability, data handling, usage terms and geographic coverage meet your requirements.

The GIS sidebar and map work without a routing endpoint. The panel reports that routing is unavailable until one is configured. Local previews on ports 8443 and 8444 use the selected preview launcher and namespace; see `docs/MONGODB_ATLAS_MVP.md`.
