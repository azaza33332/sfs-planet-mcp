pass
from dataclasses import dataclass

CONFIG_DIV = 20.0
DIFFS = ("Normal", "Hard", "Realistic")
RSCALE = {None: (1.0, 2.0, 20.0), "mid": (1.0, 2.0, 11.0), "lock": (1.0, 1.0, 1.0)}


def auto_rscale(radius):
    pass
    r = float(radius)
    if r < 15_000.0:
        return "lock"
    if r < 200_000.0:
        return "mid"
    return None


def radius_config(radius, rscale=None):
    pass
    rs = auto_rscale(radius) if rscale is None else rscale
    if rs == "planet":
        rs = None
    if rs == "lock":
        return float(radius)
    return float(radius) / CONFIG_DIV


class _Deriv:
    pass


@dataclass
class SurfaceSpec:
    name: str
    ctype: str
    radius: float
    rscale: str | None = None
    seed: int = 1
    material: str | None = None
    w: float = 0.0
    crater_relief: dict | None = None

    def __post_init__(self):
        self.R = float(self.radius)
        if self.rscale is None:
            self.rscale = auto_rscale(self.R)
        elif self.rscale == "planet":
            self.rscale = None

    @property
    def rng_name(self):
        pass
        return f"{self.ctype}:{int(self.seed)}"

    @property
    def R_c(self):
        return self.R if self.rscale == "lock" else self.R / CONFIG_DIV

    def scale(self, diff):
        return RSCALE[self.rscale][DIFFS.index(diff)]

    def deriv(self):
        d = _Deriv()
        d.R_c = self.R_c
        return d
