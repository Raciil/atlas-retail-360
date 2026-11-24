"""Central configuration: profiles, business period, reference entities."""
from dataclasses import dataclass
from datetime import date
from pathlib import Path

REFERENCE_SEED = 42

# Business period (section 04)
PERIOD_START = date(2024, 9, 1)
PERIOD_END = date(2026, 8, 31)
OPENING_STOCK_DATE = date(2024, 8, 31)
SIMULATION_MONTH = (2026, 9)  # September 2026, replayed in successive batches

# Fixed cardinalities (section 04)
N_STORES = 12
N_FAMILIES = 6

COUNTRY_CURRENCY = {"FR": "EUR", "CH": "CHF", "TN": "TND"}
COUNTRY_TIMEZONE = {
    "FR": "Europe/Paris",
    "CH": "Europe/Zurich",
    "TN": "Africa/Tunis",
}

# 12 entities: 5 FR (incl. the web center), 3 CH, 4 TN
STORES = [
    # store_id, country, label, opening_date, closing_date
    ("S01", "FR", "Paris Rivoli",    date(2019, 3, 1),  None),
    ("S02", "FR", "Lyon Part-Dieu",  date(2020, 9, 1),  None),
    ("S03", "FR", "Marseille Prado", date(2021, 4, 1),  None),
    ("S04", "FR", "Lille Centre",    date(2024, 11, 15), None),  # opens mid-period
    ("S05", "FR", "Web Center FR",   date(2019, 1, 1),  None),
    ("S06", "CH", "Geneve Rive",     date(2020, 2, 1),  None),
    ("S07", "CH", "Zurich Bahnhof",  date(2021, 6, 1),  None),
    ("S08", "CH", "Lausanne Flon",   date(2022, 10, 1), date(2026, 3, 31)),  # closes
    ("S09", "TN", "Tunis Lac",       date(2020, 5, 1),  None),
    ("S10", "TN", "Sfax Centre",     date(2021, 11, 1), None),
    ("S11", "TN", "Sousse Kantaoui", date(2023, 3, 1),  None),
    ("S12", "TN", "Tunis Marsa",     date(2025, 2, 1),  None),  # opens mid-period
]
WEB_STORE_ID = "S05"
CHANNELS = ("STORE", "WEB")

FAMILIES = [
    ("F1", "Electronique"),
    ("F2", "Maison"),
    ("F3", "Mode"),
    ("F4", "Sport"),
    ("F5", "Beaute"),
    ("F6", "Alimentaire"),
]

SEGMENTS = ("STANDARD", "SILVER", "GOLD")


@dataclass(frozen=True)
class Profile:
    name: str
    n_orders: int
    n_customers: int
    n_products: int
    n_stock_movements: int
    n_active_pairs: int  # active product x store pairs


PROFILES = {
    # MICRO is built from fixtures (micro.py), not from random volumes
    "MICRO": Profile("MICRO", 0, 0, 0, 0, 0),
    "STANDARD": Profile("STANDARD", 30_000, 6_000, 1_000, 120_000, 1_500),
    "SCALE": Profile("SCALE", 300_000, 60_000, 10_000, 1_200_000, 15_000),
}

SCENARIOS = ("clean", "perturbed") + tuple(f"I{n:02d}" for n in range(1, 13))


@dataclass(frozen=True)
class GeneratorConfig:
    seed: int = REFERENCE_SEED
    profile: str = "MICRO"
    output_dir: Path = Path("data/raw")
    scenario: str = "clean"

    def __post_init__(self):
        if self.profile not in PROFILES:
            raise ValueError(f"unknown profile: {self.profile}")
        if self.scenario not in SCENARIOS:
            raise ValueError(f"unknown scenario: {self.scenario}")

    @property
    def spec(self) -> Profile:
        return PROFILES[self.profile]