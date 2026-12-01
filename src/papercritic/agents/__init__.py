from .writing import REVIEWER as WRITING
from .mathematics import REVIEWER as MATHEMATICS
from .methodology import REVIEWER as METHODOLOGY
from .experiments import REVIEWER as EXPERIMENTS
from .technical import REVIEWER as TECHNICAL
from .scientific_reasoning import REVIEWER as SCIENTIFIC_REASONING


CATEGORIES = {name: (color, responsibility) for name, color, responsibility in (
    WRITING, MATHEMATICS, METHODOLOGY, EXPERIMENTS, TECHNICAL, SCIENTIFIC_REASONING,
)}
