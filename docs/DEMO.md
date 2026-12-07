# Demo and screenshots

All captures must use fictional claims and policies from the bundled demo. Do not record employer systems, actual claim records, API keys or real patient data.

## Generate real application media

1. Open [Capture synthetic demo](https://github.com/praveenesp/claimtrace-ai/actions/workflows/demo.yml).
2. Select **Run workflow**, choose the default branch and run it.
3. Open the completed run and download the **claimtrace-demo** artifact.

The browser automation is designed to produce:

| File | What it demonstrates |
| --- | --- |
| 01-sign-in.png | Synthetic demo accounts and login |
| 02-policy-evidence.png | CT-1042 with citation AUTH-01 |
| 03-review-history.png | Saved human reviewer disposition |
| 04-insufficient-evidence.png | CT-1045 abstention and manual verification |
| 05-policy-search.png | Harbor timely-filing policy search |
| claimtrace-demo.webm | Silent recording of the actual interaction |

If a run fails, inspect the workflow output and server.log. Review the screenshots and recording before publishing them.

## Local alternative

Start the application against a fresh local synthetic database with the README instructions. In another terminal at repository root:

```sh
uv run --locked --with playwright python -m playwright install chromium
uv run --locked --with playwright python scripts/capture_demo.py
```

The capture writes to demo-artifacts/ and adds a synthetic reviewer entry to the running database. Use a disposable instance. To convert the recording to MP4 with FFmpeg:

```sh
ffmpeg -i demo-artifacts/claimtrace-demo.webm -c:v libx264 -pix_fmt yuv420p -movflags +faststart claimtrace-demo.mp4
```

## Publish portfolio media

After checking successful output, add the five PNGs to docs/screenshots/ and embed selected screenshots in the root README. Upload the MP4 as a GitHub release asset or attach it to the README via GitHub's editor and link to it. Do not publish server.log.

## Two-minute presentation outline

| Time | Explain / demonstrate |
| --- | --- |
| 0:00–0:20 | Denial-review problem and fictional dataset |
| 0:20–0:55 | Select CT-1042, retrieve AUTH-01, explain payer-scoped full-text ranking |
| 0:55–1:15 | Save a reviewer decision and show the review trail |
| 1:15–1:35 | Select CT-1045 and demonstrate abstention |
| 1:35–1:50 | Show policy search and explain optional validated LLM reranking |
| 1:50–2:00 | Show evaluation baseline and limitations |

The default capture is silent and shorter than this presentation; use the outline for a separate narration or manual screen recording. Do not claim actual operational savings, regulatory compliance or clinical accuracy.
