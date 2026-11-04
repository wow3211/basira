# Import every model here so Alembic's autogenerate (and Base.metadata.create_all
# in tests) can see the full schema from a single import of app.models.
from app.models.user import User  # noqa: F401
from app.models.data_source import DataSource  # noqa: F401
from app.models.asset import Asset, Stock, ETF  # noqa: F401
from app.models.price_record import PriceRecord  # noqa: F401
from app.models.financial_statement import FinancialStatement  # noqa: F401
from app.models.news_article import NewsArticle  # noqa: F401
from app.models.financial_ratio import FinancialRatio  # noqa: F401
from app.models.investment_thesis_card import InvestmentThesisCard  # noqa: F401
from app.models.evidence import Evidence  # noqa: F401
from app.models.watchlist import Watchlist, WatchlistItem  # noqa: F401
from app.models.company_insight import CompanyInsight  # noqa: F401
from app.models.market_news import MarketNews, AppCache  # noqa: F401
from app.models.advisor_call import AdvisorCall  # noqa: F401
from app.models.search_event import SearchEvent  # noqa: F401
