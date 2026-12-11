class ProviderError(Exception):
    pass


class RoutingError(ProviderError):
    pass


class WeatherError(ProviderError):
    pass


class WeatherServiceBusy(WeatherError):
    def __init__(self, message: str, retry_after_seconds: int | None = None):
        super().__init__(message)
        self.retry_after_seconds = retry_after_seconds


class PlaceSearchError(ProviderError):
    pass


class NoRouteFound(Exception):
    pass


class BeyondForecast(Exception):
    pass
