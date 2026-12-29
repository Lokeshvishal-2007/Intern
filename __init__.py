"""PDF <-> PowerPoint backend. Use: from backend import pdf_to_ppt, ppt_to_pdf"""

__all__ = ["pdf_to_ppt", "ppt_to_pdf", "ConversionError"]


def __getattr__(name):
    if name in __all__:
        from . import converter
        return getattr(converter, name)
    raise AttributeError(name)
