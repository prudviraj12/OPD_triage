# OPD Triage UI redesign

## Delivered

- The public overview lives at `/`. The nurse dashboard lives at `/workspace`. Existing intake, visit, queue, alert, history, analytics and evaluation links remain available.
- The public page includes a procedural cardiac point cloud, a queue comparison, the six-step workflow, three fictional language examples, canonical triage levels, safety information and six screenshots captured from the seeded workspace.
- The illustration uses one WebGL draw call per frame. It responds to the pointer, pauses offscreen and in background tabs, caps pixel density and uses a static WebP for reduced motion or unavailable graphics. Public code and assets load separately from the workspace.
- Updated the shared clinical navigation, login, dashboard metrics, queue table, form surfaces, emergency banners, history timeline, charts and decision panels. Queue rows include arrival time. Assessment details show raw model scores when the API supplies them.
- The sign-in gate restores protected deep links. Direct sign-in opens the dashboard. The public overview is available to both signed-in and signed-out visitors.

## UI audit

| Finding | Change |
| --- | --- |
| A database badge and demo-environment label occupied staff navigation. | Removed both. Diagnostic information remains available from the existing endpoints. |
| The dashboard showed a live indicator independently of request success. | Used the response timestamp and existing error state. |
| Demo credentials were repeated beside the demo login action. | Retained one-click demo access and removed the displayed credentials. |
| On small screens the demo case list preceded the intake form. | Made the list collapsible and initially closed on tablet and mobile. |
| Several headings and descriptions repeated navigation labels. | Shortened page copy and moved the prototype notice to the workspace footer. |
| A screen-reader label extended the queue and history pages beyond the viewport. | Contained it within the scrollable table. |
| Competing redirects could discard the requested destination after login. | Gave the session gate sole responsibility for redirection. |

## Verification

| Check | Result |
| --- | --- |
| TypeScript and production Vite build | Passed |
| Frontend unit tests | 5 passed |
| Backend regression tests | 20 passed |
| Chrome browser tests against the production frontend and isolated SQLite API | 6 passed |
| Browser coverage | Public navigation, preview images, signed-in homepage, deep links, registration, emergency pre-check and acknowledgement, symptom confirmation, approval, override, reassessment, queue ordering, consultation and completion |
| Workspace resource isolation | Direct protected-route visit loaded no landing scene or preview resources |
| Visual review | Desktop (1360 px), tablet (800 px) and mobile (390 px). Reviewed landing, sign-in, dashboard, intake, assessment, queue, alerts, history, analytics and evaluation. Final route scan reported no page overflow or unexpected console errors. |
| Local performance sample | Production first contentful paint was 432 ms in a single local Chrome run. The lazy scene chunk was 2.08 kB gzipped. These figures describe this workstation. |

The public examples and screenshots use fictional records. Official dataset evaluation remains pending. The backend, clinical rules, model thresholds and training pipeline were outside the redesign.