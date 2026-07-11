"""Sentiment data provider — structure ready for news/earnings APIs."""

from quantos.data.models import SentimentSnapshot


class SentimentProvider:
    """
    Sentiment proxies until news API integration (v0.5).

    Uses VIX and market breadth as fear/greed proxy.
    """

    def get_snapshot(
        self,
        vix: float = 20.0,
        breadth_positive: float = 0.5,
    ) -> SentimentSnapshot:
        # Fear/greed: low VIX + broad participation = greed
        vix_component = max(0, min(1, 1 - (vix - 12) / 30))
        breadth_component = breadth_positive
        fear_greed = round(0.6 * vix_component + 0.4 * breadth_component, 3)

        # News sentiment placeholder — neutral until news feed wired
        news_sentiment = round((fear_greed - 0.5) * 2, 3)

        return SentimentSnapshot(
            news_sentiment=news_sentiment,
            fear_greed_proxy=fear_greed,
            earnings_surprise_tone=0.0,
            sources=["vix_proxy", "breadth_proxy"],
        )
