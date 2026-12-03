from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações da aplicação"""

    # Twilio
    twilio_account_sid: str
    twilio_auth_token: str
    twilio_whatsapp_number: str

    # Gemini AI
    gemini_api_key: str
    gemini_model: str = "gemini-2.5-flash"

    # Database
    database_url: str = "sqlite:///./taskmanager.db"

    # App
    secret_key: str
    debug: bool = True

    model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)


settings = Settings()

