# Schoolix PWA

The App Router manifest is served at `/manifest.webmanifest`. The service worker is served at `/sw.js` with scope `/`. Vercel provides the HTTPS origin required for installation; localhost is allowed for development testing. The client registers the worker only in production builds.

The worker caches the offline page, branded icons, and fingerprinted `/_next/static/` assets. It does not cache school pages, FastAPI responses, authentication endpoints, student records, attendance, results, or fee data. Navigations always use the network and display `/offline.html` only when the request fails. School actions have no offline queue.

The worker cache name includes the deployment's `VERCEL_GIT_COMMIT_SHA`, an optional `SCHOOLIX_BUILD_ID`, or a build-time timestamp. Older Schoolix caches are removed when the new worker activates. A waiting update appears in a user-controlled banner; users should save open forms before selecting **Update App**.

To verify a deployment, open `/manifest.webmanifest`, `/sw.js`, `/offline.html`, and `/pwa/icon-maskable-512.png` on the production origin. Check the browser's Application panel for manifest and worker scope, then test install and offline behavior in a disposable account. Confirm Android and iOS home-screen appearance on real devices before claiming device compatibility.
