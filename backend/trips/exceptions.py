class ProviderError(Exception):
    pass


class RoutingError(ProviderError):
    pass


class WeatherError(ProviderError):
    pass


class WeatherServiceBusy(WeatherError):
    pass


class PlaceSearchError(ProviderError):
    pass


class NoRouteFound(Exception):
    pass
