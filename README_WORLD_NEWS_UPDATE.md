# Basira – World & Economy News update

Copy these files over the same paths in your repo (they already match your current code).

Backend: market_news.py (MarketNews + AppCache models), market_service.py, news_feed_client.py (Google News RSS en/ar),
routes/market.py (GET /api/market/brief), main.py, models/__init__.py, ai_analyst.py + brief_service.py (W# sources),
migration d6b3e9f1a2c4_market_news.py, tests.
Frontend: WorldBriefCard.jsx, api/market.js, Home.jsx, ReportCard.jsx, Thread.jsx, translations.js.

Apply: cd backend && alembic upgrade head   (creates market_news + app_cache)
Needs your Anthropic key configured (Admin > API keys) for the AI brief.
