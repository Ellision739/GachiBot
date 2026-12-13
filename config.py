from pathlib import Path
from pydantic_settings import BaseSettings
from pydantic import SecretStr


ROOT = Path(__file__).resolve().parent


class Settings(BaseSettings):
    bot_token: SecretStr
    vk_user_token: SecretStr
    admin_id: int

    # Настройки по умолчанию
    vk_post_count: int = 100

    # Пути
    data_dir: Path = Path("data")
    music_dir: Path = Path("music")

    def model_post_init(self, context):
        self.data_dir = ROOT / self.data_dir
        self.music_dir = ROOT / self.music_dir

    model_config = {
        "env_file": ROOT / ".env",
        "env_file_encoding": "utf-8",
        "extra": "ignore",  # Игнорировать лишние переменные в файле
    }


config = Settings()
