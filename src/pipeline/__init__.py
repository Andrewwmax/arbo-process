"""
Subpacote de Orquestração do Pipeline arbo-process (Item 3.07 / A4).
"""

from src.pipeline.exceptions import (
    MissingInputError,
    PipelineError,
    PipelineExecutionError,
)
from src.pipeline.orchestrator import (
    PipelineResult,
    build_run_context,
    resolve_location_data_paths,
    resolve_municipality_data_paths,
    run_pipeline,
)
from src.pipeline.stages import (
    Stage2Result,
    Stage4Result,
    Stage5Result,
    run_stage_1,
    run_stage_2,
    run_stage_3,
    run_stage_4,
    run_stage_5,
)

__all__ = [
    "MissingInputError",
    "PipelineError",
    "PipelineExecutionError",
    "PipelineResult",
    "Stage2Result",
    "Stage4Result",
    "Stage5Result",
    "build_run_context",
    "resolve_location_data_paths",
    "resolve_municipality_data_paths",
    "run_pipeline",
    "run_stage_1",
    "run_stage_2",
    "run_stage_3",
    "run_stage_4",
    "run_stage_5",
]
