import json
import urllib.error
import urllib.request

from app.exceptions import PublishError
from app.models import Offer

API_URL = "https://api.telegram.org/bot{token}/sendMessage"


class TelegramPublisher:
    """Envia a oferta como mensagem de texto para um canal/grupo do Telegram (Bot API).

    Usa só a biblioteca padrão (urllib) para não acrescentar dependências ao projeto.
    O token faz parte da URL do Telegram, por isso NENHUMA mensagem de erro daqui inclui a URL.
    """

    name = "telegram"

    def __init__(self, bot_token: str, chat_id: str, timeout: float = 10.0):
        self._token = bot_token
        self._chat_id = chat_id
        self._timeout = timeout

    def publish(self, offer: Offer, text: str) -> str:
        body = json.dumps({"chat_id": self._chat_id, "text": text}).encode("utf-8")
        request = urllib.request.Request(
            API_URL.format(token=self._token),
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=self._timeout) as response:
                payload = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            # "from None": o erro original carrega a URL (com o token) e não deve aparecer em logs.
            raise PublishError(_describe_http_error(exc)) from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise PublishError("Falha de rede ao falar com o Telegram.") from None
        except ValueError:
            raise PublishError("Resposta inválida do Telegram.") from None

        if not payload.get("ok"):
            raise PublishError("Telegram recusou a mensagem: " + str(payload.get("description", "sem detalhes")))
        return str(payload["result"]["message_id"])


def _describe_http_error(exc: urllib.error.HTTPError) -> str:
    detail = ""
    try:
        detail = str(json.loads(exc.read().decode("utf-8")).get("description", ""))
    except Exception:  # corpo ausente ou não-JSON: seguimos só com o código HTTP
        pass
    message = "Telegram respondeu HTTP " + str(exc.code)
    return message + ": " + detail if detail else message
