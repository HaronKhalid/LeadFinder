# LeadFinder

Find local businesses on Google Maps, score them as sales leads and export them.

LeadFinder answers one question: **which local businesses are good prospects for digital services, and why?**

## Features

- **Discovery** by niche and city with a Playwright-based Google Maps scraper, or an offline demo provider
- **Cleanup**: phone and website normalization, multi-signal duplicate merging
- **Website enrichment** on demand: emails, WhatsApp, social profiles, CMS, mobile and contact-form checks
- **Lead scoring** (0–100) with the reasons behind each score and suggested pitch angles
- **Dashboard** with live search progress, filters and a lead detail panel
- **Export** to CSV, Excel or JSON

## Quick start

Requires Python 3.11 or newer.

```bash
git clone https://github.com/HaronKhalid/LeadFinder.git
cd LeadFinder

python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux

pip install -r requirements.txt
playwright install chromium

python run.py
```

Open the dashboard URL printed in the terminal (default <http://127.0.0.1:8000>).
API documentation is at `/docs`.

To try the app without scraping, choose **Simulated / Mock** as the discovery provider.

## Configuration

Copy `.env.example` to `.env` to change the database, default provider, crawl limits or port.
Scoring weights and high-value categories are in [`app/config.py`](app/config.py).

## Project layout

```text
app/
  api/routes/    REST endpoints (search, leads, businesses, export, stats)
  providers/     discovery providers (scraper, mock)
  services/      discovery, enrichment, scoring, export
  workers/       background search job
  models/        SQLAlchemy models (SQLite by default)
  schemas/       Pydantic schemas
frontend/        dashboard (plain HTML, CSS, JavaScript)
vendor/          third-party Google Maps scraper (MIT)
tests/           pytest suite
```

To add a data source, implement `DiscoveryProvider` in [`app/providers/base.py`](app/providers/base.py)
and register it in [`app/providers/registry.py`](app/providers/registry.py).

## Tests

```bash
pip install -r requirements-dev.txt
pytest
```

## Notes

- LeadFinder is meant to run locally. It has no authentication, so do not expose it to a network you don't trust.
- Automated collection from Google Maps is restricted by Google's Terms of Service, and contact data is covered by
  privacy and anti-spam laws. You are responsible for how you use it.
- Google changes its page layout from time to time, which can break the scraper's selectors.

## Credits

Google Maps scraping is built on [eagapov-dev/google-maps-scraper](https://github.com/eagapov-dev/google-maps-scraper)
(MIT), vendored in [`vendor/google_maps_scraper`](vendor/google_maps_scraper).

## License

[MIT](LICENSE). The vendored scraper keeps its own [MIT license](vendor/google_maps_scraper/LICENSE).
