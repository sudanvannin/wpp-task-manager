from fastapi import FastAPI, Request, Depends, HTTPException
from fastapi.responses import PlainTextResponse
from sqlalchemy.orm import Session
from contextlib import asynccontextmanager
import logging

from app.database import init_db, get_db, SessionLocal
from app.bot import whatsapp_bot
from app.reminders import reminder_scheduler
from app.whatsapp import whatsapp_service
from config.settings import settings

# Configuração de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Gerencia o ciclo de vida da aplicação"""
    # Startup
    logger.info("Iniciando aplicação...")
    
    # Inicializa banco de dados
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
    
    # Shutdown
    logger.info("Encerrando aplicação...")
    reminder_scheduler.shutdown()
    logger.info("Aplicação encerrada")


# Cria aplicação FastAPI
app = FastAPI(
    title="WhatsApp Task Manager",
    description="Gerenciador de tarefas integrado com WhatsApp e IA",
    version="1.0.0",
    lifespan=lifespan
)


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


@app.post("/webhook", response_class=PlainTextResponse)
async def webhook(request: Request, db: Session = Depends(get_db)):
    """
    Webhook para receber mensagens do Twilio WhatsApp
    
    Documentação: https://www.twilio.com/docs/whatsapp/tutorial
    """
    try:
        # Obtém dados do formulário
        form_data = await request.form()
        
        # Extrai informações
        from_number = form_data.get("From", "")
        message_body = form_data.get("Body", "")
        profile_name = form_data.get("ProfileName", "")
        
        logger.info(f"Mensagem recebida de {from_number}: {message_body}")
        
        if not from_number or not message_body:
            logger.warning("Mensagem inválida recebida")
            return "OK"
        
        # Processa o número
        clean_number = whatsapp_service.parse_incoming_number(from_number)
        
        # Processa a mensagem através do bot
        response = whatsapp_bot.process_message(db, clean_number, message_body)
        
        # Envia resposta
        success = whatsapp_service.send_message(from_number, response)
        
        if success:
            logger.info(f"Resposta enviada para {from_number}")
        else:
            logger.error(f"Falha ao enviar resposta para {from_number}")
        
        # Twilio espera uma resposta 200 OK
        return "OK"
        
    except Exception as e:
        logger.error(f"Erro no webhook: {str(e)}")
        return "OK"  # Sempre retorna OK para Twilio não retentar


@app.get("/webhook")
async def webhook_get():
    """Endpoint GET para validação do webhook Twilio"""
    return {"message": "Webhook is active"}


# Endpoints para testes e debug (remover em produção)
@app.post("/test/send-message")
async def test_send_message(phone_number: str, message: str):
    """Endpoint de teste para enviar mensagens"""
    if not settings.debug:
        raise HTTPException(status_code=403, detail="Endpoint disponível apenas em modo debug")
    
    success = whatsapp_service.send_message(phone_number, message)
    
    return {
        "success": success,
        "to": phone_number,
        "message": message
    }


@app.post("/test/process-message")
async def test_process_message(phone_number: str, message: str, db: Session = Depends(get_db)):
    """Endpoint de teste para processar mensagens localmente"""
    if not settings.debug:
        raise HTTPException(status_code=403, detail="Endpoint disponível apenas em modo debug")
    
    response = whatsapp_bot.process_message(db, phone_number, message)
    
    return {
        "input": message,
        "response": response,
        "phone": phone_number
    }


@app.get("/stats/{phone_number}")
async def get_user_stats(phone_number: str, db: Session = Depends(get_db)):
    """Obtém estatísticas de um usuário"""
    from app.tasks import TaskManager
    from app.database import User
    
    # Busca usuário
    user = db.query(User).filter(User.phone_number == phone_number).first()
    
    if not user:
        raise HTTPException(status_code=404, detail="Usuário não encontrado")
    
    task_manager = TaskManager(db)
    stats = task_manager.get_user_stats(user.id)
    
    # Adiciona lembretes
    from app.reminders import reminder_scheduler
    reminders = reminder_scheduler.get_user_reminders(db, user.id)
    
    return {
        "user": {
            "phone": user.phone_number,
            "name": user.name,
            "created_at": user.created_at
        },
        "tasks": stats,
        "reminders": {
            "pending": len(reminders),
            "total": len(reminder_scheduler.get_user_reminders(db, user.id, include_sent=True))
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

