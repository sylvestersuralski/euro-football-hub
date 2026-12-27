# Touchline

A public football dashboard for European league tables and side-by-side club and player comparisons.

## Data and daily refresh

Touchline uses [API-FOOTBALL](https://www.api-football.com/) to create a static data snapshot. GitHub Actions refreshes the snapshot at 06:00 Europe/Copenhagen and publishes the site to GitHub Pages. The workflow checks both possible UTC hours for Copenhagen's daylight-saving changes; one run performs the refresh.

The provider offers a free plan, but its request quota and league coverage limit how many standings and player leaders can be refreshed. The updater prioritizes popular competitions and shows leagues without current standings as unavailable rather than inventing data. The free plan's data coverage can change.

To turn on live data:

1. Create a free API-FOOTBALL account and copy its API key.
2. In the repository, open **Settings → Secrets and variables → Actions → New repository secret**.
3. Name the secret `FOOTBALL_API_KEY` and paste the key there. Do not put it in website files or commit it.
4. If Pages is not already enabled, open **Settings → Pages** and choose **GitHub Actions** as the build and deployment source.
5. Open **Actions → Publish Touchline → Run workflow** to publish the site and fetch its first data snapshot. Later updates run automatically at 06:00 Copenhagen time.

The key is only used by the scheduled GitHub Action. It is not sent to visitors' browsers. Until it is configured, the public site shows a setup message and no fabricated results.

## Local checks

```sh
python -m unittest discover -s tests
node --check app.js
```
