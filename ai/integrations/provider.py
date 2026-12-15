"""Provider-neutral interface for the future AI module."""

from abc import ABC, abstractmethod


class AIProvider(ABC):
    @abstractmethod
    def interpret(self, request: str, capabilities: list[str]) -> dict:
        raise NotImplementedError


class DisabledProvider(AIProvider):
    def interpret(self, request: str, capabilities: list[str]) -> dict:
        return {
            "status": "disabled",
            "message": "No hay un proveedor de IA configurado",
            "allowed_capabilities": capabilities,
        }
