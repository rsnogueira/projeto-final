"""Erros do chatbot."""


class FalhaTecnica(Exception):
    """API fora do ar, resposta HTTP de erro, JSON inválido ou falha da LLM. Leva à M22."""


class ConfiguracaoInvalida(Exception):
    """Configuração ausente ou inválida na partida (ex.: GEMINI_API_KEY)."""
