import math

from rest_framework.exceptions import Throttled
from rest_framework.throttling import AnonRateThrottle


class LoginRateThrottle(AnonRateThrottle):


    scope = "login"
    rate = "10/min"


class RegisterRateThrottle(AnonRateThrottle):

    scope = "register"
    rate = "5/min"


def throttled_error(wait):
    seconds = math.ceil(wait) if wait else 60
    return Throttled(detail=f"Забагато спроб. Спробуйте знову через {seconds} с.")
