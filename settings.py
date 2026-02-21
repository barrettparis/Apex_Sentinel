class Settings(BaseSettings):
    ai_provider: str = Field(..., description="AI provider to use")
    api_key: str = Field(None, description="OpenRouter API key")
    model_name: str = Field("openrouter/google/gemini-3-pro-preview", description="Model to use")
    
    @property
    def get_model(self) -> str:
        provider_map = {
            "openrouter": "openrouter/google/gemini-3-pro-preview",
            "other": "openrouter/google/gemini-3-pro-preview"
        }
        return provider_map.get(self.ai_provider, "openrouter/google/gemini-3-pro-preview")
    
    @property
    def get_api_key(self) -> str | None:
        return self.api_key
