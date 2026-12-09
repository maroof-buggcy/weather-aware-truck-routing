class ProviderError(Exception):
    pass


class RoutingError(ProviderError):
    pass


class NoRouteFound(Exception):
    pass
