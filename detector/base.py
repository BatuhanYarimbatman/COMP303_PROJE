# butun dedektorler bu siniftan turuyor
# kurallar ARAYUZ.md dosyasinda yaziyor
from abc import ABC, abstractmethod


class Detector(ABC):
    name = "detector"  # her dedektor kendi adini yazacak: "usom", "ml", "rules"

    @abstractmethod
    def analyze(self, message):
        # Message alip RiskReport dondurmeli
        pass
