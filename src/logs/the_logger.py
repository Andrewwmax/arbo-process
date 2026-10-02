import os
import sys
import logging
from datetime import datetime
from zoneinfo import ZoneInfo
from typing import Optional
from logging.handlers import RotatingFileHandler, TimedRotatingFileHandler


class LoggerManager:
    """
    Logger unificado conforme especificação logging-master.

    Recursos:
    - Níveis customizados: TRACE e RUNTIME
    - Console com cores
    - Rotação por tamanho ou por tempo
    - Timezone configurável (America/Sao_Paulo)
    - Evita duplicação de handlers
    """

    TRACE = logging.DEBUG - 5
    DEBUG = logging.DEBUG
    INFO = logging.INFO
    WARNING = logging.WARNING
    ERROR = logging.ERROR
    CRITICAL = logging.CRITICAL
    RUNTIME = logging.CRITICAL + 5

    LOG_LEVELS = {
        "TRACE": TRACE,
        "DEBUG": logging.DEBUG,
        "INFO": logging.INFO,
        "WARNING": logging.WARNING,
        "ERROR": logging.ERROR,
        "CRITICAL": logging.CRITICAL,
        "RUNTIME": RUNTIME,
    }

    def __init__(
        self,
        name: str = "arbo_process",
        level: int = logging.INFO,
        log_file: str = "src/logs/trace.log",
        console: bool = True,
        timezone: str = "America/Sao_Paulo",
        rotation_type: str = "size",  # "size" ou "time"
        max_bytes: int = 5 * 1024 * 1024,
        backup_count: int = 5,
        when: str = "midnight",
    ):
        self.name = name
        self.level = level
        self.log_file = log_file
        self.console = console
        self.timezone = timezone
        self.rotation_type = rotation_type
        self.max_bytes = max_bytes
        self.backup_count = backup_count
        self.when = when

        self._add_custom_levels()

        self.logger = logging.getLogger(self.name)
        self.logger.setLevel(self.level)
        self.logger.propagate = False

        self._configure_handlers()

    def _add_custom_levels(self):
        def add_level(level_name: str, level_num: int):
            if hasattr(logging, level_name):
                return

            def log_for_level(self, message, *args, **kwargs):
                if self.isEnabledFor(level_num):
                    self._log(level_num, message, args, **kwargs)

            logging.addLevelName(level_num, level_name)
            setattr(logging, level_name, level_num)
            setattr(logging.getLoggerClass(), level_name.lower(), log_for_level)

        add_level("TRACE", self.TRACE)
        add_level("RUNTIME", self.RUNTIME)

    def _configure_handlers(self):
        self.logger.handlers.clear()

        formatter = self._build_file_formatter()

        os.makedirs(os.path.dirname(self.log_file), exist_ok=True)

        if self.rotation_type == "size":
            file_handler = RotatingFileHandler(
                self.log_file,
                maxBytes=self.max_bytes,
                backupCount=self.backup_count,
                encoding="utf-8",
            )
        else:
            file_handler = TimedRotatingFileHandler(
                filename=self.log_file,
                when=self.when,
                backupCount=self.backup_count,
                encoding="utf-8",
            )
            file_handler.suffix = "%Y-%m-%d.log"

        file_handler.setLevel(self.level)
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)

        if self.console:
            console_handler = logging.StreamHandler(sys.stdout)
            console_handler.setLevel(self.level)
            console_handler.setFormatter(self.ColorFormatter())
            self.logger.addHandler(console_handler)

    def _build_file_formatter(self):
        fmt = "%(asctime)s - %(name)s - %(levelname)8s - [%(filename)s:%(lineno)d] - %(message)s"

        formatter = logging.Formatter(
            fmt=fmt,
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        def timetz(*args):
            tz = ZoneInfo(self.timezone)
            return datetime.now(tz).timetuple()

        formatter.converter = timetz
        return formatter

    class ColorFormatter(logging.Formatter):
        RESET = "\x1b[0m"
        COLORS = {
            logging.DEBUG - 5: "\x1b[1;32;40m",
            logging.DEBUG: "\x1b[1;37;40m",
            logging.INFO: "\x1b[1;36;40m",
            logging.WARNING: "\x1b[1;33;40m",
            logging.ERROR: "\x1b[1;31;40m",
            logging.CRITICAL: "\x1b[7;31;41m",
            logging.CRITICAL + 5: "\x1b[1;30;40m"
        }

        FORMAT = "%(name)s - %(levelname)8s - [%(filename)s:%(lineno)d] - %(message)s"

        def format(self, record):
            color = self.COLORS.get(record.levelno, "\x1b[32m")
            log_fmt = color + self.FORMAT + self.RESET
            formatter = logging.Formatter(log_fmt)
            return formatter.format(record)

    def get_logger(self) -> logging.Logger:
        return self.logger


# _GLOBAL_LOGGER: Optional[logging.Logger] = None


def get_app_logger(name: str = "arbo_process", log_file: str = "src/logs/info.log") -> logging.Logger:
    env_level_str = os.getenv("ARBO_LOG_LEVEL", "TRACE").strip().upper()
    resolved_level = LoggerManager.LOG_LEVELS.get(env_level_str, LoggerManager.TRACE)
    logger = LoggerManager(
        name=name,
        level=resolved_level,
        log_file=log_file,
        rotation_type="size",  # ou "time"
        console=True,
        backup_count=10
    ).get_logger()

    return logger
#     """
#     Retorna uma instância singleton do logger configurado para a aplicação.
#     """
#     global _GLOBAL_LOGGER
#     if _GLOBAL_LOGGER is None:
#         _GLOBAL_LOGGER = LoggerManager(
#             name=name,
#             level=logging.INFO,
#             log_file=log_file,
#             console=True,
#         ).get_logger()
#     return _GLOBAL_LOGGER
