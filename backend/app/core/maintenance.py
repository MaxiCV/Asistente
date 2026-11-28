from contextlib import contextmanager
from uuid import uuid4


@contextmanager
def api_presence(data_dir):
    """Cada proceso anuncia su presencia antes de aceptar peticiones."""
    directory = data_dir / "maintenance"
    directory.mkdir(parents=True, exist_ok=True)
    reader = directory / f"api-{uuid4().hex}"
    reader.touch(exist_ok=False)
    try:
        if (directory / "exclusive").exists():
            raise ValueError("Retiro en curso; esperar para iniciar la API")
        yield
    finally:
        reader.unlink()


@contextmanager
def offline_maintenance(data_dir):
    """Cerrar la admisión antes de comprobar los lectores evita carreras de arranque."""
    directory = data_dir / "maintenance"
    directory.mkdir(parents=True, exist_ok=True)
    gate = directory / "exclusive"
    gate.touch(exist_ok=False)
    try:
        if any(path.name.startswith("api-") for path in directory.iterdir()):
            raise ValueError("Detener todas las instancias de la API antes del retiro")
        yield
    finally:
        gate.unlink()
