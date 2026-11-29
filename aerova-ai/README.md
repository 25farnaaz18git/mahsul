# maḥṣūl

A multilingual React and TypeScript frontend for hydroponic and aeroponic farms. The public field journal contains eight educational chapters. The farm workspace uses Firebase Authentication and the Flask API.

## Local preview

Run `npm ci` and `npm run build`, then `npm run preview -- --port 4179`. Open http://localhost:4179/. For development run `npm run dev`. Vite proxies /api/v1, /health and /ready to the local Flask service on port 8000. The supplied Firebase public web identifiers are in src/services/firebase-web.ts. Email/password and Google sign-in require enabled providers and an authorized browser hostname.

## Verification and scope

The field journal, authentication routes, language persistence and RTL were exercised in a browser. Isolated component checks covered the dashboard, interactive zones, hover and mobile navigation, tour controls, ROI calculations, chart and module routes, microphone capture, editable transcription results and playback. Those checks used test data outside the production frontend.

The real local Flask service returned health and readiness success, six regional records, eight dataset records, 32 crop profiles and one model registry entry. Protected profile and voice requests without a token returned HTTP 401. End-to-end authenticated operations and provider output require a real signed-in session. The public Firebase configuration check timed out from the verification machine.

See docs/API_CONTRACT.md for integration boundaries. To restore the preceding version, extract the separate mahsul-before-integration-2026-11-28.zip into a fresh folder; run the commands above there.
