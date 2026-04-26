# Scraper

Scraper is a modular, async Python gamedev job aggregator tool that scrapes job listings from game development company career pages,
normalises them, filters based on configurable rules, and outputs a clean list.

Built for hackers, job seekers, and anyone who wants to cut through the noise of game industry hiring.



#### Who is this for?

- **Game developers** looking for their next role without checking ten different career pages.
- **Recruiters** who want to aggregate and filter openings by tech stack, seniority, and location.
- **Data enthusiasts** who want a foundation for job market analysis.
- **Anyone** who prefers a command line interface over manually clicking through job boards.



## Features

- **Multi‑source scraping** – Ubisoft (SmartRecruiters API), with EA and other studios easily pluggable.
- **Async & polite** – Uses `asyncio`, `aiohttp`, retry logic, and rate‑limiting.
- **Unified data model** – All jobs are normalised into a consistent schema (title, company, location, description, URL, seniority, tags).
- **Powerful filtering** – Include/exclude keywords (with substring or whole‑word matching), location, and seniority. All configurable via a YAML file.
- **Automatic deduplication** – Same job from different scrapers (or same listing in two languages) is only shown once.
- **Optional full‑text scraping** – Fetch the complete job description for more accurate filtering.
- **Clean CLI with progress** – Built with [Typer](https://typer.tiangolo.com/) and [Rich](https://rich.readthedocs.io/), shows per‑source job counts, a results table, and optional matching explanations.
- **Export to JSON or CSV** – Save results for further analysis or automation.
- **Extensible** – A pluggable pipeline architecture makes it easy to add new scrapers, LLM‑based scoring, or a Telegram bot interface later.
- **Tested** – Comprehensive unit and integration tests ensure the tool works as expected.


## Configuration

The tool is driven by a single YAML configuration file (default: config.yaml).
You can define global filters that are reused by multiple pipeline stages using YAML anchors.
A minimal config that scrapes Ubisoft and filters for C++ related roles looks like this:

```yaml
filters:
  cpp_roles: &cpp_roles
    include_keywords: ["c++"]
    include_full_keywords: ["unreal", "gameplay", "engineer", "programmer"]
    exclude_keywords: ["senior"]
    locations: []
    seniority: ["junior", "middle", "unknown"]

pipeline:
  stages:
    - type: prefilter
      filter: cpp_roles          # forward this to scrapers that can use it

    - type: scrapers
      scrapers:
        - class: src.scrapers.ubisoft.UbisoftScraper
          config: {}
        - class: src.scrapers.ea.EAScraper
          config: {}
      try_fetch_descriptions: true

    - type: dedup
    - type: postfilter
      filter: cpp_roles          # post‑filter with the same rules
```

* Global filters (`filters:`) hold reusable search criteria.
* `prefilter` stage makes those criteria available to scrapers that support query‑time filtering (like EA). Ubisoft ignores it.
* `postfilter` stage applies the same (or a different) filter after scraping and deduplication.
* Scraper‑specific options stay inside each scraper's `config` block.

Full configuration with all available options can be found in the `config.yaml` file in this repository.


### Filters

| Filter part           | Description                                                                                                             | Example                    |
|-----------------------|-------------------------------------------------------------------------------------------------------------------------|----------------------------|
| include_keywords      | Substring match - job must contain at least one of these words (case-insensitive).                                      | `["c++", "python"]`        |
| include_full_keywords | Whole‑word match – forces word boundaries (`\b`).                                                                       | `["engine", "programmer"]` |
| exclude_keywords      | Substrings that reject a job if present.                                                                                | `["senior", "lead"]`       |
| exclude_full_keywords | Whole-word exclusions.                                                                                                  | `["director"]`             |
| locations             | Partial match against the job's location string.                                                                        | `["montreal", "paris"]`    |
| seniority             | List of accepted levels: `"junior"`, `"mid"`, `"senior"`, `"director"`, `"intern"`, `"unknown"`. Use `"any"` to disable | `["junior", "unknown"]`    |



## Installation

Clone the repository and install the project (preferably in a virtual environment):

    ```bash
    git clone <url>
    cd scraper
    python -m venv .venv
    source .venv/bin/activate   # Windows: .venv\Scripts\activate
    pip install -e .
    ```

The -e flag installs the package in development mode so changes take effect immediately.


## Usage

After installation, the command‑line interface is available as scrapper (or python -m src.main).

```bash
scraper search --help
```

Basic run:

```bash
scrapper search
```

This uses `config.yaml` in the current directory and prints results to the console.


### Common options

| Flag             | Description |
|------------------|-------------|
| `--config PATH`  | Path to a custom config file. |
| `--output FILE`  | Save results to a JSON or CSV file inside the out/ directory. |
| `--format FORMAT`| Output format: json (default) or csv. |
| `--verbose`, `-v`| Show detailed logs (scraper progress, HTTP requests). |
| `--explain`, `-e`| Print a detailed explanation of why each job passed the filters. |


### Examples

```bash
# Scrape and save to JSON, then inspect later
scrapper search --output jobs.json

# Use a different config and export to CSV
scrapper search --config my_config.yaml --output results.csv --format csv

# Debug: see why each job was included
scrapper search --explain
```

### What you'll see

* A progress spinner for each scraper (e.g., "Scraping Ubisoft – found 304 jobs").
* Stage summaries showing active filters.
* A table of filtered jobs with a compact "Reason" column.
* Optionally, a full breakdown of each match if `--explain` is active.


## Pipeline

The tool processes jobs through a series of stages. With the two‑phase filtering setup the pipeline looks like:

```text
[ Pre‑filter ]  --->  [ Scrapers ]  --->  [ Deduplication ]  --->  [ Post-Filter ]
```

* **Pre‑filter**: Carries a filter configuration forward to scrapers that can use it for query‑time filtering (e.g., EA's `keywords` parameter).
* **Scrapers**: Run concurrently, each returning normalised `Job` objects.
* **Deduplication**: Removes duplicate jobs based on `source_id` or URL, keeping the first occurrence.
* **Post-filter**: Applies the user's include/exclude, location, and seniority rules; attaches a FilterResult with detailed match information.

Future stages (already prepared as hooks) include `llm_score` and `telegram_output`.


## Testing

The project includes a comprehensive test suite. It requires an extra test dependency:

```bash
pip install -e ".[test]"
```

### Unit tests (fast, offline)

In the root directory:

```bash
pytest
```

This runs all tests that do not touch the internet. It covers filtering logic, deduplication, the pipeline, CLI, reason generation, and mocked scraper parsing (including EA’s job card extraction).

### Integration tests (live API, skipped by default)

Integration tests verify that the real Ubisoft API and EA careers page still return the expected data structures. They are marked with `@pytest.mark.integration` and are skipped during normal runs.

To include them:

```bash
pytest --run-integration
```

* **Ubisoft**: hits the public SmartRecruiters listing endpoint.
* **EA**: launches a headless Chromium browser, performs a pre‑filtered search (slow but limited to a few pages). Its max_pages limit keeps runtime acceptable.

These tests should be run periodically (e.g., via a scheduled GitHub Actions workflow) to catch breaking changes in the scrapers' external APIs.


## Extending the project

### Adding a new scraper

1. Create a new class in `src/scrapers/` that inherits from BaseScraper.
2. Implement the `async scrape(session) -> list[Job]` method.
3. Add the full dotted path to the scrapers list in your config:

    ```yaml
    - class: src.scrapers.paradox.ParadoxIntScraper
      config: 
        # You can pass your settings here ...
    ```

    No core code changes required.

### LLM scoring (future)

The pipeline already supports a custom stage. You can create an llm_score stage that:

* Takes a user profile from the config.
* Uses an LLM to assign a relevance_score to each job.
* Reorders or filters results based on that score.

The Job model has a reserved relevance_score field for this purpose.

### Telegram bot (future)

The separation between pipeline and CLI makes it easy to build a bot that:

* Accepts user queries.
* Dynamically adjusts the filter config.
* Runs the pipeline and sends formatted results back via Telegram.

The `cli/` module can serve as a starting point for rich text formatting.


## License

MIT - use it freely, extend it, and share your improvements.