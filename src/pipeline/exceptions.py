"""
Exceções de Domínio do Pipeline arbo-process (Item 3.07 / A4).
"""


class PipelineError(Exception):
    """Exceção base para todas as falhas de execução do pipeline arbo-process."""
    pass


class MissingInputError(PipelineError):
    """Lançada quando um insumo obrigatório (raster, calçadas, espécies) não é encontrado."""
    pass


class PipelineExecutionError(PipelineError):
    """Lançada quando ocorre uma falha irrecuperável durante uma etapa do pipeline."""
    pass
