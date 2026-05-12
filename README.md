# SFL Optimizer

An unofficial analysis and optimization tool for [Sunflower Land](https://sunflower-land.com).

Enter any public Farm ID and get a detailed breakdown of your farm plus actionable recommendations to improve profitability.

## Setup

```bash
# 1. Create a virtual environment
python3 -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment variables
cp .env.example .env
# Edit .env and set your API_KEY and FLASK_SECRET_KEY

# 4. Run the development server
python app.py
# → http://localhost:5000
```

## Environment variables

| Variable           | Description                                    |
|--------------------|------------------------------------------------|
| `API_KEY`          | Your Sunflower Land Offchain API key           |
| `FLASK_SECRET_KEY` | Flask session secret (generate a random string)|
| `DEBUG`            | `True` for development, `False` in production  |

## Project structure

```
SFL-Optimizer/
├── app.py                  # Flask application & routes
├── config.py               # Environment / config management
├── requirements.txt
├── .env.example
├── services/
│   └── sfl_api.py          # Offchain API client (GET /community/farms/{id})
├── analyzers/
│   ├── farm_analyzer.py    # Parses raw API data into structured analysis
│   └── recommendations.py  # Rule-based recommendation engine
├── templates/
│   ├── base.html
│   ├── index.html          # Home page with farm ID form
│   └── farm.html           # Analysis results page
└── static/
    └── css/style.css
```

## API used

Official Sunflower Land Offchain API:
- `GET https://api.sunflower-land.com/community/farms/{id}` — single farm lookup
- `GET https://api.sunflower-land.com/community/farms` — batch with pagination

Rate limit: respect a 15-second interval between requests (HTTP 429 otherwise).

## Extending

The recommendation engine in `analyzers/recommendations.py` uses a simple decorator pattern. Add a new rule in seconds:

```python
@register
def rule_my_new_check(analysis: dict) -> list[dict]:
    if some_condition:
        return [{"category": "Economy", "level": "tip", "message": "..."}]
    return []
```

Planned future modules: ROI calculator, marketplace price integration, multi-farm dashboard, NFT comparisons, alerts.
