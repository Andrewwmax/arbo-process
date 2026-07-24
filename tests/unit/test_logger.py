import os
import logging
import pytest
from src.logs.the_logger import LoggerManager, get_app_logger


def test_logger_manager_initialization():
    """Garante que o LoggerManager inicializa os handlers e níveis customizados."""
    log_file = "src/logs/test_trace.log"
    manager = LoggerManager(
        name="test_logger",
        level=LoggerManager.INFO,
        log_file=log_file,
        console=True,
    )
    logger = manager.get_logger()
    
    assert logger.name == "test_logger"
    assert os.path.exists(os.path.dirname(log_file))


def test_get_app_logger():
    """Testa o helper get_app_logger para obter a instância configurada."""
    logger = get_app_logger("test_app")
    assert isinstance(logger, logging.Logger)
