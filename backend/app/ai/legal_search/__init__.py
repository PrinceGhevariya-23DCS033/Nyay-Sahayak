# Legal search package
from app.ai.legal_search.act_search import act_search
from app.ai.legal_search.constitution_search import constitution_search
from app.ai.legal_search.judgment_search import judgment_search

__all__ = ["act_search", "constitution_search", "judgment_search"]
