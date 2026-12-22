# Schoolix product tour

Original 45-second, 1920 × 1080, 30 fps, H.264 MP4 for the Schoolix landing page. Silent by design for autoplay; no music or voiceover is included. The MP4 has web-friendly fast-start metadata. No application code, server, database, or landing-page integration was changed.

## Deliverables

- `schoolix-product-tour.mp4`: final video.
- `schoolix-product-tour-poster.webp`: poster image.
- `storyboard.jpg`: nine-scene overview.
- `render.py`: reproducible motion-graphics source.

## Sequence

| Time | Scene | Source |
| --- | --- | --- |
| 00–04 | School days. Simplified. | Real dashboard screenshot |
| 04–10 | School dashboard | Dashboard screenshot, content crop |
| 10–15 | Student management | Student profile screenshot |
| 15–20 | Attendance | Attendance report screenshot |
| 20–25 | Examination and grading | Generate DMC / results screenshot |
| 25–30 | Class timetables, exam timetables, staff | Original animated editorial cards |
| 30–35 | Reports and analytics | Actual dashboard metrics and chart crop |
| 35–40 | Mobile | Actual mobile dashboard screenshot |
| 40–45 | Schoolix / Request a demo | Original closing composition |

Screenshots come from `sms-frontend/public/landing/` and show Demo Model School. Existing screenshot values are preserved. Feature cards are editorial illustrations, not simulated application screens. No staff or timetable screenshots were available; their feature names were checked against the existing employee, class timetable and examination timetable pages. These can be replaced with real captures later.

## Reference review

Reference: the supplied `schoolify-ad-en.mp4`, 37.056 seconds, 1920 × 1080 at 30 fps. Visual frames were reviewed; its soundtrack was not assessed or reused.

- Dark backgrounds, restrained purple/teal light gradients, rounded feature panels and generous negative space.
- White sans-serif headings, small tracked uppercase category labels and muted supporting text.
- At 6–7 seconds, feature cards progressively reveal with an opacity/scale-like entrance, then hold for reading. The 6–9 second sequence was examined at half-second intervals.
- Around 16 seconds, a tilted phone presentation sits alongside feature explanations. Later sections alternate feature panels, an integration layout and an offer-led brand closing around 35 seconds.
- The inspected frames emphasize composed interface/device presentations rather than continuous live cursor demonstrations. Sparse samples cannot establish every exact transition or easing curve.

Schoolix uses its own copy and logo, an asymmetric editorial layout, numbered chapters, actual application screenshots, and an understated progress rail. Animation is implemented with cubic ease-out entrances, staggered card reveals, 0.45-second smooth dissolves, restrained screenshot zoom/pan and subtle lighting arcs. No reference footage, soundtrack, logo, offers or claims are included.

## Re-render locally

From the repository root, using a Python environment containing Pillow, numpy and imageio-ffmpeg:

```powershell
.\backend\venv\Scripts\python.exe artifacts/schoolix-promo/render.py
```

Use `--preview` to regenerate the storyboard and poster without encoding the video. Rendering reads local screenshot assets only. Fonts use Windows Segoe UI. The renderer does not contact the application or any database.

The video has not been committed, deployed or wired into the landing page. Serve as `video/mp4`, with the poster and controls; use `muted playsInline` if enabling autoplay, and honor reduced-motion preferences in the eventual page integration.
