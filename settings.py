class Settings(BaseSettings):
    ai_provider: str = Field(..., description="AI provider to use")
    api_key: str = Field(None, description="OpenRouter API key")
    model_name: str = Field("openrouter/google/gemini-3-pro-preview", description="Model to use")
    
    @property
    def get_model(self) -> str:
        return self.model_name
