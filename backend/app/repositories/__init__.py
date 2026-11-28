"""Слой доступа к данным."""

from app.repositories.address_point import AddressPointRepository
from app.repositories.system_window import SystemWindowRepository

__all__ = ["AddressPointRepository", "SystemWindowRepository"]
