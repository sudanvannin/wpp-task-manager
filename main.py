from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import Response
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager
from twilio.request_validator import RequestValidator
import logging

from app.database import User, init_db, get_db, SessionLocal
from app.bot import whatsapp_bot
from app.reminders import reminder_scheduler
from app.tasks import TaskManager
from app.whatsapp import whatsapp_service
from config.settings import settings

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Resposta vazia em TwiML: a resposta ao usuário sai pela API do Twilio, não pelo webhook.
# Com texto puro, o Twilio mandaria esse texto como mensagem para o usuário.
EMPTY_TWIML = '<?xml version="1.0" encoding="UTF-8"?><Response></Response>'

twilio_validator = RequestValidator(settings.twilio_auth_token)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia o ciclo de vida da aplicação"""
    logger.info("Iniciando aplicação...")

    init_db()
    logger.info("Banco de dados inicializado")

    # Recarrega lembretes pendentes
    db = SessionLocal()
    try:
        reminder_scheduler.reload_pending_reminders(db)
    finally:
        db.close()

    logger.info("Aplicação iniciada com sucesso!")

    yield

    logger.info("Encerrando aplicação...")
    reminder_scheduler.shutdown()
    logger.info("Aplicação encerrada")


app = FastAPI(
    title="WhatsApp Task Manager",
    description="Gerenciador de tarefas integrado com WhatsApp e IA",
    version="1.0.0",
    lifespan=lifespan
)


def require_debug() -> None:
    """Bloqueia endpoints de teste quando DEBUG=False"""
    if not settings.debug:
        raise HTTPException(status_code=403, detail="Endpoint disponível apenas em modo debug")


def twiml_response() -> Response:
    return Response(content=EMPTY_TWIML, media_type="application/xml")


def public_url(request: Request) -> str:
    """URL que o Twilio assinou. Atrás de proxy (ngrok, Railway, Render), o esquema vem de X-Forwarded-Proto."""
    url = request.url
    forwarded_proto = request.headers.get("X-Forwarded-Proto")
    if forwarded_proto:
        url = url.replace(scheme=forwarded_proto.split(",")[0].strip())
    return str(url)


@app.get("/")
async def root():
    """Endpoint raiz"""
    return {
        "name": "WhatsApp Task Manager",
        "version": "1.0.0",
        "status": "running",
        "endpoints": {
            "webhook": "/webhook",
            "health": "/health",
            "docs": "/docs"
        }
    }


@app.get("/health")
async def health_check():
    """Verifica saúde da aplicação"""
    return {
        "status": "healthy",
        "database": "connected",
        "scheduler": "running"
    }


@app.post("/webhook")
async def webhook(request: Request, db: Session = Depends(get_db)):
    """
    Webhook para receber mensagens do Twilio WhatsApp

    Documentação: https://www.twilio.com/docs/whatsapp/tutorial
    """
    form_data = await request.form()
    params = {key: str(value) for key, value in form_data.items()}

    # Fora do modo debug, só aceita requisições assinadas pelo Twilio
    signature = request.headers.get("X-Twilio-Signature", "")
    if not settings.debug and not twilio_validator.validate(public_url(request), params, signature):
        logger.warning("Requisição ao webhook com assinatura do Twilio inválida")
        raise HTTPException(status_code=403, detail="Assinatura inválida")

    try:
        from_number = params.get("From", "")
        message_body = params.get("Body", "")

        logger.info(f"Mensagem recebida de {from_number}: {message_body}")

        if not from_number or not message_body:
            logger.warning("Mensagem inválida recebida")
            return twiml_response()

        clean_number = whatsapp_service.parse_incoming_number(from_number)

        # Banco, Gemini e Twilio são chamadas bloqueantes: rodam fora do event loop
        response = await run_in_threadpool(whatsapp_bot.process_message, db, clean_number, message_body)
        success = await run_in_threadpool(whatsapp_service.send_message, from_number, response)

        if success:
            logger.info(f"Resposta enviada para {from_number}")
        else:
            logger.error(f"Falha ao enviar resposta para {from_number}")

    except Exception:
        # Sempre responde 200 para o Twilio não reenviar a mensagem
        logger.exception("Erro no webhook")

    return twiml_response()


@app.get("/webhook")
async def webhook_get():
    """Endpoint GET para validação do webhook Twilio"""
    return {"message": "Webhook is active"}


# Endpoints para testes e debug: respondem 403 quando DEBUG=False
@app.post("/test/send-message", dependencies=[Depends(require_debug)])
def test_send_message(phone_number: str, message: str):
    """Endpoint de teste para enviar mensagens"""
    success = whatsapp_service.send_message(phone_number, message)

    return {
        "success": success,
        "to": phone_number,
        "message": message
    }


@app.post("/test/process-message", dependencies=[Depends(require_debug)])
def test_process_message(phone_number: str, message: str, db: Session = Depends(get_db)):
    """Endpoint de teste para processar mensagens localmente"""
    response = whatsapp_bot.process_message(db, phone_number, message)

    return {
        "input": message,
        "response": response,
        "phone": phone_number
    }


@app.get("/stats/{phone_number}", dependencies=[Depends(require_debug)])
def get_user_stats(phone_number: str, db: Session = Depends(get_db)):
    """Obtém estatísticas de um usuário"""
    user = db.query(User).filter(User.phone_number == phone_number).first()

    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")

    stats = TaskManager(db).get_user_stats(user.id)
    pending_reminders = reminder_scheduler.get_user_reminders(db, user.id)
    all_reminders = reminder_scheduler.get_user_reminders(db, user.id, include_sent=True)

    return {
        "user": {
            "phone": user.phone_number,
            "name": user.name,
            "created_at": user.created_at
        },
        "tasks": stats,
        "reminders": {
            "pending": len(pending_reminders),
            "total": len(all_reminders)
        }
    }


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug
    )
