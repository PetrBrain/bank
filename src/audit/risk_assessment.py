from dataclasses import dataclass

from models.risk_factor import RiskFactor
from models.risk_level import RiskLevel


@dataclass(frozen=True)
class RiskAssessment:
    level: RiskLevel
    score: int
    factors: tuple[RiskFactor, ...] = ()
