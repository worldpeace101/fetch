from abc import ABC, abstractmethod
from provider.models import SearchParams, Offer, Confirmation

class FlightProvider(ABC):
    name: str

    @abstractmethod
    def search(self, p: SearchParams) -> list[Offer]: ...

    @abstractmethod
    def confirm_offer(self, raw_offer: dict) -> Confirmation: ...
