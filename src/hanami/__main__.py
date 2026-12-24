import os
import sys

from dotenv import find_dotenv, load_dotenv

from .bot import Hanami
from .config import Config, ConfigError
from .storage import Storage


def main() -> None:
    load_dotenv(find_dotenv(usecwd=True))
    try:
        config = Config.from_env(os.environ)
    except ConfigError as error:
        sys.exit(f"Configuration error: {error}. See .env.example.")
    storage = Storage(config.database_path)
    try:
        Hanami(config, storage).run(config.discord_token, root_logger=True)
    finally:
        storage.close()


if __name__ == "__main__":
    main()
